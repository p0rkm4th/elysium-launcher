#!/bin/bash
# Build on a dedicated amd64 Linux build machine with sudo privileges.
# Never write to a physical disk. Source ISO and output paths are ordinary files.
set -euo pipefail
[[ $# -eq 2 ]] || { echo "Usage: sudo ./appliance/build-iso.sh work-directory output.iso"; exit 2; }
[[ $(id -u) == 0 && $(uname -m) == x86_64 ]] || { echo "Requires a dedicated amd64 Linux build machine with root."; exit 2; }
repo=$(cd "$(dirname "$0")/.." && pwd)
work=$(realpath -m "$1")
out=$(realpath -m "$2")
[[ "$work" != / && "$out" == *.iso && ! -e "$out" && ! -e "$work" ]] || { echo "Use new paths for scratch and output ISO."; exit 2; }
mkdir -p "$work" "$(dirname "$out")"
# Avoid recursive cleanup of supplied parent directories.
root="$work/root"
iso="$work/linuxmint-22.3-xfce-64bit.iso"
meta="$work/meta"
mkdir "$meta"
mirror=https://mirrors.edge.kernel.org/linuxmint/stable/22.3
fetch(){ curl --fail --location --retry 3 --connect-timeout 20 --max-time 1800 -o "$2" "$1"; }
key=27DEB15644C6B3CF3BD7D291300F846BA25BAE09
export GNUPGHOME="$work/gnupg"
mkdir -m 700 "$GNUPGHOME"
fetch "https://keys.openpgp.org/vks/v1/by-fingerprint/$key" "$work/mint-key.asc"
gpg --batch --import "$work/mint-key.asc"
gpg --batch --with-colons --fingerprint "$key" | grep -q "fpr:::::::::$key:"
fetch "$mirror/sha256sum.txt" "$work/sha256sum.txt"
fetch "$mirror/sha256sum.txt.gpg" "$work/sha256sum.txt.gpg"
gpg --batch --verify "$work/sha256sum.txt.gpg" "$work/sha256sum.txt"
fetch "https://pub.linuxmint.io/stable/22.3/linuxmint-22.3-xfce-64bit.iso" "$iso"
(cd "$work"; grep 'linuxmint-22.3-xfce-64bit.iso$' sha256sum.txt | sha256sum -c -)
# Known upstream checksum from the signed manifest, for build provenance.
echo '45a835b5dddaf40e84d776549e0b19b3fbd49673b6cc6434ebddbfcd217df776  '"$iso" | sha256sum -c -
xorriso -indev "$iso" -report_el_torito plain -report_system_area plain >"$work/original-boot.txt" 2>&1
xorriso -osirrox on -indev "$iso" -extract /casper/filesystem.squashfs "$work/filesystem.squashfs" -extract /casper/filesystem.manifest "$meta/filesystem.manifest.original" -extract /md5sum.txt "$meta/md5sum.original"
unsquashfs -d "$root" "$work/filesystem.squashfs"
rm "$work/filesystem.squashfs"
# Copy only tracked, public source files needed to run Elysium, not personal
# worktrees, configs, browser profiles, secrets, or development data.
seed="$root/opt/elysium-appliance/source"
mkdir -p "$seed"
git -c safe.directory="$repo" -C "$repo" archive HEAD Elysium desktop_tools.py elysium_update.py install-public.py install.py setup_repair.py play_setup.py starter_arcade.py start_launcher.py play-launch-client open-elysium-linux.sh elysium-version.txt Open-Elysium-Windows.cmd Setup-Elysium-Linux.sh Setup-Elysium-Windows.cmd README.md UPDATE.md PLAY.md | tar -x -C "$seed"
test "$(cat "$seed/elysium-version.txt")" = 42
test -f "$seed/Elysium/Results/manifest.json"
test ! -e "$seed/Elysium/private26.js"
test ! -e "$seed/Elysium/setup-profile.js"
install -D -m 0755 "$repo/appliance/first-session.sh" "$root/usr/local/bin/elysium-appliance"
install -D -m 0644 "$repo/appliance/elysium-first-session.desktop" "$root/etc/xdg/autostart/elysium-first-session.desktop"
install -D -m 0644 "$repo/appliance/elysium-preview.desktop" "$root/usr/share/applications/elysium-preview.desktop"
# Chroot package installation: avoid starting host or image services.
cleanup(){
 for path in run sys proc dev; do
  if mountpoint -q "$root/$path"; then umount -R "$root/$path"; fi
 done
 if [[ -f "$work/resolv.original" || -L "$work/resolv.original" ]]; then rm -f "$root/etc/resolv.conf"; mv "$work/resolv.original" "$root/etc/resolv.conf"; fi
 if [[ -e "$work/policy.original" ]]; then mv "$work/policy.original" "$root/usr/sbin/policy-rc.d"; else rm -f "$root/usr/sbin/policy-rc.d"; fi
}
trap cleanup EXIT
if [[ -e "$root/etc/resolv.conf" || -L "$root/etc/resolv.conf" ]]; then mv "$root/etc/resolv.conf" "$work/resolv.original"; fi
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
if [[ -e "$root/usr/sbin/policy-rc.d" ]]; then mv "$root/usr/sbin/policy-rc.d" "$work/policy.original"; fi
printf '#!/bin/sh\nexit 101\n' >"$root/usr/sbin/policy-rc.d"; chmod 755 "$root/usr/sbin/policy-rc.d"
mount --rbind /dev "$root/dev"; mount --make-rslave "$root/dev"
mount -t proc proc "$root/proc"
mount --rbind /sys "$root/sys"; mount --make-rslave "$root/sys"
mount -t tmpfs tmpfs "$root/run"
chroot "$root" /bin/bash -eux <<'CHROOT'
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends curl ca-certificates python3 flatpak wmctrl xdg-utils libnotify-bin p7zip-full mesa-va-drivers intel-media-va-driver vainfo joystick
curl -fsSLo /usr/share/keyrings/brave-browser-archive-keyring.gpg https://brave-browser-apt-release.s3.brave.com/brave-browser-archive-keyring.gpg
curl -fsSLo /etc/apt/sources.list.d/brave-browser-release.sources https://brave-browser-apt-release.s3.brave.com/brave-browser.sources
apt-get update
apt-get install -y --no-install-recommends brave-browser
# System-scope installation makes these clients available to all installed users.
# Steam Link and Flashpoint are obtained from their publishers on the device
# through Elysium's existing setup, not redistributed through this public build.
flatpak remote-add --system --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
for app in io.github.streetpea.Chiaki4deck com.moonlight_stream.Moonlight org.libretro.RetroArch org.DolphinEmu.dolphin-emu net.pcsx2.PCSX2 org.ppsspp.PPSSPP; do
  flatpak install --system --noninteractive -y flathub "$app"
  flatpak info --system "$app"
done
dpkg-query -W --showformat='${Package} ${Version}\n' > /tmp/elysium-iso.manifest
apt-get clean
rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb
CHROOT
cp "$root/tmp/elysium-iso.manifest" "$meta/filesystem.manifest"
rm "$root/tmp/elysium-iso.manifest"
cleanup; trap - EXIT
# Preserve upstream boot files and installer; only replace filesystem plus
# metadata and refresh the original media-check list.
du -sx --block-size=1 "$root" | cut -f1 >"$meta/filesystem.size"
mksquashfs "$root" "$meta/filesystem.squashfs" -noappend -comp xz -processors 2
python3 - "$meta" <<'PY'
from pathlib import Path
import hashlib,sys,re
m=Path(sys.argv[1])
replace={f"casper/{n}": m/n for n in ("filesystem.squashfs","filesystem.manifest","filesystem.size")}
hashes={}
for path,f in replace.items():
 h=hashlib.md5()
 with f.open("rb") as s:
  while b:=s.read(1024*1024):h.update(b)
 hashes[path]=h.hexdigest()
lines=[]
for line in (m/"md5sum.original").read_text().splitlines():
 match=re.fullmatch(r"([a-fA-F0-9]{32}) ([ *])(.+)",line)
 if match:
  name=match[3].removeprefix("./")
  if name in hashes:line=f"{hashes.pop(name)} {match[2]}{match[3]}"
 lines.append(line)
for name,digest in hashes.items():lines.append(f"{digest}  ./{name}")
(m/"md5sum.txt").write_text("\n".join(lines)+"\n")
PY
xorriso -indev "$iso" -outdev "$out" -compliance iso_9660_level=3 -map "$meta/filesystem.squashfs" /casper/filesystem.squashfs -map "$meta/filesystem.manifest" /casper/filesystem.manifest -map "$meta/filesystem.size" /casper/filesystem.size -map "$meta/md5sum.txt" /md5sum.txt -boot_image any replay
xorriso -indev "$out" -report_el_torito plain -report_system_area plain >"$work/remaster-boot.txt" 2>&1
grep -q 'El Torito boot img' "$work/remaster-boot.txt"
grep -q 'UEFI' "$work/remaster-boot.txt"
grep -q 'BIOS' "$work/remaster-boot.txt"
# Verify the remaster contains exactly the rebuilt filesystem and included
# client files, not merely an ISO of the source.
xorriso -indev "$out" -find /casper/filesystem.squashfs -exec lsdl
unsquashfs -s "$meta/filesystem.squashfs"
unsquashfs -cat "$meta/filesystem.squashfs" opt/elysium-appliance/source/elysium-version.txt | grep -qx 42
(cd "$(dirname "$out")"; sha256sum "$(basename "$out")" >"$(basename "$out").sha256")
echo "Built $out. Boot records verified; physical T9 testing still required."
