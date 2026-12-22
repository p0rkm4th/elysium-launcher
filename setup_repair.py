"""Local, edition-aware repair from a downloaded Elysium source ZIP."""
import contextlib
import datetime
import html
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, ProxyHandler, build_opener

from elysium_update import Install, SHARED, FILES, PORTS, BASE_VERSION, atomic, regular, extension_status

NATIVE = ("desktop_tools.py", "start_launcher.py", "elysium_update.py", "open-elysium-linux.sh",
          "Open-Elysium-Windows.cmd", "play_setup.py", "starter_arcade.py", "play-launch-client",
          "install-public.py", "setup_repair.py", "Setup-Elysium-Windows.cmd", "Setup-Elysium-Linux.sh")
PUBLIC_EXTRA = ("update-ui.js", "setup-flashpoint.py", "windows_clients.py", "Results/manifest.json")
PRIVATE_EXTRA = ("Results/start.css", "setup-flashpoint.py", "windows_clients.py")
TEST_MARKER = ".elysium-update/test-revision"
VERSION_MARKER = ".elysium-update/version"
PENDING = ".elysium-setup-pending"

def safe_path(root, name, create=False):
    p = root
    for part in name.split("/")[:-1]:
        p = p / part
        if create and not p.exists() and not p.is_symlink():
            p.mkdir()
        Install.directory(p)
    target = p / name.split("/")[-1]
    if target.exists() or target.is_symlink():
        regular(target)
        if getattr(target.lstat(), "st_file_attributes", 0) & 0x400:
            raise ValueError("Setup cannot replace a linked app file.")
    return target

def edition(root):
    app = Install.directory(root / "Elysium")
    private = ("private26.js", "theme27.js", "wallpapers27.js", "catalog27.js")
    if any((app/n).exists() or (app/n).is_symlink() for n in private) or (root/"Elysium-private-starter-tabs.json").exists() or (root/"PRIVATE-START-HERE.md").exists():
        return "private"
    if (app/"launcher.js").is_file() or (app/"launcher.css").is_file():
        return "public"
    entry = app/"Elysium.html"
    if entry.is_file() and b"launcher.js" in regular(entry).read_bytes()[:1024*1024]:
        return "public"
    raise ValueError("Could not identify this existing Elysium edition. No files changed.")

def paths(channel):
    extras = PUBLIC_EXTRA if channel == "public" else PRIVATE_EXTRA
    return set(NATIVE) | {"elysium-version.txt", VERSION_MARKER, TEST_MARKER} | {
        "Elysium/"+n for n in FILES[channel] | set(extras)}

def number(path, default=None):
    if not path.exists() and not path.is_symlink(): return default
    v = regular(path).read_text().strip()
    if not re.fullmatch(r"[1-9][0-9]{0,5}", v):
        raise ValueError("Invalid existing Elysium version marker; repair stopped.")
    return int(v)

def version(root):
    base=number(root/"elysium-version.txt",BASE_VERSION)
    state=root/".elysium-update"
    if state.exists() or state.is_symlink():Install.directory(state)
    active=number(state/"version",BASE_VERSION)
    script=root/"Elysium/glance-palette.js"
    if script.is_file():
        match=re.search(rb"^const ELYSIUM_BUILD = ([0-9]{1,6});$",regular(script).read_bytes(),re.M)
        if match: active=max(active,int(match.group(1)))
    return max(base,active),number(root/TEST_MARKER)

def source_version(source):
    return number(source/"elysium-version.txt"),number(source/"elysium-test-build.txt")

@contextlib.contextmanager
def setup_lock(root):
    path=safe_path(root,".elysium-setup.lock")
    with path.open("a+b") as f:
        if os.name=="nt":
            import msvcrt
            if not f.tell():f.write(b"0");f.flush()
            f.seek(0)
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:raise ValueError("Another Elysium setup is running.")
        else:
            import fcntl
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:raise ValueError("Another Elysium setup is running.")
        yield

def recover(root, channel):
    pending=root/PENDING
    if not pending.exists() and not pending.is_symlink():return
    Install.directory(pending)
    record=json.loads(regular(pending/"backup.json").read_text())
    if record.get("channel")!=channel or not isinstance(record.get("files"),list):
        raise ValueError("Setup recovery does not match this Elysium edition.")
    allowed=paths(channel)
    for i,item in enumerate(record["files"]):
        name=item["name"]
        if name not in allowed:raise ValueError("Unexpected setup recovery path.")
        target=safe_path(root,name,True)
        if item["present"]:
            atomic(target,regular(pending/str(i)).read_bytes())
            if os.name!="nt":target.chmod(item["mode"])
        elif target.exists():target.unlink()
    last=pending/"previous-updater-backup"
    if last.exists():
        Install.directory(last)
        dest=root/".elysium-update/last"
        if dest.exists():raise ValueError("Existing updater backup needs manual recovery.")
        os.rename(last,dest)
    shutil.rmtree(pending)

