"""Install Elysium's supported Play clients from fixed, stable package sources."""
import importlib.util
import hashlib
import platform
import tempfile
import zipfile
import stat
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
import os
from pathlib import Path
import shutil
import subprocess
import sys

CLIENTS = {
    "ps5": ("chiaki-ng", "io.github.streetpea.Chiaki4deck", "StreetPea.chiaki-ng", ("chiaki-ng.exe", "chiaki.exe"), ("chiaki-ng", "Chiaki")),
    "steam": ("Steam Link / Steam Remote Play", "com.valvesoftware.SteamLink", "Valve.Steam", ("steamlink.exe", "steam.exe"), ("Steam Link", "Steam")),
    "moon": ("Moonlight", "com.moonlight_stream.Moonlight", "MoonlightGameStreamingProject.Moonlight", ("Moonlight.exe",), ("Moonlight Game Streaming", "Moonlight")),
    "retro": ("RetroArch", "org.libretro.RetroArch", "Libretro.RetroArch", ("retroarch.exe",), ("RetroArch",)),
    "dolphin": ("Dolphin", "org.DolphinEmu.dolphin-emu", "DolphinEmulator.Dolphin", ("Dolphin.exe",), ("Dolphin", "Dolphin-x64")),
    "ps2": ("PCSX2", "net.pcsx2.PCSX2", "PCSX2Team.PCSX2", ("pcsx2-qt.exe", "pcsx2.exe"), ("PCSX2",)),
    "psp": ("PPSSPP", "org.ppsspp.PPSSPP", "PPSSPPTeam.PPSSPP", ("PPSSPPWindows64.exe", "PPSSPPWindows.exe", "PPSSPPWindowsARM64.exe"), ("PPSSPP",)),
}
BROWSER = ("Xbox Remote Play and JoTo Party are browser links; no packages needed.",)
MANUAL = ("Console and PC pairing, account sign-ins, and any required BIOS/game files are separate.",)

def run(command, timeout=1800):
    # A finite argv with no inherited stdin or shell evaluation.
    startup = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, check=False, timeout=timeout, **startup)
    except (OSError, subprocess.TimeoutExpired):
        return -1
    return result.returncode

def linux_links(root, app):
    from elysium_update import atomic, regular, Install
    command = shutil.which("xdg-mime")
    if not command:
        raise ValueError("No xdg-mime desktop utility available.")
    installed = root / "play-launch-client"
    shipped = regular(installed)
    data = Path(os.environ.get("XDG_DATA_HOME", Path.home()/".local/share")).resolve()
    applications = data / "applications"
    desktop = applications / "elysium-protocol.desktop"
    scheme = "x-scheme-handler/elysium"
    helper = Path.home() / ".local/lib/elysium/launch-client"
    if any(c in str(helper) for c in '\n\r"\\$`%'):
        raise ValueError("The home folder path cannot be used in a desktop entry.")
    current = subprocess.check_output([command,"query","default",scheme], text=True, timeout=15).strip()
    if current and current != desktop.name:
        raise ValueError("Another desktop launcher owns Elysium links. No association changed.")
    marker = "# Managed by Elysium Play Setup"
    if desktop.exists() or desktop.is_symlink():
        body = regular(desktop).read_text()
        if marker not in body and "Name=Elysium game client\n" not in body:
            raise ValueError("Another desktop entry already uses this name.")
    if helper.exists() or helper.is_symlink():
        body = regular(helper).read_text()
        if marker not in body and "# No evaluation, options from URLs" not in body:
            raise ValueError("Another executable already uses the Elysium launcher path.")
    for folder in (applications, helper.parent):
        folder.mkdir(parents=True, exist_ok=True)
        Install.directory(folder)
    data = shipped.read_bytes().replace(b"#!/bin/sh\n", b"#!/bin/sh\n# Managed by Elysium Play Setup\n",1)
    atomic(helper, data)
    helper.chmod(0o755)
    atomic(desktop, ("[Desktop Entry]\n" + marker + "\nType=Application\nName=Elysium game client\n"
           f'Exec="{helper}" %u\nNoDisplay=true\nTerminal=false\nMimeType={scheme};\n').encode())
    if run([command,"default",desktop.name,scheme],timeout=15):
        raise ValueError("Could not register the Elysium desktop protocol.")

