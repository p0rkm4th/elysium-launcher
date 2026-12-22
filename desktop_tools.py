"""Open Elysium in Brave, and register user-only launcher entry points."""
import argparse
import html
import json
import re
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




def _valid_dns(name):
    return len(name)<=253 and bool(re.fullmatch(r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?",name))


def tailnet_candidates(data):
    peers=data.get("Peer") or {}
    if not isinstance(peers,dict):
        return []
    out=[]
    for peer in peers.values():
        if not isinstance(peer,dict) or not peer.get("Online"): continue
        dns=str(peer.get("DNSName") or "").rstrip(".").lower()
        if not (_valid_dns(dns) and dns.endswith(".ts.net")): continue
        label=str(peer.get("HostName") or dns.split(".")[0])[:60]
        out.append(dict(name=label,url="https://"+dns+"/",kind="Tailnet node · HTTPS address suggested",icon="@server"))
    return out[:24]


def _dns_name(msg,pos):
    labels=[]; seen=set(); finish=None
    while True:
        if pos>=len(msg) or pos in seen or len(labels)>30: raise ValueError("Unexpected DNS name.")
        seen.add(pos)
        octet=msg[pos];pos+=1
        if octet==0: return ".".join(labels),finish or pos
        if octet&0xc0==0xc0:
            if pos>=len(msg): raise ValueError("Incomplete DNS pointer.")
            finish=finish or pos+1
            pos=((octet&0x3f)<<8)|msg[pos];continue
        if octet>63 or pos+octet>len(msg): raise ValueError("Incomplete DNS label.")
        labels.append(msg[pos:pos+octet].decode("utf-8",errors="replace"));pos+=octet


def _dns_records(msg):
    if len(msg)<12: return []
    _,flags,questions,answer,auth,extra=struct.unpack_from("!6H",msg)
    if not flags&0x8000 or questions>32 or answer+auth+extra>160: return []
    i=12;out=[]
    try:
        for _ in range(questions):
            _,i=_dns_name(msg,i);i+=4
        for _ in range(answer+auth+extra):
            name,i=_dns_name(msg,i)
            rtype,kind,ttl,n=struct.unpack_from("!HHIH",msg,i)
            i+=10
            if i+n>len(msg): return []
            if ttl and kind&0x7fff==1:
                if rtype==12: out.append((name.lower(),"ptr",_dns_name(msg,i)[0]))
                if rtype==33 and n>=7: out.append((name.lower(),"srv",(struct.unpack_from("!H",msg,i+4)[0],_dns_name(msg,i+6)[0])))
            i+=n
    except (ValueError,struct.error,IndexError):
        return []
    return out


def _mdns_candidates(records):
    ptrs={name.lower():(ty,name) for ty,flag,name in records if flag=="ptr" and ty in ("_http._tcp.local","_https._tcp.local")}
    srv={owner:v for owner,flag,v in records if flag=="srv"}
    result=[]
    for key,(ty,full) in ptrs.items():
        if key not in srv: continue
        port,target=srv[key];target=target.rstrip(".").lower()
        if not (1<=port<=65535 and target.endswith(".local") and _valid_dns(target)): continue
        sec=ty=="_https._tcp.local";proto="https" if sec else "http"
        host=target if port==(443 if sec else 80) else f"{target}:{port}"
        result.append(dict(name=full[:-(len(ty)+1)][:60] or target,url=f"{proto}://{host}/",
                           kind="Advertised web service",icon="@dns"))
    return result[:24]


def discover_lan():
    # A bounded DNS-SD multicast query for HTTP(S) advertisements only. No
    # port scans, individual host queries, service fetches, TXT or credentials.
    import socket
    import time
    names=("_http._tcp.local","_https._tcp.local")
    q=lambda n:b"".join(bytes([len(x)])+x.encode("ascii") for x in n.split("."))+b"\0"+struct.pack("!HH",12,0x8001)
    packet=struct.pack("!6H",0,0,2,0,0,0)+b"".join(map(q,names))
    records=[]
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP) as sock:
        sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_TTL,255)
        sock.bind(("",0))
        sock.sendto(packet,("224.0.0.251",5353))
        end=time.monotonic()+1.6
        for _ in range(75):
            remaining=end-time.monotonic()
            if remaining<=0: break
            sock.settimeout(remaining)
            try: data,_=sock.recvfrom(8192)
            except socket.timeout: break
            records.extend(_dns_records(data))
    return _mdns_candidates(records)


