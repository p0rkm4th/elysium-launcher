# Elysium T9 appliance image (unofficial)
Linux Mint 22.3 Xfce amd64, signed upstream ISO, Elysium v42. This is an unofficial personal-use remaster, not an official Linux Mint release.

The normal Mint installer remains available and does not automatically choose or erase a disk. Boot the USB, test HDMI audio/video, Wi-Fi and controllers, then install normally. Choose automatic login only if desired. The user-owned Elysium setup runs at the first installed desktop login, links the native game/helper protocols, and opens the welcome wizard. Complete the wizard and keep the Elysium Helper folder loaded with the required Brave permissions. On the following login the native TV mode is enabled, so Elysium opens fullscreen. The desktop and Alt+F4 remain available. To disable automatic launch, use Settings → TV appliance mode.

Included: signed stable Brave, Python, Xfce desktop, Intel/Mesa video acceleration drivers, Flatpak, 7-Zip, native helper and unpacked Elysium Helper, and the six open-source Play clients (Chiaki-ng, Moonlight, RetroArch, Dolphin, PCSX2 and PPSSPP). Steam Link and Flashpoint are intentionally downloaded and linked directly from their publishers through Setup Play Apps on the device, not redistributed via this public build. Xbox and party games are browser links. ROMs, BIOS files, streaming credentials, Tailscale identity, private Work endpoints, Wi-Fi passwords and private wallpapers are never included. Import your personal tab backup/edition privately after installation. Widevine, controller pairing, streaming account sign-ins, remote-play pairing and the Brave extension's Load unpacked and Allow access to file URLs consent are device/user-specific and cannot be preapproved in the image.

## Build
On a dedicated Linux amd64 build host with sufficient free disk (prefer 40+ GiB), install `xorriso squashfs-tools gnupg curl` and run from this branch:
```sh
sudo ./appliance/build-iso.sh /path/to/new-scratch /path/to/Elysium-T9-Mint-22.3-v42.iso
```
The builder verifies Mint's signed checksum and pinned digest, extracts and remasters the filesystem, preserves hybrid BIOS/UEFI records, and emits a SHA-256 file. The build leaves the working directory for inspection. No physical drive is touched. Use a standard USB image writer to flash only the intended USB after verifying the checksum. The CI workflow runs the BIOS or UEFI smoke test in a disposable no-disk VM; this does not replace real hardware testing or an installed-system test.

Sources: https://www.linuxmint.com/edition.php?id=327 ; https://linuxmint-installation-guide.readthedocs.io/en/latest/verify.html ; https://brave.com/linux/ ; https://flathub.org/