def local_page(port,path,form=None):
    origin=f"http://127.0.0.1:{port}"
    req=Request(origin+path,data=urlencode(form).encode() if form is not None else None,
                headers={"Origin":origin} if form is not None else {})
    with build_opener(ProxyHandler({})).open(req,timeout=4) as r:
        return html.unescape(r.read(256*1024).decode("utf-8"))

def legacy_stop(root,channel,port):
    """Stop only the verified loopback listener belonging to this exact user/install."""
    target=str(root/"elysium_update.py")
    if os.name=="nt":
        ps=shutil.which("powershell.exe")
        if not ps:raise ValueError("Restart Windows, then run Elysium setup again.")
        script=r'''$ErrorActionPreference='Stop';$pids=@(Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort ([int]$env:ELY_PORT) -State Listen|Select-Object -ExpandProperty OwningProcess -Unique);if($pids.Count -ne 1){exit 2};$p=Get-CimInstance Win32_Process -Filter ("ProcessId="+$pids[0]);$owner=Invoke-CimMethod -InputObject $p -MethodName GetOwnerSid;if($owner.Sid -ne [Security.Principal.WindowsIdentity]::GetCurrent().User.Value){exit 3};$x=[regex]::Escape($env:ELY_HELPER);$c=[regex]::Escape($env:ELY_CHANNEL);if($p.Name -notmatch '^python(w|[0-9.]*)?\.exe$' -or $p.CommandLine -notmatch ('^("[^"]+"|\S+)\s+("'+$x+'"|'+$x+')\s+--channel\s+'+$c+'\s*$')){exit 4};$proc=Get-Process -Id $pids[0];$proc.Kill();$proc.WaitForExit(4000)|Out-Null'''
        out=subprocess.run([ps,"-NoProfile","-NonInteractive","-Command",script],env=dict(os.environ,ELY_PORT=str(port),ELY_HELPER=target,ELY_CHANNEL=channel),capture_output=True,timeout=10)
        if out.returncode:raise ValueError("Could not safely restart the old Elysium helper. Restart Windows and retry.")
        return
    if not Path("/proc/net/tcp").is_file():raise ValueError("Restart the computer and retry setup.")
    inodes={row.split()[9] for row in Path("/proc/net/tcp").read_text().splitlines()[1:]
            if len(row.split())>9 and row.split()[1]==f"0100007F:{port:04X}" and row.split()[3]=="0A"}
    hits=[]
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():continue
        try:
            if p.stat().st_uid!=os.getuid():continue
            args=(p/"cmdline").read_bytes().rstrip(b"\0").split(b"\0")
            if len(args)!=4 or os.fsdecode(args[1])!=target or args[2:]!=[b"--channel",channel.encode()]:continue
            sockets={"socket:["+i+"]" for i in inodes}
            for fd in (p/"fd").iterdir():
                try:
                    if os.readlink(fd) in sockets:hits.append(int(p.name));break
                except OSError:continue
        except OSError:continue
    if len(hits)!=1:raise ValueError("Could not safely restart the old Elysium helper. Restart the computer and retry.")
    import signal
    os.kill(hits[0],signal.SIGTERM)

def stop_helper(root,channel):
    port=PORTS[channel]
    try:page=local_page(port,"/desktop")
    except HTTPError:raise ValueError("The Elysium helper port is occupied by an unrecognized service.")
    except OSError:
        import socket
        with socket.socket() as s:
            s.settimeout(.2)
            if s.connect_ex(("127.0.0.1",port))==0:raise ValueError("Elysium helper is not responding. Restart the computer and retry.")
        return
    if "Elysium Launcher Setup" not in page or "Install: "+str(root)+"</p>" not in page:
        raise ValueError("Another Elysium installation is using the local helper. Close it first.")
    token=re.search(r'name="token" value="([A-Za-z0-9_-]+)"',page)
    if not token:raise ValueError("Could not verify the running Elysium helper.")
    try:
        reply=local_page(port,"/setup-pause",{"token":token[1]})
        if "Setup helper paused." not in reply:raise ValueError("Finish any running Play setup, then retry.")
    except HTTPError as err:
        if err.code!=404:raise
        status=local_page(port,"/play")
        if "Install and link Play apps" not in status or "Setup is running" in status:
            raise ValueError("Finish Play Setup before repairing Elysium.")
        legacy_stop(root,channel,port)
    for _ in range(30):
        try:local_page(port,"/desktop")
        except OSError:return
        time.sleep(.2)
    raise ValueError("The old Elysium helper did not stop. Restart the computer and retry.")

