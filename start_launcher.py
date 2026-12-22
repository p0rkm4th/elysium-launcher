"""Launch Brave and the per-user Elysium helper without tying them to a terminal."""
import argparse
import html
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import build_opener,ProxyHandler

from elysium_update import PORTS, regular
from desktop_tools import find_brave,extend_home_overlay_manifest,extend_private_watch_results

ROOT=Path(__file__).resolve().parent

def detach():
    if os.name=="nt":
        return {"creationflags":subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session":True}

def endpoint_ok(port):
    opener=build_opener(ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/status",timeout=1.5) as res:
            state=json.loads(res.read(4096))
        identity=hashlib.sha256(os.path.normcase(str(ROOT.resolve())).encode("utf-8")).hexdigest()
        channel=next((k for k,v in PORTS.items() if v==port),None)
        return state=={"service":"elysium-helper","channel":channel,"install":identity}
    except (OSError,URLError,ValueError):
        pass # Older helpers expose only their exact desktop setup page.
    try:
        with opener.open(f"http://127.0.0.1:{port}/desktop",timeout=.7) as res:
            page=html.unescape(res.read(128*1024).decode("utf-8"))
        return "Elysium Launcher Setup" in page and "Install: "+str(ROOT)+"</p>" in page
    except (OSError,URLError,ValueError):
        return False

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--no-open",action="store_true",help=argparse.SUPPRESS)
    p.add_argument("--retry-start",action="store_true",help=argparse.SUPPRESS)
    args=p.parse_args()
    app=ROOT/"Elysium" if (ROOT/"Elysium").is_dir() else ROOT
    entry=regular(app/"Elysium.html")
    channel="private" if (app/"private26.js").is_file() else "public"
    if channel=="private":
        # Preserve personal rules and only extend the opt-in host list.
        try:extend_home_overlay_manifest(app)
        except (OSError,ValueError,TypeError) as err:print("Helper overlay permissions not migrated: "+str(err),flush=True)
        try:extend_private_watch_results(app)
        except (OSError,ValueError,TypeError) as err:print("Search catalog not migrated: "+str(err),flush=True)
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
            raise ValueError("Settings helper did not answer. See elysium-helper.log in this folder.")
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