def discover_express():
    choices,notes=[],[]
    tail=shutil.which("tailscale") or shutil.which("tailscale.exe")
    if not tail and os.name=="nt" and os.environ.get("ProgramFiles"):
        candidate=Path(os.environ["ProgramFiles"])/"Tailscale/tailscale.exe"
        if candidate.is_file(): tail=str(candidate)
    if tail:
        try:
            res=subprocess.run([tail,"status","--json"],capture_output=True,text=True,timeout=4,check=True)
            choices.extend(tailnet_candidates(json.loads(res.stdout)))
        except (ValueError,OSError,subprocess.SubprocessError):
            notes.append("Tailscale is installed, but its local device list wasn’t available.")
    try: choices.extend(discover_lan())
    except OSError: notes.append("LAN advertisements weren’t readable on this interface.")
    by_url={c["url"]:c for c in choices}
    return list(by_url.values())[:24],notes


WELCOME_THEMES = {
    "abyss":"Abyss","obsidian":"Obsidian","stygian":"Stygian","glacier":"Glacier","viridian":"Viridian",
    "blackout":"Total Blackout","prism":"Midnight Prism","ember":"Ember Glass","ultraviolet":"Ultraviolet",
    "meridian":"Blue Meridian","seafoam":"Sea Glass","obsidian-gold":"Obsidian Gold","rose-quartz":"Rose Quartz",
    "black-ice":"Black Ice","lunar":"Lunar Graphite","hematite":"Hematite","deep-jade":"Deep Jade","twilight":"Twilight Mirror",
}


def welcome_form(nonce, values=None, found=None, notes=(), results=False):
    values={"helper":["on"]} if values is None else values
    one=lambda k:values.get(k,[""])[0]
    choose=lambda current,target: " selected" if current==target else ""
    check=lambda n: " checked" if one(n)=="on" else ""
    out=(f'<form class="welcome" method="post" action="/welcome-save"><input type="hidden" name="token" value="{nonce}">'
         '<fieldset><legend>1. Look and layout</legend><label>Default theme <select name="theme">')
    out+="".join(f'<option value="{k}"{choose(one("theme"),k)}>{v}</option>' for k,v in WELCOME_THEMES.items())
    out+=f'</select></label><label><input type="checkbox" name="work"{check("work")}> Enable the optional Work tab</label></fieldset>'
    out+='<fieldset><legend>2. Shortcuts <span>optional</span></legend><p>Add up to three now. You can add more in Settings.</p>'
    for i in range(3):
        out+=f'<div class="shortcut"><label>Tab<select name="tab{i}">'
        out+="".join(f'<option value="{v}"{choose(one("tab"+str(i)),v)}>{v.title()}</option>' for v in ("watch","play","work"))
        out+=(f'</select></label><label>Name<input name="name{i}" maxlength="60" value="{html.escape(one("name"+str(i)))}"></label>'
              f'<label>Address<input name="url{i}" type="url" placeholder="https://" maxlength="800" value="{html.escape(one("url"+str(i)))}"></label></div>')
    out+='</fieldset><fieldset><legend>Express Work setup <span>optional</span></legend>'
    out+=('<p>Looks at already-connected Tailscale devices and asks your LAN for advertised HTTP(S) services. '
          'No port sweeps, sign-ins or key changes. Check only the services and nodes you want.</p>'
          '<button type="submit" formaction="/welcome-discover" formnovalidate>Find nodes and advertised services</button>')
    for note in notes: out+='<p>'+html.escape(note)+'</p>'
    if results and not found: out+='<p>No advertised web services or online tailnet devices found. You can enter addresses above.</p>'
    if found:
        for i,item in enumerate(found):
            out+=(f'<label><input type="checkbox" name="found" value="{i}"> '
                  f'{html.escape(item["name"])} <small>{html.escape(item["kind"])} · {html.escape(item["url"])}</small></label>')
        out+='<p>Selected suggestions enable Work. Node addresses are suggestions, not verified dashboards.</p>'
    out+='</fieldset><fieldset><legend>3. Add-ons <span>optional</span></legend>'
    out+=f'<label><input type="checkbox" name="play"{check("play")}> Install and link the supported Play clients</label>'
    out+='<p>Uses WinGet or Flathub for supported game clients and installs Flashpoint Infinity. Console pairing remains separate.</p>'
    out+=f'<label><input type="checkbox" name="helper"{check("helper")}> Prepare Elysium Helper and open Brave Extensions</label>'
    out+='<p>Recommended for watch history and TV-sized search. The installer verifies the extension, opens Brave Extensions and shows the exact folder. You approve Load unpacked and file access; history is still opt-in.</p>'
    if os.name=="nt":
        out+=f'<label><input type="checkbox" name="wallengine"{check("wallengine")}> Use a still from my active Wallpaper Engine wallpaper</label>'
        out+='<p>Optional: needs Wallpaper Engine already open. No scene, script, or video renderer is started by Elysium.</p>'
    else:
        out+='<p>You can import a local image later in Appearance. Wallpaper Engine’s desktop integration needs Windows.</p>'
    return out+'</fieldset><button type="submit">Finish setup and open Elysium</button></form>'


