"""Install the public Brave launcher or upgrade its v34 bridge in the same folder."""
import argparse
import datetime
import os
import re
import json
import stat
import zipfile
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from desktop_tools import ensure_brave, prepare_personalization_restore, make_shortcut, _digest_file, open_in_brave
from elysium_update import Install, atomic, regular, repair_extension_stylesheet, SHARED, PORTS
import setup_repair

ROOT=Path(__file__).resolve().parent
def personal_backup_archive(dest,explicit=False):
    # Private recovery stays entirely local. A private backup never silently
    # falls back to a public install or enters the public source distribution.
    home=Path.home()
    backup=home/".elysium-backups"/("private-"+dest.name)
    marker=backup/"restore-pending.json"
    if not marker.is_file():return None
    Install.directory(backup.parent);Install.directory(backup)
    m=json.loads(regular(marker).read_text())
    if m.get("edition")!="private" or m.get("root")!=str(dest.resolve()):
        raise ValueError("Personal backup path does not match this installation.")
    download=home/"Downloads"
    if not download.is_dir():
        raise ValueError("A personal backup was found. Put your original Elysium-Private-TV.zip in Downloads and retry, or use --public-only.")
    files=[p for p in download.iterdir() if re.fullmatch(r"Elysium-Private-TV(?: \(\d+\))?\.zip",p.name) and p.is_file() and not p.is_symlink()]
    if len(files)!=1:
        raise ValueError("A personal backup was found. Keep exactly one Elysium-Private-TV.zip in Downloads, then run setup again. Use --public-only for an unrelated public install.")
    archive=files[0]
    if archive.stat().st_size>2*1024**3:raise ValueError("Personal source ZIP is too large.")
    if m.get("privateBaseSHA256")!=_digest_file(archive) and not explicit:
        if not sys.stdin.isatty():
            raise ValueError("Personal backup found, but the local archive was not verified at backup time. Run setup with --restore-private if this is your trusted source ZIP.")
        answer=input("Personal backup found. Use "+str(archive)+" as its source? [y/N] ").strip().lower()
        if answer not in ("y","yes"):raise ValueError("Personal restore canceled; nothing was installed.")
    return archive

