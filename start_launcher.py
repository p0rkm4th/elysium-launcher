"""Launch Brave and the per-user Elysium helper without tying them to a terminal."""
import argparse
import html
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

from elysium_update import PORTS, regular, smart_library_resume_protocol
from desktop_tools import find_brave,extend_home_overlay_manifest,extend_private_watch_results,extend_private_rom_search,register_helper_protocol,helper_protocol_scheme,lighting_protocol_request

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
    if not endpoint_ok(PORTS[channel]):
        # Native updates may briefly leave the old socket in teardown.
        # Retry a few times only in that explicit restart path.
        for attempt in range(4 if args.retry_start else 1):
            if endpoint_ok(PORTS[channel]):break
            with tempfile_log() as out:
                proc=subprocess.Popen([sys.executable,str(helper),"--channel",channel],cwd=ROOT,
                            stdin=subprocess.DEVNULL,stdout=out,stderr=out,**detach())
            for _ in range(40):
                if endpoint_ok(PORTS[channel]) or proc.poll() is not None:break
                time.sleep(.2)
            if endpoint_ok(PORTS[channel]):break
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:break
            if args.retry_start:time.sleep(.5+attempt*.6)
        if not endpoint_ok(PORTS[channel]):
            if request:write_recovery(app,request,"failed","Helper is not responding. Open Elysium from its installed launcher once.")
            raise ValueError("Settings helper did not answer. See elysium-helper.log in this folder.")
    if request:write_recovery(app,request,"ready","Local helper is responding.")
    if not args.no_open:
        pending=ROOT/".elysium-welcome.pending"
        target=(f"http://127.0.0.1:{PORTS[channel]}/welcome" if channel=="public" and pending.is_file() else entry.as_uri())
        subprocess.Popen([*command,target],cwd=ROOT,stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**detach())
    print("Elysium launcher and settings helper are ready.")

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
