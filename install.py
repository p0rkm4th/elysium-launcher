#!/usr/bin/env python3
"""Copy Elysium to a fresh folder. No root, network calls, or dependencies."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

ROOT = Path(__file__).resolve().parent
KINDS = {"watch", "play", "work"}
MAX_BACKUP = 262_144

def validate_url(x):
    if not isinstance(x, str) or not x or len(x) > 1600:
        raise ValueError("Each shortcut needs an HTTP(S) address.")
    u = urlsplit(x)
    if u.scheme not in {"http", "https"} or not u.hostname or u.username or u.password or re.search(r"[\x00-\x20\x7f\\]", x):
        raise ValueError("Use an HTTP(S) address without embedded credentials or spaces.")
    filtered = [(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not re.search(r"token|secret|password|api[-_]?key|session|auth|access[-_]?key|^key$|^code$|^sig(?:nature)?$",k,re.I)]
    return urlunsplit((u.scheme,u.netloc,u.path,urlencode(filtered),""))

def backup(path):
    with path.expanduser().open("rb") as stream:
        body = stream.read(MAX_BACKUP + 1)
    if len(body) > MAX_BACKUP:
        raise ValueError("Backup is too large.")
    d = json.loads(body)
    if not isinstance(d, dict) or d.get("format") != "elysium.tabs" or type(d.get("version")) is not int or d["version"] != 1:
        raise ValueError("This is not an Elysium v1 backup.")
    tabs = d.get("tabs")
    if not isinstance(tabs, list) or not 1 <= len(tabs) <= 3:
        raise ValueError("Backup does not include a valid tab.")
    seen = set()
    clean_tabs = []
    for t in tabs:
        if not isinstance(t, dict) or t.get("id") not in KINDS or t["id"] in seen:
            raise ValueError("Backup has an unknown or duplicate tab.")
        seen.add(t["id"])
        rows = t.get("shortcuts")
        if not isinstance(rows, list) or len(rows) > 100:
            raise ValueError("Malformed shortcut list.")
        clean = {"id":t["id"],"enabled":t.get("enabled") is not False,"shortcuts":[]}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("name"), str) or not row["name"].strip():
                raise ValueError("A shortcut is missing its name.")
            clean["shortcuts"].append({"name":row["name"][:60], "url":validate_url(row.get("url")),
              "icon":row.get("icon","")[:7] if isinstance(row.get("icon"),str) else "",
              "hidden":row.get("hidden") is True, "kind":"node" if t["id"]=="work" and row.get("kind")=="node" else "link"})
        if "slots" in t:
            if t["id"] != "work" or not isinstance(t["slots"], dict) or len(t["slots"]) > 100:
                raise ValueError("Malformed Work node list.")
            clean["slots"]={name:(validate_url(address) if address else "") for name,address in t["slots"].items()
               if name not in {"__proto__","prototype","constructor"} and 0<len(name)<=60}
        clean_tabs.append(clean)
    settings = d.get("settings")
    clean_settings={}
    if isinstance(settings,dict):
        choices={"navStyle":{"pill","rail","tiles"},"effects":{"adaptive","low","balanced","still","full","quiet","eco"},
          "motion":{"off","ribbon","aurora","stars","rain"},"artwork":{"adaptive","compact","uhd","full","auto"},"wallpaperDetail19":{"auto","compact","uhd"}}
        for key,values in choices.items():
            if isinstance(settings.get(key),str) and settings[key] in values:clean_settings[key]=settings[key]
        if isinstance(settings.get("theme"),str) and re.fullmatch(r"[a-zA-Z0-9-]{1,36}",settings["theme"]):clean_settings["theme"]=settings["theme"]
        for key,bounds in {"delay":(1,180),"interval":(10,3600),"mode":(0,20)}.items():
            if type(settings.get(key)) is int and bounds[0]<=settings[key]<=bounds[1]:clean_settings[key]=settings[key]
        op=settings.get("motionOpacity")
        if type(op) in {int,float} and .1<=op<=.8:clean_settings["motionOpacity"]=op
        for key in ("military","library"):
            if type(settings.get(key)) is bool:clean_settings[key]=settings[key]
    return {"format":"elysium.tabs","version":1,"tabs":clean_tabs,"settings":clean_settings}

def setup_profile(args):
    if args.backup:
        return backup(args.backup)
    work = args.work
    if not args.non_interactive:
        print("1. Watch + Play only   2. Add a Work tab   3. Restore a saved tab backup")
        choice = input("Setup [1]: ").strip()
        if choice == "3":
            return backup(Path(input("Path to backup JSON: ").strip()))
        if choice not in {"", "1", "2"}:
            raise ValueError("Choose 1, 2, or 3.")
        work = choice == "2"
    nodes = []
    if work and not args.non_interactive:
        print("Add any Work nodes now. A blank name finishes setup. You can edit them later.")
        while len(nodes) < 100:
            name = input("Node name: ").strip()
            if not name:
                break
            address = input("Node URL: ").strip()
            try:
                nodes.append({"name": name[:60], "url":validate_url(address), "kind":"node"})
            except ValueError as error:
                print(error)
    return {"format":"elysium.tabs","version":1,"tabs":[{"id":"work","enabled":bool(work),"shortcuts":nodes}],"settings":{}}

def clients():
    home = Path.home()
    data = Path(os.environ.get("XDG_DATA_HOME", home / ".local/share"))
    apps = data / "applications"
    binaries = home / ".local/lib/elysium"
    if not shutil.which("xdg-mime"):
        raise ValueError("xdg-mime is required to set up optional Linux clients.")
    # Do not silently replace an existing local protocol registration.
    desktop = apps / "elysium-protocol.desktop"
    if desktop.exists() or desktop.is_symlink():
        raise ValueError(f"A protocol launcher already exists at {desktop}.")
    if any(c in str(binaries) for c in '\n\r"\\$`%'):
        raise ValueError("Choose a Linux home path without special Desktop Entry characters.")
    apps.mkdir(parents=True, exist_ok=True)
    binaries.mkdir(parents=True, exist_ok=True)
    client = binaries / "launch-client"
    with client.open("xb") as f:
        f.write((ROOT / "tools/launch-client").read_bytes())
    client.chmod(0o755)
    with desktop.open("x", encoding="utf-8") as f:
        f.write(f'[Desktop Entry]\nType=Application\nName=Elysium game client\nExec="{client}" %u\nNoDisplay=true\nTerminal=false\nMimeType=x-scheme-handler/elysium;\n')
    subprocess.run(["xdg-mime","default","elysium-protocol.desktop","x-scheme-handler/elysium"],check=True)

def install(args):
    target = args.target.expanduser().absolute()
    if target.exists() or target.is_symlink():
        raise ValueError("Destination already exists. Export from your existing Elysium and use a fresh Elysium folder; nothing overwritten.")
    if target.name != "Elysium":
        raise ValueError("Name the last folder Elysium so the browser extension recognizes the launcher.")
    if args.clients and os.name != "posix":
        raise ValueError("On Windows use windows_clients.py for native shortcuts, without --clients.")
    from desktop_tools import ensure_brave
    ensure_brave()
    profile = setup_profile(args)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".elysium-",dir=target.parent) as temp:
        staging = Path(temp) / "Elysium"
        shutil.copytree(ROOT / "Elysium", staging)
        for name in ("elysium_update.py", "desktop_tools.py", "start_launcher.py", "elysium-version.txt", "play_setup.py", "starter_arcade.py", "play-launch-client", "Open-Elysium-Windows.cmd", "open-elysium-linux.sh"):
            shutil.copy2(ROOT / name, staging / name)
        # Double-encode as inert JSON strings; imported text never becomes executable JavaScript.
        data = json.dumps(json.dumps(profile, ensure_ascii=True), ensure_ascii=True)
        (staging / "setup-profile.js").write_text(f"window.ElysiumSetup = JSON.parse({data});\n", encoding="utf-8")
        if target.exists() or target.is_symlink():
            raise ValueError("Destination appeared during setup; nothing overwritten.")
        staging.rename(target)
    print(f"Installed: {target / 'Elysium.html'}")
    print(f"Optional: load this unpacked extension in Brave/Chromium, then enable Allow access to file URLs: {target / 'Results'}")
    if args.clients:
        clients()
        print("Optional Linux game client links enabled. Install each client separately.")

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--target", type=Path, default=Path.home() / "Downloads/Elysium")
    choices=cli.add_mutually_exclusive_group()
    choices.add_argument("--backup", type=Path, help="Restore an all-tabs or single-tab JSON backup.")
    choices.add_argument("--work", action="store_true", help="Enable an empty Work tab in non-interactive setup.")
    cli.add_argument("--non-interactive", action="store_true")
    cli.add_argument("--clients", action="store_true", help="Optional: register the fixed Linux client launcher with xdg-mime.")
    args=cli.parse_args()
    if args.work or args.backup:
        args.non_interactive=True
    try:
        install(args)
    except (OSError,ValueError,subprocess.CalledProcessError) as error:
        cli.exit(1,f"Setup stopped: {error}\n")

if __name__ == "__main__":
    main()