def extract_personal_base(archive,stage):
    # ZIP entries are treated as local input, not executable installer scripts.
    allowed_root={"Elysium-private-starter-tabs.json","Open-Elysium-Windows.cmd","PRIVATE-START-HERE.md","WINDOWS.md","open-elysium-linux.sh"}
    stage.mkdir()
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist()
        if len(entries)>12000 or sum(i.file_size for i in entries)>2*1024**3:raise ValueError("Personal archive is too large.")
        names=set()
        for i in entries:
            n=i.filename.rstrip("/");parts=n.split("/");identity=n.casefold()
            if not n or identity in names or "\\" in n or ":" in n or any(part in ("",".","..") for part in parts) or (parts[0]!="Elysium" and n not in allowed_root):
                raise ValueError("Unexpected personal archive file path.")
            if stat.S_IFMT(i.external_attr>>16) not in (0,stat.S_IFREG,stat.S_IFDIR) or getattr(i,"flag_bits",0)&1:
                raise ValueError("Unsupported personal archive entry.")
            if any(part.endswith((".", " ")) or re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?",part) for part in parts):
                raise ValueError("Unsupported Windows-reserved archive filename.")
            names.add(identity)
            target=stage.joinpath(*parts)
            if i.is_dir():target.mkdir(parents=True,exist_ok=True)
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                with z.open(i) as src,target.open("xb") as out:shutil.copyfileobj(src,out)
    regular(stage/"Elysium/Elysium.html");regular(stage/"Elysium/private26.js")
    # Keep personal layout and artwork; refresh the shared native components
    # and only the user-safe shared application files from this release.
    for n in ("desktop_tools.py","elysium_update.py","start_launcher.py","play_setup.py","starter_arcade.py","play-launch-client","elysium-version.txt","open-elysium-linux.sh","Open-Elysium-Windows.cmd"):
        target=stage/n;atomic(target,regular(ROOT/n).read_bytes())
        if n in ("play-launch-client","open-elysium-linux.sh") and os.name!="nt":target.chmod(0o755)
    for n in SHARED:
        source=regular(ROOT/"Elysium"/n);target=stage/"Elysium"/n
        target.parent.mkdir(parents=True,exist_ok=True);atomic(target,source.read_bytes())
    return stage

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upgrade",action="store_true",help="Repair or update an existing installation in place")
    p.add_argument("--no-open",action="store_true",help=argparse.SUPPRESS)
    p.add_argument("--public-only",action="store_true",help="Ignore a matching personal backup; install the public edition")
    p.add_argument("--restore-private",action="store_true",help="Use a trusted local personal source ZIP for a matching backup")
    p.add_argument("--personal-folder",action="store_true",help="Use the alternate Elysium-TV-Private folder")
    args=p.parse_args()
    if sys.version_info<(3,9): raise ValueError("Python 3.9+ is required.")
    dest=Path.home()/("Elysium-TV-Private" if args.personal_folder else "Elysium-TV")
    alternate=Path.home()/"Elysium-TV-Private"
    if not args.public_only and not args.personal_folder and not dest.exists() and not dest.is_symlink() and alternate.exists():
        dest=alternate
    exists=dest.exists() or dest.is_symlink()
    if exists:
        Install.directory(dest)
        channel=setup_repair.edition(dest)
        if args.public_only and channel!="public":
            raise ValueError("This is a personal install. It was left untouched.")
        ensure_brave()
        print(setup_repair.repair(dest,ROOT,channel),flush=True)
        launcher=regular(dest/"start_launcher.py")
        profile=dest/"Elysium/setup-profile.js"
        if (dest/".elysium-welcome.pending").is_file() and not profile.exists() and not profile.is_symlink():
            atomic(profile,b"window.ElysiumSetup = null;\n")
        if not args.no_open:
            # Only create a missing shortcut; preserve a user's existing icon and launcher.
            try:
                if os.name=="nt":
                    ps=shutil.which("powershell.exe")
                    if ps:
                        desktop=Path(subprocess.check_output([ps,"-NoProfile","-NonInteractive","-Command","[Environment]::GetFolderPath('DesktopDirectory')"],text=True,timeout=8).strip())
                        shortcut=desktop/"Elysium.lnk"
                    else:shortcut=None
                else:shortcut=Path.home()/".local/bin/elysium"
                if shortcut is not None and not shortcut.exists() and not shortcut.is_symlink():
                    print(make_shortcut(dest),flush=True)
            except (OSError,ValueError,subprocess.SubprocessError) as err:print("Shortcut: "+str(err),flush=True)
        subprocess.run([sys.executable,str(launcher)]+(["--no-open"] if args.no_open else []),check=True)
        if not args.no_open and not (dest/".elysium-welcome.pending").exists():
            open_in_brave(f"http://127.0.0.1:{PORTS[channel]}/extensions")
            print("Helper checked. In Brave, reload the installed Elysium Helper or follow the first-time instructions. Do not remove an existing extension.",flush=True)
        return
    elif args.upgrade:
        raise ValueError("No Elysium installation to upgrade.")
    archive=None if exists or args.public_only else personal_backup_archive(dest,args.restore_private)
    channel="private" if archive else "public"
    if archive:
        print("Matching personal backup found. Restoring the local personal edition; nothing will be shared.",flush=True)
    ensure_brave() # Do not install or replace Elysium files until Brave is available.
    if not exists:
        with tempfile.TemporaryDirectory(prefix=".elysium-install-",dir=dest.parent) as tp:
            stage=Path(tp)/"elysium"
            if archive:extract_personal_base(archive,stage)
            else:shutil.copytree(ROOT,stage,ignore=shutil.ignore_patterns(".git","__pycache__",".elysium-update","elysium-helper.log","test-updates"))
            if dest.exists() or dest.is_symlink(): raise ValueError("Elysium-TV appeared during setup; nothing overwritten.")
            # Generated locally; deliberately absent from the source repository.
            profile=stage/"Elysium/setup-profile.js"
            if profile.exists() or profile.is_symlink():
                raise ValueError("The download contains a preconfigured profile; use the clean public ZIP.")
            atomic(profile,b"window.ElysiumSetup = null;\n")
            _, missing=repair_extension_stylesheet(Install(stage,channel))
            if missing:
                raise ValueError("The download is missing extension assets: "+", ".join(missing))
            (stage/".elysium-update").rmdir()
            if channel=="public":(stage/".elysium-welcome.pending").touch(exist_ok=False)
            stage.rename(dest)
            _, test_revision=setup_repair.source_version(ROOT)
            if test_revision:
                ii=Install(dest,channel)
                atomic(ii.state/"test-revision",str(test_revision).encode())
            try:
                restored=prepare_personalization_restore(Install(dest,channel))
                if restored:
                    (dest/".elysium-welcome.pending").unlink(missing_ok=True)
                    print("Personalization found and prepared. Opening restored Elysium.",flush=True)
                    try:print(make_shortcut(dest),flush=True)
                    except (OSError,ValueError,subprocess.SubprocessError) as err:print("Launcher shortcut needs attention: "+str(err),flush=True)
            except (OSError,ValueError,KeyError,TypeError) as err:
                print("Backup was retained; automatic restoration stopped: "+str(err),flush=True)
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
    except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as err:
        sys.exit("Elysium setup stopped: "+str(err))
