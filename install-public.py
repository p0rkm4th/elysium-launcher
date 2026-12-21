"""Install the public Brave launcher or upgrade its v34 bridge in the same folder."""
import argparse
import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from desktop_tools import ensure_brave
from elysium_update import Install, atomic, regular

ROOT=Path(__file__).resolve().parent
FILES=("desktop_tools.py","start_launcher.py","elysium_update.py","elysium-version.txt",
       "open-elysium-linux.sh","Open-Elysium-Windows.cmd","Elysium/Elysium.html",
       "Elysium/glance-palette.js","Elysium/fit26.js","Elysium/launcher.js","Elysium/update-ui.js")

def path_at(root,name):
    p=root
    for part in Path(name).parts[:-1]:
        p=Install.directory(p/part)
    return p/Path(name).name

def upgrade(dest):
    if (dest/"Elysium/private26.js").exists() or not (dest/"Elysium/launcher.js").is_file():
        raise ValueError("This path is not a public Elysium install. Private installs were left untouched.")
    for name in FILES:
        path=path_at(dest,name)
        if path.exists() or path.is_symlink():
            regular(path)
    stamp=datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup=dest/(".elysium-launcher-backup-"+stamp)
    rollback={}
    backup.mkdir()
    try:
        for name in FILES:
            path=path_at(dest,name)
            if path.is_file():
                b=backup/name
                b.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(path,b)
                rollback[name]=b
            else:
                rollback[name]=None
            atomic(path,regular(ROOT/name).read_bytes())
            if name.endswith(".sh"): path.chmod(0o755)
    except BaseException:
        for name,b in rollback.items():
            path=path_at(dest,name)
            if b is not None: shutil.copy2(b,path)
            else: path.unlink(missing_ok=True)
        raise
    print(f"Launcher upgraded in place. Previous launcher files: {backup}",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upgrade",action="store_true",help="Replace only known public launcher files, keeping the path and profile")
    p.add_argument("--no-open",action="store_true",help=argparse.SUPPRESS)
    args=p.parse_args()
    if sys.version_info<(3,9): raise ValueError("Python 3.9+ is required.")
    dest=Path.home()/"Elysium-TV"
    exists=dest.exists() or dest.is_symlink()
    if exists:
        Install.directory(dest)
        if not args.upgrade: raise ValueError("Elysium-TV already exists. Use --upgrade only for the public copy.")
        if (dest/"Elysium/private26.js").exists() or not (dest/"Elysium/launcher.js").is_file():
            raise ValueError("This path is not a public Elysium install. Private installs were left untouched.")
    elif args.upgrade:
        raise ValueError("No public Elysium-TV installation to upgrade.")
    ensure_brave() # Do not install or replace Elysium files until Brave is available.
    if exists:
        upgrade(dest)
    else:
        with tempfile.TemporaryDirectory(prefix=".elysium-install-",dir=dest.parent) as tp:
            stage=Path(tp)/"elysium"
            shutil.copytree(ROOT,stage,ignore=shutil.ignore_patterns(".git","__pycache__",".elysium-update","elysium-helper.log"))
            if dest.exists() or dest.is_symlink(): raise ValueError("Elysium-TV appeared during setup; nothing overwritten.")
            (stage/".elysium-welcome.pending").touch(exist_ok=False)
            stage.rename(dest)
    launcher=dest/"Open-Elysium-Windows.cmd"
    if os.name=="nt":
        py=str(Path(sys.executable).resolve())
        if any(c in py for c in '%\r\n"'): raise ValueError("Unsupported character in Python's install path.")
        atomic(launcher,(f'@echo off\r\n"{py}" "%~dp0start_launcher.py"\r\nif errorlevel 1 pause\r\n').encode("mbcs"))
    call=[sys.executable,str(dest/"start_launcher.py")]
    if args.no_open: call.append("--no-open")
    subprocess.run(call,check=True)

if __name__=="__main__":
    try: main()
    except (OSError,ValueError,subprocess.SubprocessError) as err:
        sys.exit("Public Elysium setup stopped: "+str(err))