def flatpak_path(report):
    # The Play Setup button authorizes assistance; Polkit still owns elevation.
    available = shutil.which("flatpak")
    if available:
        return available
    managers = (
        ({"arch", "garuda", "manjaro", "endeavouros"}, "pacman", ["-S", "--needed", "--noconfirm", "flatpak"]),
        ({"debian", "ubuntu", "linuxmint", "pop"}, "apt-get", ["-y", "install", "flatpak"]),
        ({"fedora", "rhel"}, "dnf", ["-y", "install", "flatpak"]),
        ({"suse", "opensuse", "opensuse-tumbleweed", "opensuse-leap"}, "zypper", ["--non-interactive", "install", "flatpak"]),
    )
    try:
        info = Path("/etc/os-release").read_text(encoding="utf-8")
    except OSError:
        info = ""
    ids = set()
    for line in info.splitlines():
        name, _, val = line.partition("=")
        if name in ("ID", "ID_LIKE"):
            ids.update(val.strip().strip('\"').lower().split())
    pk = Path("/usr/bin/pkexec")
    for distros, manager, args in managers:
        m = Path("/usr/bin") / manager
        if ids.intersection(distros) and pk.is_file() and m.is_file():
            report(f"Flatpak is missing. Installing from your distribution with {manager}. Approve the system prompt if asked.")
            status = run([str(pk), "--disable-internal-agent", str(m), *args], timeout=600)
            if status == 0:
                found = shutil.which("flatpak")
                if found:
                    report("Flatpak is ready. Continuing Play Setup.")
                    return found
            report(f"Flatpak setup did not finish (exit {status}). If the prompt was canceled or the distribution package failed, install Flatpak in your terminal and retry.")
            return None
    report("Flatpak is missing. No supported graphical install path was found. Install Flatpak with your Linux package manager, then retry.")
    return None


def linux(root, app, report):
    flatpak = flatpak_path(report)
    if not flatpak:
        return
    report("Checking your user Flathub connection…")
    remote = "elysium-flathub"
    if run([flatpak, "remote-add", "--user", "--if-not-exists", remote, "https://flathub.org/repo/flathub.flatpakrepo"], timeout=45):
        report("Could not connect to Flathub. No Play package was changed.")
        return
    result = subprocess.run([flatpak, "remotes", "--user", "--columns=name,url"], capture_output=True, text=True, timeout=15)
    if result.returncode or not any(
        fields and fields[0] == remote and len(fields) == 2 and fields[1].rstrip("/") in
        {"https://dl.flathub.org/repo", "https://flathub.org/repo"} for fields in
        (line.split() for line in result.stdout.splitlines())):
        report("Could not verify the Flathub remote. No Play package was changed.")
        return
    for label, app_id, *_ in CLIENTS.values():
        ref = f"app/{app_id}//stable"
        report(f"{label}: checking…")
        if run([flatpak,"info","--user",ref], timeout=15) == 0:
            report(f"{label}: installing available updates…")
            result = run([flatpak,"update","--user","--noninteractive","-y",ref])
        elif run([flatpak,"info","--system",ref], timeout=15) == 0:
            report(f"{label}: system installation kept; update it with your system package manager.")
            continue
        else:
            report(f"{label}: downloading and installing…")
            result = run([flatpak,"install","--user","--noninteractive","-y",remote,ref])
        report(f"{label}: " + ("ready" if not result else "not installed or updated; check Flathub."))
    linux_links(root, app)
    report("Elysium’s Linux Play shortcuts are registered.")

def windows_exe(package, names, folders):
    candidates = []
    for n in names:
        exe = shutil.which(n)
        if exe:
            candidates.append(Path(exe))
    bases = [Path(os.environ[k]) for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if os.environ.get(k)]
    for b in bases:
        for folder in folders:
            for n in names:
                candidates.extend((b/folder/n, b/"Programs"/folder/n))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        packages = Path(local)/"Microsoft/WinGet/Packages"
        for d in sorted(packages.glob(package + "_*")):
            for n in names:
                candidates.extend((d/n, *[f/n for f in d.glob("*") if f.is_dir()]))
    return next((p for p in candidates if p.is_file()), None)