def seed_profile(root, app, values, found=(), wallpaper=False):
    from urllib.parse import urlsplit,parse_qsl,urlencode,urlunsplit
    from elysium_update import atomic,regular
    one=lambda k:values.get(k,[""])[0]
    theme=one("theme") or "abyss"
    if theme not in WELCOME_THEMES:
        raise ValueError("Select a listed theme.")
    tabs={k:{"id":k,"label":k.title(),"enabled":k!="work" or one("work")=="on","shortcuts":[]}
          for k in ("watch","play","work")}
    for i in range(3):
        name,url,key=one(f"name{i}").strip(),one(f"url{i}").strip(),one(f"tab{i}")
        if not (name or url):
            continue
        if not name or len(name)>60 or not url or len(url)>800 or key not in tabs:
            raise ValueError(f"Shortcut {i+1}: enter a name, address and tab.")
        u=urlsplit(url)
        if u.scheme not in ("http","https") or not u.hostname or u.username or u.password:
            raise ValueError(f"Shortcut {i+1}: use an HTTP(S) address without credentials.")
        q=[(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True)
           if not re.search(r'token|secret|password|api[-_]?key|session|auth|access[-_]?key|^key$|^code$|^sig(nature)?$',k,re.I)]
        safe=urlunsplit((u.scheme,u.netloc,u.path,urlencode(q),""))
        tabs[key]["shortcuts"].append(dict(name=name,url=safe,icon="",kind="node" if key=="work" else "link"))
        tabs[key]["enabled"]=True
    existing={r["url"] for r in tabs["work"]["shortcuts"]}
    for v in values.get("found",[]):
        if not re.fullmatch(r"[0-9]{1,2}",v) or int(v)>=len(found):
            raise ValueError("The discovery results changed. Run Express discovery again.")
        item=found[int(v)]
        if item["url"] not in existing:
            tabs["work"]["shortcuts"].append(dict(name=item["name"],url=item["url"],icon=item["icon"],kind="node"))
            existing.add(item["url"]);tabs["work"]["enabled"]=True
    marker=regular(root/".elysium-welcome.pending")
    path=regular(app/"setup-profile.js")
    # Install-time seed only. Never touch an existing browser profile or reusable backup.
    profile={"format":"elysium.tabs","version":1,"tabs":list(tabs.values()),"settings":{"theme":theme}}
    if wallpaper: profile["settings"]["wallpaperSource"]="engine"
    literal=json.dumps(json.dumps(profile,ensure_ascii=True),ensure_ascii=True)
    atomic(path,f"window.ElysiumSetup = JSON.parse({literal});\n".encode())
    marker.unlink()
    return one("play")=="on",one("helper")=="on"