def repair(root,source,channel):
    """No delete of user files; recover interrupted writes and back up each replacement."""
    root=root.resolve()
    source_ver, test_revision=source_version(source)
    if not source_ver:raise ValueError("The setup source is missing its version.")
    with setup_lock(root):
        if (root/PENDING).exists():stop_helper(root,channel)
        recover(root,channel)
        current,old_test=version(root)
        if current>source_ver or (old_test and source_ver==current and (not test_revision or old_test>test_revision)):
            return "This installation is newer or on the testing channel. App files were left unchanged."
        # An interrupted ordinary updater must finish its recovery before setup.
        state=root/".elysium-update"
        if (state/"pending").exists():
            stop_helper(root,channel);Install(root,channel).recover()
        # Private layout, artwork, manifest and pairing are deliberately not replaced.
        if channel=="private":
            regular(root/"Elysium/private26.js");regular(root/"Elysium/Elysium.html")
            manifest=root/"Elysium/Results/manifest.json"
            try:json.loads(regular(manifest).read_text(encoding="utf-8"))
            except (OSError,ValueError):raise ValueError("The personal Helper manifest is damaged. Restore it from your original personal ZIP; the public setup cannot safely recreate private pairing configuration.")
        entries={}
        for name in sorted(paths(channel)-{VERSION_MARKER,TEST_MARKER}):
            entries[name]=regular(source/name).read_bytes()
        if os.name=="nt":
            py=str(Path(sys.executable).resolve())
            if any(c in py for c in '%\r\n"'):raise ValueError("Unsupported character in Python path.")
            entries["Open-Elysium-Windows.cmd"]=(f'@echo off\r\n"{py}" "%~dp0start_launcher.py"\r\nif errorlevel 1 pause\r\n').encode("mbcs")
        entries[VERSION_MARKER]=str(source_ver).encode()
        if test_revision:entries[TEST_MARKER]=str(test_revision).encode()
        elif old_test and source_ver>current:entries[TEST_MARKER]=None
        changed={}
        for name,data in entries.items():
            target=safe_path(root,name,True)
            if (target.exists() if data is None else not target.exists() or target.read_bytes()!=data):changed[name]=data
        if changed:
            stop_helper(root,channel)
            pending=root/PENDING
            staging=Path(root/(".elysium-setup-stage-"+datetime.datetime.now().strftime("%Y%m%d%H%M%S%f")))
            staging.mkdir()
            try:
                records=[]
                for i,name in enumerate(changed):
                    target=safe_path(root,name)
                    rec={"name":name,"present":target.is_file(),"mode":stat.S_IMODE(target.stat().st_mode) if target.is_file() else 0o644}
                    records.append(rec)
                    if rec["present"]:atomic(staging/str(i),target.read_bytes())
                atomic(staging/"backup.json",json.dumps({"channel":channel,"files":records}).encode())
                os.rename(staging,pending)
                try:
                    for name,data in changed.items():
                        target=safe_path(root,name)
                        if data is None:target.unlink(missing_ok=True);continue
                        atomic(target,data)
                        if os.name!="nt":target.chmod(0o755 if name.endswith(".sh") or name=="play-launch-client" else 0o644)
                    _,missing=extension_status(Install(root,channel))
                    if missing:raise ValueError("Missing Helper files: "+", ".join(missing))
                    last=state/"last"
                    if last.exists():os.rename(Install.directory(last),pending/"previous-updater-backup")
                    backup=root/(".elysium-launcher-backup-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
                    os.rename(pending,backup)
                except BaseException:
                    recover(root,channel);raise
            finally:
                if staging.exists():shutil.rmtree(staging)
        else:
            _,missing=extension_status(Install(root,channel))
            if missing:raise ValueError("Missing Helper files: "+", ".join(missing))
        return ("Updated" if source_ver>current or (test_revision or 0)>(old_test or 0) else "Repaired")+" Elysium in place. Original app files were backed up; personal data stayed where it was."