def winget_path(report):
    for candidate in (shutil.which("winget.exe"), str(Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WindowsApps/winget.exe") if os.environ.get("LOCALAPPDATA") else None):
        if candidate and run([candidate, "--version"], timeout=15) == 0:
            return candidate
    system = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    ps = system / "System32/WindowsPowerShell/v1.0/powershell.exe"
    if not ps.is_file():
        report("WinGet is missing. Install App Installer from Microsoft Store, then retry.")
        return None
    report("WinGet is missing. Checking for Microsoft App Installer, then installing the signed stable package if needed.")
    script = r'''
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try {
  Add-AppxPackage -RegisterByFamilyName -MainPackage Microsoft.DesktopAppInstaller_8wekyb3d8bbwe
  if (Get-Command winget.exe -ErrorAction SilentlyContinue) {
    & winget.exe --version
    if ($LASTEXITCODE -eq 0) { exit 0 }
  }
} catch {}
$dir = Join-Path ([IO.Path]::GetTempPath()) ('elysium-appinstaller-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $dir -ErrorAction Stop | Out-Null
try {
  $file = Join-Path $dir 'Microsoft.DesktopAppInstaller.msixbundle'
  Invoke-WebRequest -UseBasicParsing 'https://aka.ms/getwinget' -OutFile $file
  $sig = Get-AuthenticodeSignature -LiteralPath $file
  if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '(^|,\s*)CN=Microsoft Corporation(,|$)') {
    throw 'App Installer package signature could not be verified'
  }
  Add-AppxPackage -Path $file
} finally {
  Remove-Item -LiteralPath $dir -Recurse -Force
}
'''
    status = run([str(ps), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script], timeout=300)
    if status == 0:
        candidate = shutil.which("winget.exe")
        local = os.environ.get("LOCALAPPDATA")
        if not candidate and local:
            candidate = str(Path(local) / "Microsoft/WindowsApps/winget.exe")
        if candidate and run([candidate, "--version"], timeout=15) == 0:
            report("WinGet is ready. Continuing Play Setup.")
            return candidate
    report("Automatic WinGet setup did not finish. Install or update App Installer from Microsoft Store, then retry.")
    return None


def windows(root, app, report):
    winget = winget_path(report)
    if not winget:
        return
    spec = importlib.util.spec_from_file_location("windows_clients", app / "windows_clients.py")
    client = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(client)
    reg = client.registry()
    for slot, (label, _, package, names, folders) in CLIENTS.items():
        report(f"{label}: checking…")
        status = run([winget, "install", "--id", package, "--exact", "--source", "winget",
                      "--silent", "--disable-interactivity", "--accept-source-agreements"])
        current = client.value(reg, reg.HKEY_CURRENT_USER, client.CONFIG, slot)
        if current and Path(current).is_file():
            report(f"{label}: existing Elysium shortcut kept." + (" WinGet did not confirm an upgrade." if status else ""))
            continue
        exe = windows_exe(package,names,folders)
        if exe is not None:
            try:
                client.configure(reg, slot, str(exe))
                report(f"{label}: shortcut configured." + (" WinGet did not confirm an upgrade." if status else ""))
            except (OSError, ValueError, RuntimeError) as e:
                report(f"{label}: not linked. {e}")
        else:
            report(f"{label}: {'installed, executable not auto-detected' if not status else 'WinGet did not complete installation'}; see Windows manual setup.")

# Official Infinity releases, pinned to the publisher's SHA-256 at
# https://flashpointarchive.org/downloads. Never use Ultimate or third-party mirrors.
FLASHPOINT_RELEASES = {
    "windows": ("14.2.0", "https://download.unstable.life/archive/infinity/Flashpoint-Infinity-14_2_0.zip",
                "10e2f92ddf73f41307a1c0ba11c79533333acbc9a6f830a6a3410361f5adfd66"),
    "linux": ("14.0.3", "https://download.unstable.life/upload/fp14.0.3_lin_20251201.7z",
              "f393a98c5c35e229a744c102b0cb53270b1b4f1b3ebd40d604f98323444a4b1f"),
}
class FlashpointRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u=urlsplit(newurl)
        if u.scheme!="https" or u.netloc not in ("download.unstable.life","download.flashpointarchive.org"):
            raise ValueError("Unexpected Flashpoint download destination.")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def flashpoint_download(kind, dest, report):
    version,url,expected=FLASHPOINT_RELEASES[kind]
    digest=hashlib.sha256();n=0;last=0;limit=3*1024**3
    with build_opener(FlashpointRedirect()).open(Request(url,headers={"User-Agent":"Elysium Play Setup"}),timeout=45) as response, dest.open("xb") as f:
        length=int(response.headers.get("Content-Length","0"))
        if length>limit:raise ValueError("Flashpoint archive exceeds the size limit.")
        while True:
            block=response.read(1024*1024)
            if not block:break
            n+=len(block)
            if n>limit:raise ValueError("Flashpoint archive exceeds the size limit.")
            f.write(block);digest.update(block)
            if n-last>=64*1024**2:
                last=n
                report(f"Flashpoint: downloaded {n//1048576} MiB" + (f" of {length//1048576} MiB." if length else "."))
    if length and n!=length or digest.hexdigest()!=expected:
        raise ValueError("Flashpoint download failed the publisher's checksum.")
    report(f"Flashpoint Infinity {version}: verified publisher SHA-256.")

def flashpoint_zip_extract(archive, stage):
    from pathlib import PurePosixPath
    with zipfile.ZipFile(archive) as z:
        files=z.infolist()
        if len(files)>500000 or sum(x.file_size for x in files)>8*1024**3:
            raise ValueError("Flashpoint archive exceeds extraction limits.")
        for info in files:
            p=PurePosixPath(info.filename)
            if p.is_absolute() or ".." in p.parts or "\\" in info.filename or ":" in info.filename or stat.S_ISLNK(info.external_attr>>16):
                raise ValueError("Unexpected Flashpoint archive path.")
        z.extractall(stage)

def flashpoint_extractor():
    for name in ("7zz","7z","7zr","bsdtar"):
        found=shutil.which(name)
        if found:return found
    # Ask the distribution for a single supported extractor using the same
    # graphical authentication flow as Flatpak. No partial system upgrades.
    try: info=Path("/etc/os-release").read_text()
    except OSError: info=""
    ids=set()
    for line in info.splitlines():
        name,_,val=line.partition("=")
        if name in ("ID","ID_LIKE"):ids.update(val.strip().strip('"').lower().split())
    managers=(
        ({"arch","garuda","manjaro","endeavouros"},"pacman",["-S","--needed","--noconfirm","7zip"]),
        ({"debian","ubuntu","linuxmint","pop"},"apt-get",["-y","install","p7zip-full"]),
        ({"fedora","rhel"},"dnf",["-y","install","p7zip","p7zip-plugins"]),
        ({"suse","opensuse","opensuse-tumbleweed","opensuse-leap"},"zypper",["--non-interactive","install","7zip"]),
    )
    for distros,manager,args in managers:
        m=Path("/usr/bin")/manager
        if ids.intersection(distros) and Path("/usr/bin/pkexec").is_file() and m.is_file():
            if run(["/usr/bin/pkexec","--disable-internal-agent",str(m),*args],timeout=600)==0:
                for name in ("7zz","7z","7zr","bsdtar"):
                    found=shutil.which(name)
                    if found:return found
            break
    return None

def flashpoint_entry(root, kind):
    roots=[root]+([p for p in root.iterdir() if p.is_dir() and not p.is_symlink()] if root.is_dir() else [])
    relative=Path("Launcher/Flashpoint.exe") if kind=="windows" else Path("start-flashpoint.sh")
    choices=[p for p in roots if (p/relative).is_file() and not (p/relative).is_symlink()]
    if len(choices)!=1:return None
    return choices[0],choices[0]/relative

def install_flashpoint(install, report):
    from elysium_update import Install
    kind="windows" if os.name=="nt" else "linux"
    if kind=="linux" and platform.machine().lower() not in ("x86_64","amd64"):
        report("Flashpoint: the official Linux archive requires x86_64.");return
    if kind=="windows":
        spec=importlib.util.spec_from_file_location("windows_clients",install.app/"windows_clients.py")
        client=importlib.util.module_from_spec(spec);spec.loader.exec_module(client)
        reg=client.registry()
        existing=client.value(reg,reg.HKEY_CURRENT_USER,client.CONFIG,"flashpoint")
        if existing and Path(existing).is_file():
            report("Flashpoint: existing Windows client kept.");return
    else:
        mime=shutil.which("xdg-mime")
        if not mime:
            report("Flashpoint: xdg-mime is needed to link its launcher.");return
        owner=subprocess.check_output([mime,"query","default","x-scheme-handler/elysium-flashpoint"],text=True,timeout=15).strip()
        if owner and owner!="elysium-flashpoint.desktop":
            report("Flashpoint: another launcher owns the link; no changes made.");return
        if owner=="elysium-flashpoint.desktop":
            # Respect a manually linked existing installation; do not replace it.
            report("Flashpoint: existing Elysium desktop link kept.");return
    base=Path.home()/"Games"
    base.mkdir(exist_ok=True);Install.directory(base)
    folder=base/"Flashpoint Infinity"
    if folder.exists() or folder.is_symlink():
        Install.directory(folder)
        entry=flashpoint_entry(folder,kind)
        if not entry:raise ValueError("An existing Flashpoint folder was not recognized; no overwrite.")
    else:
        if shutil.disk_usage(base).free<5*1024**3:
            raise ValueError("At least 5 GiB free is required for the portable Flashpoint install.")
        tool=None
        if kind=="linux":
            report("Flashpoint: checking the 7-Zip extractor. Approve the system prompt if needed.")
            tool=flashpoint_extractor()
            if not tool:
                report("Flashpoint: install 7-Zip with your package manager, then retry.");return
        with tempfile.TemporaryDirectory(prefix=".elysium-flashpoint-",dir=base) as temp:
            stage=Path(temp)/"extracted";stage.mkdir()
            archive=Path(temp)/("infinity.zip" if kind=="windows" else "infinity.7z")
            report("Flashpoint: downloading the official portable Infinity archive.")
            flashpoint_download(kind,archive,report)
            report("Flashpoint: extracting verified archive; this can take several minutes.")
            if kind=="windows":flashpoint_zip_extract(archive,stage)
            else:
                argv=[tool,"-xf",str(archive),"-C",str(stage)] if Path(tool).name=="bsdtar" else [tool,"x","-y","-o"+str(stage),str(archive)]
                if run(argv,timeout=1200):raise ValueError("Flashpoint extraction failed.")
            entry=flashpoint_entry(stage,kind)
            if not entry:raise ValueError("Expected Flashpoint launcher was not found.")
            os.rename(entry[0],folder)
        entry=flashpoint_entry(folder,kind)
    if kind=="windows":
        client.configure(reg,"flashpoint",str(entry[1]))
    else:
        if not os.access(entry[1],os.X_OK):
            os.chmod(entry[1],entry[1].stat().st_mode|stat.S_IXUSR)
        spec=importlib.util.spec_from_file_location("flashpoint_setup",install.app/"setup-flashpoint.py")
        setup=importlib.util.module_from_spec(spec);spec.loader.exec_module(setup)
        setup.setup(entry[0])
    report("Flashpoint Infinity: installed and linked. Launch it from the Play tile.")

def setup(install, report):
    for item in BROWSER:
        report(item)
    try:
        if os.name == "nt":
            windows(install.root, install.app, report)
        elif sys.platform.startswith("linux"):
            linux(install.root, install.app, report)
        else:
            report("This Play setup supports Linux and Windows.")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
        report(f"Setup could not finish: {e}")
    finally:
        if os.name=="nt" or sys.platform.startswith("linux"):
            try:
                install_flashpoint(install,report)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile) as err:
                report(f"Flashpoint setup stopped: {err}. Use the official installer if needed.")
        for item in MANUAL:
            report(item)