def open_in_brave(target):
    command=find_brave()
    if not command: raise ValueError("Brave is not installed.")
    flags={"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=="nt" else {"start_new_session":True}
    subprocess.Popen([*command, target],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**flags)

POSTER_NAME="wallpaper-engine-preview37.img"
ENGINE_ID="431960"


def engine_install_roots():
    if os.name!="nt": return []
    import winreg
    found=[]
    for hive,sub in ((winreg.HKEY_CURRENT_USER,r"Software\Valve\Steam"),(winreg.HKEY_LOCAL_MACHINE,r"Software\WOW6432Node\Valve\Steam")):
        try:
            with winreg.OpenKey(hive,sub) as key:
                for prop in ("SteamPath","InstallPath"):
                    try:
                        value=winreg.QueryValueEx(key,prop)[0]
                        if isinstance(value,str): found.append(Path(value))
                    except OSError: pass
        except OSError: pass
    if os.environ.get("ProgramFiles(x86)"): found.append(Path(os.environ["ProgramFiles(x86)"])/"Steam")
    for base in list(found):
        config=base/"steamapps"/"libraryfolders.vdf"
        if config.is_file() and config.stat().st_size<1024*1024:
            try:
                for library in re.findall(r'"path"\s+"([^"\r\n]+)"',config.read_text(encoding="utf-8",errors="replace")):
                    found.append(Path(library.replace("\\\\","\\")))
            except OSError: pass
    return list(dict.fromkeys(x/"steamapps"/"common"/"wallpaper_engine" for x in found if x.is_absolute() and not str(x).startswith("\\\\")))


def _contained(root,relative):
    if not isinstance(relative,str) or not relative or len(relative)>512:
        raise ValueError("Wallpaper Engine did not provide a usable preview file.")
    candidate=(root/relative).resolve()
    if root not in candidate.parents:
        raise ValueError("Wallpaper preview escapes its project folder.")
    return candidate


def engine_poster_file(active):
    from elysium_update import regular
    # Windows paths from Wallpaper Engine only. Its HTML, JS and scenes are
    # never opened or executed. Read at most one JSON and one raster file.
    if not active.is_absolute() or str(active).startswith(("\\\\","//")):
        raise ValueError("Wallpaper Engine did not return a local file.")
    source=regular(active.resolve(strict=True))
    image_types={".png",".jpg",".jpeg",".webp"}
    if source.suffix.lower() in image_types: return source
    project=source if source.name.lower()=="project.json" else source.parent/"project.json"
    if not project.is_file():
        raise ValueError("This wallpaper has no still preview. Choose a local image instead.")
    project=regular(project)
    if project.stat().st_size>128*1024:
        raise ValueError("Wallpaper Engine project metadata is unexpectedly large.")
    payload=json.loads(project.read_text(encoding="utf-8-sig"))
    if not isinstance(payload,dict): raise ValueError("Invalid Wallpaper Engine project metadata.")
    for name in (payload.get("preview"),payload.get("file"),"preview.jpg","preview.png","preview.webp"):
        if isinstance(name,str) and Path(name).suffix.lower() in image_types:
            candidate=_contained(project.parent.resolve(),name)
            if candidate.is_file():
                return regular(candidate)
    raise ValueError("This wallpaper has no still preview. Choose a local image instead.")


def _static_poster(source):
    limit=30*1024*1024
    with source.open("rb") as f: data=f.read(limit+1)
    if len(data)>limit: raise ValueError("The wallpaper preview exceeds 30 MiB.")
    if data.startswith(b"\xff\xd8\xff"): return data
    if data.startswith(b"\x89PNG\r\n\x1a\n") and b"acTL" not in data: return data
    if data.startswith(b"RIFF") and data[8:12]==b"WEBP" and b"ANIM" not in data and b"ANMF" not in data: return data
    raise ValueError("Only non-animated JPG, PNG or WebP previews can be imported.")


def capture_engine_poster(app):
    if os.name!="nt": raise ValueError("Wallpaper Engine’s supported desktop app is Windows-only.")
    from elysium_update import atomic
    tasklist=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"tasklist.exe"
    flags={"creationflags":subprocess.CREATE_NO_WINDOW}
    chosen=None
    for name in ("wallpaper64.exe","wallpaper32.exe"):
        listing=subprocess.run([str(tasklist),"/FI",f"IMAGENAME eq {name}","/FO","CSV","/NH"],capture_output=True,timeout=4,**flags)
        if listing.returncode or name.encode().lower() not in listing.stdout.lower(): continue
        chosen=next((root/name for root in engine_install_roots() if (root/name).is_file() and not (root/name).is_symlink()),None)
        if chosen is not None: break
    if chosen is None:
        raise ValueError("Open Wallpaper Engine from Steam, select a wallpaper, then try again.")
    result=subprocess.run([str(chosen),"-control","getWallpaper"],cwd=chosen.parent,
                          capture_output=True,timeout=8,check=True,**flags)
    lines=result.stdout.decode("utf-8-sig",errors="replace").strip().splitlines()
    if len(lines)!=1 or len(lines[0])>2048: raise ValueError("Wallpaper Engine did not return one wallpaper path.")
    source=engine_poster_file(Path(lines[0].strip().strip('"')))
    dest=app/POSTER_NAME
    if dest.is_symlink() or (dest.exists() and not dest.is_file()):
        raise ValueError("The Elysium wallpaper cache path is not a normal file.")
    atomic(dest,_static_poster(source))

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


def import_franchise_pack(install, filename):
    """Merge data-only wallpaper and palette assets from Downloads. Never run pack scripts."""
    import zipfile
    from urllib.parse import urlsplit
    from elysium_update import atomic, regular, Install
    if install.channel != "private" or not (install.app / "private26.js").is_file():
        raise ValueError("This artwork collection is for an existing personal theme catalog.")
    if not re.fullmatch(r"Elysium-Franchise-10Plus(?: \(\d+\))?\.zip", filename):
        raise ValueError("Choose the downloaded Elysium-Franchise-10Plus.zip filename.")
    pack = regular(Path.home() / "Downloads" / filename)
    if pack.stat().st_size > 240 * 1024 * 1024:
        raise ValueError("Theme archive exceeds the size limit.")
    dest = regular(install.app / "catalog27.js")
    original = dest.read_bytes()
    prefix = "window.ElysiumCatalog27 = "
    c = original.decode("utf-8").strip()
    if not c.startswith(prefix) or not c.endswith(";"):
        raise ValueError("This personal catalog format is not supported.")
    catalog = json.loads(c[len(prefix):-1])
    current = {row["id"]: row for row in catalog["rows"]}
    files, rows, art = {}, [], {}
    def ident(x):
        return isinstance(x,str) and re.fullmatch(r"frx-[a-z0-9-]{1,72}",x)
    def word(x):
        return isinstance(x,str) and 0<len(x)<=160 and not any(ord(ch)<32 for ch in x)
    def url(x):
        return isinstance(x,str) and len(x)<=2048 and urlsplit(x).scheme=="https" and bool(urlsplit(x).hostname)
    def safe_dir(d):
        if d.exists() or d.is_symlink():Install.directory(d)
    with zipfile.ZipFile(pack) as z:
        entries=z.infolist()
        if len(entries)>1500 or sum(i.file_size for i in entries)>240*1024*1024 or len({i.filename for i in entries})!=len(entries):
            raise ValueError("Theme archive is too large or has duplicate entries.")
        member=z.getinfo("pack/themes.json")
        if member.file_size>2*1024*1024:
            raise ValueError("Theme manifest is too large.")
        m=json.loads(z.read(member))
        if not isinstance(m.get("rows"),list) or not isinstance(m.get("art"),dict) or len(m["rows"])>600:
            raise ValueError("Invalid theme manifest.")
        groups, ids=set(),set()
        for r in m["rows"]:
            k=r.get("id",""); g=r.get("group")
            if k in ids or not word(r.get("name")) or not isinstance(r.get("colors"),list) or len(r["colors"])!=5 or not all(isinstance(x,str) and re.fullmatch(r"#[0-9a-fA-F]{6}",x) for x in r["colors"]) or type(r.get("style")) is not int or not 1<=r["style"]<=6:
                raise ValueError("Invalid or duplicate theme row.")
            ids.add(k)
            if g:
                if not ident(k) or not word(g) or r.get("art")!=k or r.get("grade")!=0 or set(r)!={"id","name","group","art","style","grade","colors"}:
                    raise ValueError("Invalid franchise theme.")
                groups.add(k)
            else:
                if g is not None or not k.startswith("pal-") or not ident(k[4:]) or set(r)!={"id","name","group","style","colors"}:
                    raise ValueError("Invalid palette theme.")
            if k in current and current[k]!=r:
                raise ValueError("Existing theme conflicts with the pack; nothing was overwritten.")
            if k not in current:rows.append(r)
        if set(m["art"])!=groups or {x for x in ids if x.startswith("pal-")}!={"pal-"+x for x in groups}:
            raise ValueError("Franchise artwork and palette rows are not paired.")
        for k,a in m["art"].items():
            if set(a)!={"path","compact","preview","source","image","sourceSize","size","presentation"} or not url(a["source"]) or not url(a["image"]) or not word(a["presentation"]) or a["size"]!=[3840,2160] or not isinstance(a["sourceSize"],list) or len(a["sourceSize"])!=2 or not all(type(x) is int and 1<=x<=32000 for x in a["sourceSize"]):
                raise ValueError("Invalid artwork metadata.")
            if k in catalog["art"] and catalog["art"][k]!=a:
                raise ValueError("Existing artwork conflicts with the pack.")
            art[k]=a
            for role,folder in (("path","screen"),("compact","compact"),("preview","previews")):
                rel=f"wallpapers/{folder}Pack/{k}.webp"
                if a[role]!=rel:
                    raise ValueError("Unexpected artwork location.")
                info=z.getinfo("pack/"+rel)
                if not 12<=info.file_size<=8*1024*1024:
                    raise ValueError("Invalid artwork size.")
                with z.open(info) as f:
                    hdr=f.read(12)
                    if not hdr.startswith(b"RIFF") or hdr[8:12]!=b"WEBP":
                        raise ValueError("Artwork must be WebP.")
                target=install.app/rel
                safe_dir(target.parent.parent)
                safe_dir(target.parent)
                if target.exists() or target.is_symlink():
                    if regular(target).read_bytes()!=z.read(info):
                        raise ValueError("An existing artwork has a different image; no overwrite.")
                else:
                    files[target]=info
        # Only now create exact allowlisted artwork files. Catalog remains unchanged until final replace.
        for target,info in files.items():
            target.parent.mkdir(parents=True,exist_ok=True)
            safe_dir(target.parent)
            atomic(target,z.read(info))
    if rows:
        catalog["rows"].extend(rows)
        catalog["art"].update(art)
        with tempfile.NamedTemporaryFile(prefix="catalog27-before-franchise-",suffix=".bak",dir=install.app,delete=False) as f:
            f.write(original)
        atomic(dest,(prefix+json.dumps(catalog,ensure_ascii=False,indent=1)+";\n").encode("utf-8"))
    return f"Imported {len(rows)} themes. Reload your original Elysium tab." if rows else "This collection is already imported. Reload your Elysium tab."
