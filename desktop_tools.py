"""Open Elysium in Brave, and register user-only launcher entry points."""
import argparse
import math
import os
from pathlib import Path
import shlex
import shutil
import stat
import struct
import subprocess
import sys
import tempfile

BRAVE_FLATPAK = "com.brave.Browser"
BRAVE_WINGET = "Brave.Brave"
FLATHUB_REMOTE = "elysium-flathub"
FLATHUB_URL = "https://flathub.org/repo/flathub.flatpakrepo"


def find_brave():
    if os.name == "nt":
        roots = (Path(os.environ[k]) for k in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)") if os.environ.get(k))
        for root in roots:
            path = root / "BraveSoftware/Brave-Browser/Application/brave.exe"
            if path.is_file():
                return [str(path)]
        if shutil.which("brave.exe"):
            return [shutil.which("brave.exe")]
    elif sys.platform.startswith("linux"):
        for n in ("brave-browser", "brave", "brave-bin", "brave-browser-stable"):
            if shutil.which(n):
                return [shutil.which(n)]
        flatpak = shutil.which("flatpak")
        if flatpak and subprocess.run([flatpak,"info",f"app/{BRAVE_FLATPAK}//stable"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8).returncode==0:
            return [flatpak,"run",BRAVE_FLATPAK+"//stable"]
    return []


def ensure_brave():
    command = find_brave()
    if command:
        return command
    if os.name == "nt":
        winget = shutil.which("winget.exe")
        if not winget:
            raise ValueError("Brave is missing and WinGet isn't available. Install Brave from brave.com/download, then retry.")
        subprocess.run([winget,"install","--id",BRAVE_WINGET,"--exact","--source","winget",
                        "--accept-source-agreements"], timeout=600,check=False)
    elif sys.platform.startswith("linux"):
        flatpak = shutil.which("flatpak")
        if not flatpak:
            raise ValueError("Brave is missing. Install Flatpak with your distro's package manager or install native Brave from brave.com/linux, then retry.")
        subprocess.run([flatpak,"remote-add","--user","--if-not-exists",FLATHUB_REMOTE,FLATHUB_URL],
                        timeout=60,check=True)
        result=subprocess.run([flatpak,"remotes","--user","--columns=name,url"],capture_output=True,text=True,timeout=20,check=True)
        trusted={"https://dl.flathub.org/repo","https://flathub.org/repo"}
        if not any(len(line)==2 and line[0]==FLATHUB_REMOTE and line[1].rstrip("/") in trusted
                   for line in (s.split() for s in result.stdout.splitlines())):
            raise ValueError("Could not verify the Flathub remote. No browser installed.")
        subprocess.run([flatpak,"install","--user","--noninteractive","-y",FLATHUB_REMOTE,
                        f"app/{BRAVE_FLATPAK}//stable"],timeout=600,check=True)
    command=find_brave()
    if not command:
        raise ValueError("Brave was not found after install. Follow your package manager's result, then retry.")
    return command


def icon_bytes(accent="b0e7f0"):
    # One 48-pixel, 32-bit ICO: plum-blue glass, silver E and cyan edge.
    n=48
    r,g,b=(int(accent[i:i+2],16) for i in (0,2,4))
    def px(x,y):
        nx,ny=max(9,min(38,x)),max(9,min(38,y))
        d=math.hypot(x-nx,y-ny)
        if d>9:
            return (0,0,0,0)
        if d>7.8 or x in (0,47) or y in (0,47):
            return (b,g,r,255) # BGRA
        if (12<=x<=17 and 12<=y<=36) or (12<=x<=34 and (12<=y<=16 or 22<=y<=26 or 32<=y<=36)):
            return (255,242,211,255)
        return (int(30+b*(.43-y/180)),int(18+g*(.36-y/180)),int(16+r*(.32-y/190)),255)
    plane=bytes(c for y in reversed(range(n)) for x in range(n) for c in px(x,y))
    mask=bytes((((n+31)//32)*4)*n)
    dib=struct.pack("<IiiHHIIiiII",40,n,n*2,1,32,0,len(plane),0,0,0,0)+plane+mask
    return struct.pack("<HHH",0,1,1)+struct.pack("<BBBBHHII",n,n,0,0,1,32,len(dib),22)+dib


def write_new(path, data, mode):
    path.parent.mkdir(parents=True,exist_ok=True)
    s=path.parent.lstat()
    if not stat.S_ISDIR(s.st_mode) or getattr(s,"st_file_attributes",0)&0x400:
        raise ValueError(f"Not an ordinary launcher directory: {path.parent}")
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(data)
    try:
        tmp.chmod(mode)
        os.link(tmp,path)  # atomic, never replace another command or icon
    except FileExistsError:
        if path.is_symlink() or not path.is_file() or path.read_bytes()!=data:
            raise ValueError(f"{path} already exists and was left unchanged.") from None
    finally:
        tmp.unlink(missing_ok=True)


def linux_shortcut(root):
    q=shlex.quote
    here=Path(sys.executable).resolve()
    script=root/"start_launcher.py"
    payload=("#!/bin/sh\n# Elysium user launcher\n"
             f"nohup {q(str(here))} {q(str(script))} </dev/null >/dev/null 2>&1 &\n")
    # The command opens Brave separately from the shell. No PATH edits.
    cmd=Path.home()/".local/bin/elysium"
    write_new(cmd,payload.encode(),0o755)
    if cmd.parent.as_posix() not in os.environ.get("PATH","").split(os.pathsep):
        return f"Created {cmd}. Run that path now, or add ~/.local/bin to your shell PATH and use elysium."
    return "Created elysium. Run it from any terminal; you can close that terminal once launched."


def windows_shortcut(root,accent):
    powershell=shutil.which("powershell.exe")
    if not powershell:
        raise ValueError("Windows PowerShell wasn't found.")
    icon=root/("Elysium-"+accent+".ico")
    write_new(icon,icon_bytes(accent),0o644)
    py=Path(sys.executable).resolve()
    quiet=py.with_name("pythonw.exe")
    helper=root/"start_launcher.py"
    env=dict(os.environ,ELYSIUM_LINK_EXE=str(quiet if quiet.is_file() else py),
             ELYSIUM_LINK_SCRIPT=str(helper),ELYSIUM_LINK_ICON=str(icon),ELYSIUM_LINK_CWD=str(root))
    code=r'''
$ErrorActionPreference='Stop'
$desktop=[Environment]::GetFolderPath('DesktopDirectory')
if (!$desktop -or !(Test-Path -LiteralPath $desktop -PathType Container)) { throw 'Windows could not locate your Desktop folder.' }
$out=Join-Path $desktop 'Elysium.lnk'
$w=New-Object -ComObject WScript.Shell
$arguments='"'+$env:ELYSIUM_LINK_SCRIPT+'"'
if(Test-Path -LiteralPath $out){
  $existing=$w.CreateShortcut($out)
  if ($existing.TargetPath -ne $env:ELYSIUM_LINK_EXE -or $existing.Arguments -ne $arguments) { throw 'An unrelated Elysium shortcut already exists on the desktop.' }
  $existing.IconLocation=$env:ELYSIUM_LINK_ICON+',0'
  $existing.Save()
  Write-Output $out
  exit
}
$tmp=Join-Path $desktop ('.elysium-'+[guid]::NewGuid()+'.lnk')
try {
  $s=$w.CreateShortcut($tmp)
  $s.TargetPath=$env:ELYSIUM_LINK_EXE
  $s.Arguments=$arguments
  $s.WorkingDirectory=$env:ELYSIUM_LINK_CWD
  $s.IconLocation=$env:ELYSIUM_LINK_ICON+',0'
  $s.Description='Elysium living-room launcher in Brave'
  $s.Save()
  [IO.File]::Move($tmp,$out)
  Write-Output $out
} finally {
  if (Test-Path -LiteralPath $tmp){ Remove-Item -LiteralPath $tmp -Force }
}
'''
    res=subprocess.run([powershell,"-NoProfile","-NonInteractive","-Command",code],
        env=env,capture_output=True,text=True,errors="replace",timeout=25,
        creationflags=subprocess.CREATE_NO_WINDOW)
    if res.returncode:
        reason=res.stderr.strip().splitlines()
        raise ValueError(reason[0] if reason else "Windows could not create the desktop shortcut.")
    return "Created Elysium on your desktop with its own icon."


def make_shortcut(root,accent="b0e7f0"):
    if not (root/"start_launcher.py").is_file():
        raise ValueError("This is the older helper. Apply the v35 launcher upgrade from the README once.")
    if not find_brave():
        raise ValueError("Brave is not installed. Run the Elysium installer to set it up.")
    if os.name=="nt":
        return windows_shortcut(root,accent)
    if sys.platform.startswith("linux"):
        return linux_shortcut(root)
    raise ValueError("The launcher shortcut supports Windows and Linux.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ensure",action="store_true",required=True)
    parser.parse_args()
    try:
        ensure_brave()
    except (OSError,ValueError,subprocess.SubprocessError) as err:
        sys.exit("Brave setup stopped: "+str(err))
    print("Brave is available.")

if __name__=="__main__":
    main()
