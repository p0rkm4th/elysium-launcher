"""Launch Brave and the per-user Elysium helper without tying them to a terminal."""
import argparse
import html
import io
import socket
import zipfile
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import build_opener,ProxyHandler,Request
from urllib.parse import urlencode

from elysium_update import PORTS, regular, smart_library_resume_protocol, Install, FILES, NATIVE_FILES, LIMIT, atomic, repair_extension_stylesheet
from desktop_tools import find_brave,extend_home_overlay_manifest,extend_private_watch_results,extend_private_rom_search,register_helper_protocol,helper_protocol_scheme,lighting_protocol_request,write_new

ROOT=Path(__file__).resolve().parent

def detach():
    if os.name=="nt":
        return {"creationflags":subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session":True}

def endpoint_state(port):
    try:
        with build_opener(ProxyHandler({})).open(f"http://127.0.0.1:{port}/status",timeout=1.5) as res:
            state=json.loads(res.read(4096))
        identity=hashlib.sha256(os.path.normcase(str(ROOT.resolve())).encode("utf-8")).hexdigest()
        channel=next((k for k,v in PORTS.items() if v==port),None)
        if state.get("service")=="elysium-helper" and state.get("channel")==channel and state.get("install")==identity:return state
    except (OSError,URLError,ValueError,AttributeError):pass
    return None


def endpoint_ok(port):
    if endpoint_state(port):return True
    opener=build_opener(ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/desktop",timeout=.7) as res:
            page=html.unescape(res.read(128*1024).decode("utf-8"))
        return "Elysium Launcher Setup" in page and "Install: "+str(ROOT)+"</p>" in page
    except (OSError,URLError,ValueError):
        return False


def recovery_request(uri,channel):
    prefix=helper_protocol_scheme(channel)+"://recover/"
    match=re.fullmatch(re.escape(prefix)+r"([0-9a-f]{32})/?",uri or "")
    if not match:raise ValueError("Unrecognized Elysium recovery link.")
    return match[1]


def write_recovery(app,request,state,message):
    from elysium_update import atomic
    target=app/"helper-recovery-status.js"
    if target.is_symlink() or (target.exists() and not target.is_file()):raise ValueError("Helper recovery status path is not a regular file.")
    record={"request":request,"state":state,"message":message,"at":int(time.time())}
    atomic(target,("window.ElysiumHelperRecovery="+json.dumps(record)+";\n").encode("utf-8"))


def request_restart(port):
    """Restart only the verified install via the local nonce-protected action."""
    before=endpoint_state(port)
    if not before or not before.get("instance"):return None
    origin=f"http://127.0.0.1:{port}";opener=build_opener(ProxyHandler({}))
    with opener.open(origin+"/desktop",timeout=3) as r:page=r.read(128*1024).decode()
    token=re.search(r'name="token" value="([A-Za-z0-9_-]+)"',page)
    if not token:return None
    req=Request(origin+"/restart-helper",data=urlencode({"token":token[1]}).encode(),headers={"Origin":origin})
    with opener.open(req,timeout=5) as r:answer=r.read(128*1024).decode()
    if "Helper restart postponed" in answer:return False
    if "Restarting local Elysium helper" not in answer:return None
    for _ in range(40):
        time.sleep(.3);state=endpoint_state(port)
        if state and state.get("instance")!=before["instance"]:return True
    return None

def startup_targets(install):
    """Only the existing update allowlist: no profile, wallpaper or game data."""
    targets={}
    for name in sorted(FILES[install.channel] | NATIVE_FILES):
        if name in ("Elysium.html","Results/manifest.json"):continue
        base=install.root if name in NATIVE_FILES else install.app
        relative=name.split("/",1)[1] if name in NATIVE_FILES else name
        p=base
        for part in relative.split("/")[:-1]:
            p=p/part
            if not p.exists() and not p.is_symlink():break
            Install.directory(p)
        else:
            targets[name]=p/relative.split("/")[-1]
    return targets


def startup_repair(install):
    """A single bounded local pass. Restore absent app files from this install's
    last complete snapshot of the same edition/version/revision. No network,
    user data, existing-file overwrites, or activation of browser extensions.
    """
    pending=install.state/"pending"
    if pending.exists() or pending.is_symlink():
        return [],["Interrupted update: native recovery must finish first."]
    targets=startup_targets(install)
    restored=[]
    # The legacy omission has a bundled exact stylesheet, even without a cache.
    try:
        start=install.app/"Results"/"start.css"
        if not start.exists() and not start.is_symlink():
            _,missing=repair_extension_stylesheet(install)
            if start.is_file():restored.append("Results/start.css")
    except (OSError,ValueError,TypeError,KeyError,AttributeError):pass
    key={"channel":install.channel,"version":install.version,"revision":install.test_revision}
    cache=install.state/"startup-cache.zip"
    missing=[n for n,p in targets.items() if not p.exists() and not p.is_symlink()]
    invalid=[]
    for n,p in targets.items():
        if n in missing:continue
        try:
            if not regular(p).stat().st_size:invalid.append(n)
        except (OSError,ValueError):invalid.append(n)
    usable=False
    if cache.exists() or cache.is_symlink():
        try:
            if regular(cache).stat().st_size>LIMIT:raise ValueError("Startup cache too large")
            with zipfile.ZipFile(cache) as z:
                infos=z.infolist()
                if len(infos)>len(targets)+1 or sum(i.file_size for i in infos)>LIMIT or len({i.filename for i in infos})!=len(infos):raise ValueError("Invalid startup cache")
                if z.getinfo("startup.json").file_size>64*1024:raise ValueError("Invalid startup manifest")
                meta=json.loads(z.read("startup.json"))
                hashes=meta["files"]
                if meta["key"]!=key or not isinstance(hashes,dict) or set(hashes)!=set(z.namelist())-{"startup.json"} or set(hashes)-set(targets):raise ValueError("Cache is for a different application build")
                usable=True
                # Verify all recovery bytes before writing any file.
                data={n:z.read(n) for n in missing if n in hashes}
                if any(not raw or hashlib.sha256(raw).hexdigest()!=hashes[n] for n,raw in data.items()):raise ValueError("Startup cache failed checksum")
                for n,raw in data.items():
                    if pending.exists() or pending.is_symlink():break
                    p=targets[n];Install.directory(p.parent)
                    if p.exists() or p.is_symlink():continue
                    write_new(p,raw,0o755 if n.endswith(".sh") else 0o644);restored.append(n)
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile):usable=False
    missing=[n for n,p in targets.items() if not p.exists() and not p.is_symlink()]
    # Cache only once per version after a clean startup. This is a local
    # last-known-good copy, not a signature or remote integrity claim.
    skipped=(FILES[install.channel] | NATIVE_FILES)-set(targets)-{"Elysium.html","Results/manifest.json"}
    if not usable and not missing and not invalid and not skipped and not pending.exists() and not pending.is_symlink():
        try:
            data={}
            total=0
            for n,p in targets.items():
                p=regular(p);total+=p.stat().st_size
                if total>LIMIT-65536:raise ValueError("Startup cache exceeds size limit")
                data[n]=p.read_bytes()
            out=io.BytesIO()
            with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
                z.writestr("startup.json",json.dumps({"key":key,"files":{n:hashlib.sha256(raw).hexdigest() for n,raw in data.items()}}))
                for n,raw in data.items():z.writestr(n,raw)
            if key=={"channel":install.channel,"version":install.version,"revision":install.test_revision} and not pending.exists() and not pending.is_symlink() and not cache.is_symlink():
                atomic(cache,out.getvalue())
        except (OSError,ValueError,TypeError,zipfile.BadZipFile):pass
    # Missing directories and invalid existing files are never recreated or replaced.
    return restored,sorted(set(missing+invalid+list(skipped)))


def write_startup_status(app,state,message):
    target=app/"startup-status.js"
    if target.is_symlink() or (target.exists() and not target.is_file()):return
    record={"state":state,"message":message[:500],"at":int(time.time())}
    atomic(target,("window.ElysiumStartupStatus="+json.dumps(record)+";\n").encode("utf-8"))


def port_occupied(port):
    # Never stop an unknown process or send commands to a different install.
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        sock.settimeout(.15)
        return sock.connect_ex(("127.0.0.1",port))==0


def ensure_helper(helper,channel,retry=False):
    port=PORTS[channel]
    if endpoint_ok(port):return True
    # Normal startup also recovers cleanly from a transient failed launch.
    # If another process binds first, wait briefly for identity, never kill it.
    for attempt in range(3 if retry else 2):
        if endpoint_ok(port):return True
        if port_occupied(port):
            for _ in range(5):
                time.sleep(.3)
                if endpoint_ok(port):return True
            if port_occupied(port):return False
        with tempfile_log() as out:
            proc=subprocess.Popen([sys.executable,str(helper),"--channel",channel],cwd=ROOT,
                                  stdin=subprocess.DEVNULL,stdout=out,stderr=out,**detach())
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            if endpoint_ok(port):return True
            if proc.poll() is not None:break
            time.sleep(.2)
        if proc.poll() is None:
            # Only terminate the child this launch created.
            proc.terminate()
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:return False
        if endpoint_ok(port):return True
        time.sleep(.4+attempt*.4)
    return endpoint_ok(port)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--no-open",action="store_true",help=argparse.SUPPRESS)
    p.add_argument("--retry-start",action="store_true",help=argparse.SUPPRESS)
    p.add_argument("--recover-uri",help=argparse.SUPPRESS)
    args=p.parse_args()
    app=ROOT/"Elysium" if (ROOT/"Elysium").is_dir() else ROOT
    entry=regular(app/"Elysium.html")
    channel="private" if (app/"private26.js").is_file() else "public"
    request=None
    if args.recover_uri is not None:
        if lighting_protocol_request(ROOT,channel,args.recover_uri):return
        if smart_library_resume_protocol(ROOT,channel,args.recover_uri):return
        request=recovery_request(args.recover_uri,channel);args.no_open=True;args.retry_start=True
        # A browser can request only recovery, never arbitrary execution.
        # Avoid repeatedly restarting a service on rapid link clicks.
        marker=app/"helper-recovery-status.js"
        try:
            old=json.loads(regular(marker).read_text(encoding="utf-8").removeprefix("window.ElysiumHelperRecovery=").strip().rstrip(";"))
            recent=time.time()-old.get("at",0)<8
        except (OSError,ValueError,TypeError):recent=False
        if recent and endpoint_ok(PORTS[channel]):
            write_recovery(app,request,"ready","Helper is already responding; no additional restart needed.");return
        write_recovery(app,request,"working","Connecting to the local helper…")
        try:
            if endpoint_state(PORTS[channel]):
                restarted=request_restart(PORTS[channel])
                if restarted is True:write_recovery(app,request,"ready","Local helper restarted and verified.");return
                if restarted is False:write_recovery(app,request,"busy","Finish Play Setup or cancel the sleep timer before restarting.");return
        except (OSError,ValueError,URLError):pass
    else:
        try:register_helper_protocol(ROOT,channel)
        except (OSError,ValueError,subprocess.SubprocessError) as err:print("Helper recovery link not registered: "+str(err),flush=True)
    repaired,issues=[],[]
    try:
        repaired,issues=startup_repair(Install(ROOT,channel))
    except (OSError,ValueError,TypeError,zipfile.BadZipFile) as err:
        issues=["Startup file check could not finish: "+str(err)]
    if channel=="private":
        # Preserve personal rules and only extend the opt-in host list.
        try:extend_home_overlay_manifest(app)
        except (OSError,ValueError,TypeError) as err:print("Helper overlay permissions not migrated: "+str(err),flush=True)
        try:extend_private_watch_results(app)
        except (OSError,ValueError,TypeError) as err:print("Search catalog not migrated: "+str(err),flush=True)
        try:extend_private_rom_search(app)
        except (OSError,ValueError,TypeError) as err:print("ROM search not migrated: "+str(err),flush=True)
    helper=regular(ROOT/"elysium_update.py")
    command=[] if args.no_open else find_brave()
    if not command and not args.no_open:
        raise ValueError("Brave isn't installed. Run the setup command from the README.")
    try:ready=ensure_helper(helper,channel,args.retry_start)
    except (OSError,ValueError,subprocess.SubprocessError) as err:
        ready=False;issues.append("Helper launch: "+str(err))
    if not ready:
        if request:write_recovery(app,request,"failed","Helper is not responding. Reopen Elysium and use Repair Center.")
        issues.append("Local helper unavailable; launch remains usable offline. Reopen Elysium or use Helper recovery.")
    elif request:write_recovery(app,request,"ready","Local helper is responding.")
    message=("Recovered "+", ".join(repaired)+". " if repaired else "")+("Check Repair Center: "+", ".join(issues) if issues else "Local startup checks passed. Browser extension permissions remain under your control.")
    try:write_startup_status(app,"degraded" if issues else "ready",message)
    except (OSError,ValueError):pass
    if not ready and args.no_open:
        raise ValueError("Settings helper did not answer. See elysium-helper.log in this folder.")
    if not args.no_open:
        pending=ROOT/".elysium-welcome.pending"
        target=(f"http://127.0.0.1:{PORTS[channel]}/welcome" if ready and channel=="public" and pending.is_file() else entry.as_uri())
        subprocess.Popen([*command,target],cwd=ROOT,stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**detach())
    if not ready:print("Elysium opened offline; settings helper unavailable.",flush=True)
    else:print("Elysium launcher and settings helper are ready.")

def tempfile_log():
    p=ROOT/"elysium-helper.log"
    if p.is_symlink() or (p.exists() and not p.is_file()):
        raise ValueError("The helper log path is not a regular file.")
    return p.open("ab")

if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,subprocess.SubprocessError) as err:
        if sys.stderr is None and os.name=="nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0,str(err),"Elysium",0x30)
            sys.exit(1)
        sys.exit("Elysium stopped: "+str(err))
