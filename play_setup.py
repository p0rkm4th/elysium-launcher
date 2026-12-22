"""Install Elysium's supported Play clients from fixed, stable package sources."""
import importlib.util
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
MANUAL = ("Flashpoint Infinity: install from its official page, then bind its local launcher using the instructions.",
          "Console and PC pairing, account sign-ins, and any required BIOS/game files are separate.")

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
        for item in MANUAL:
            report(item)
