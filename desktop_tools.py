"""Open Elysium in Brave, and register user-only launcher entry points."""
import argparse
import ast
import html
import hashlib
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
        from play_setup import winget_path
        winget = winget_path(lambda text: print(text,flush=True))
        if not winget:
            raise ValueError("Brave is missing and automatic WinGet setup did not finish. Install App Installer from Microsoft Store or Brave from brave.com/download, then retry.")
        subprocess.run([winget,"install","--id",BRAVE_WINGET,"--exact","--source","winget",
                        "--accept-source-agreements"], timeout=600,check=False)
    elif sys.platform.startswith("linux"):
        from play_setup import flatpak_path
        flatpak = flatpak_path(lambda text: print(text,flush=True))
        if not flatpak:
            raise ValueError("Brave is missing and automatic Flatpak setup did not finish. Install Flatpak with your distro's package manager or native Brave from brave.com/linux, then retry.")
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




def helper_protocol_scheme(channel):
    if channel not in ("public","private"):raise ValueError("Invalid helper edition.")
    return "elysium-helper-"+channel


def helper_protocol_command(root,channel,windows=False):
    from elysium_update import regular
    scheme=helper_protocol_scheme(channel)
    root=root.resolve()
    script=regular(root/"start_launcher.py")
    python=Path(sys.executable).resolve()
    if windows and (python.parent/"pythonw.exe").is_file():python=python.parent/"pythonw.exe"
    # Desktop Exec and registry command strings are literal argv, no shell.
    if any(any(c in str(part) for c in '\n\r"\x00%') for part in (python,script)):
        raise ValueError("Install path cannot be registered as a helper link.")
    if not windows and any(any(c in str(part) for c in '\\$`') for part in (python,script)):
        raise ValueError("Install path cannot be registered as a desktop link.")
    return scheme,f'"{python}" "{script}" --recover-uri '+('"%1"' if windows else '%u')


def register_helper_protocol(root,channel):
    """User-scoped, edition-specific association. Never take another install's link."""
    from elysium_update import atomic,regular,Install
    root=root.resolve()
    scheme,command=helper_protocol_command(root,channel,os.name=="nt")
    marker=str(root)
    if os.name=="nt":
        import winreg
        key=r"Software\Classes"+chr(92)+scheme
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as k:
                try:owner=winreg.QueryValueEx(k,"ElysiumOwner")[0]
                except OSError:owner=None
                if owner!=marker:raise ValueError("Another installation owns the helper recovery link.")
        except FileNotFoundError:pass
        # Avoid overriding a machine-level or foreign handler.
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,scheme) as k:
                try:owner=winreg.QueryValueEx(k,"ElysiumOwner")[0]
                except OSError:owner=None
                if owner!=marker:raise ValueError("Another application owns the helper recovery link.")
        except FileNotFoundError:pass
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key) as k:
            winreg.SetValueEx(k,None,0,winreg.REG_SZ,"URL:Elysium Helper Recovery ("+channel+")")
            winreg.SetValueEx(k,"URL Protocol",0,winreg.REG_SZ,"")
            winreg.SetValueEx(k,"ElysiumOwner",0,winreg.REG_SZ,marker)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key+r"\shell\open\command") as k:
            winreg.SetValueEx(k,None,0,winreg.REG_SZ,command)
        return True
    if not sys.platform.startswith("linux"):return False
    mime=shutil.which("xdg-mime")
    if not mime:return False
    data=Path(os.environ.get("XDG_DATA_HOME",Path.home()/".local/share")).resolve()
    apps=data/"applications";desktop=apps/(scheme+".desktop");kind="x-scheme-handler/"+scheme
    current=subprocess.check_output([mime,"query","default",kind],text=True,timeout=10).strip()
    if current and current!=desktop.name:raise ValueError("Another desktop application owns the helper recovery link.")
    owner="# Elysium helper recovery owner: "+marker
    if desktop.exists() or desktop.is_symlink():
        old=regular(desktop).read_text(encoding="utf-8")
        if owner not in old.splitlines():raise ValueError("Another installation owns the helper recovery entry.")
    apps.mkdir(parents=True,exist_ok=True);Install.directory(apps)
    body=f"[Desktop Entry]\n{owner}\nType=Application\nName=Elysium Helper Recovery ({channel})\nExec={command}\nNoDisplay=true\nTerminal=false\nMimeType={kind};\n"
    if not desktop.is_file() or desktop.read_text(encoding="utf-8")!=body:atomic(desktop,body.encode("utf-8"))
    if current!=desktop.name:subprocess.run([mime,"default",desktop.name,kind],timeout=10,check=True)
    return True


def remove_helper_protocol(root,channel):
    root=root.resolve();scheme=helper_protocol_scheme(channel);owner=str(root)
    if os.name=="nt":
        import winreg
        key=r"Software\Classes"+chr(92)+scheme
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as k:
                if winreg.QueryValueEx(k,"ElysiumOwner")[0]!=owner:return
            for suffix in (r"\shell\open\command",r"\shell\open",r"\shell",""):
                try:winreg.DeleteKey(winreg.HKEY_CURRENT_USER,key+suffix)
                except FileNotFoundError:pass
        except OSError:return
    elif sys.platform.startswith("linux"):
        data=Path(os.environ.get("XDG_DATA_HOME",Path.home()/".local/share")).resolve()
        desktop=data/"applications"/(scheme+".desktop")
        if desktop.is_file() and not desktop.is_symlink() and "# Elysium helper recovery owner: "+owner in desktop.read_text(encoding="utf-8").splitlines():
            desktop.unlink()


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
    values={"helper":["on"],"shortcut":["on"],"calibrate":["on"]} if values is None else values
    one=lambda k:values.get(k,[""])[0]
    choose=lambda current,target: " selected" if current==target else ""
    check=lambda n: " checked" if one(n)=="on" else ""
    out=(f'<form class="welcome" method="post" action="/welcome-save"><input type="hidden" name="token" value="{nonce}">'
         '<input type="hidden" name="theme" value="abyss"><input type="hidden" name="shortcut" value="on">'
         '<h2>Ready to watch or play?</h2><p>Quick start opens Elysium with the default look and creates a launcher. No extra installs or sign-ins. You can customize everything later in Settings.</p>'
         '<button type="submit">Quick start (recommended)</button></form>'
         '<h2>Customize setup (optional)</h2>'
         f'<form class="welcome" method="post" action="/welcome-save"><input type="hidden" name="token" value="{nonce}">'
         '<fieldset><legend>1. Look and layout</legend><label>Default theme <select name="theme">')
    out+="".join(f'<option value="{k}"{choose(one("theme"),k)}>{v}</option>' for k,v in WELCOME_THEMES.items())
    out+=f'</select></label><label><input type="checkbox" name="work"{check("work")}> Enable the optional Work tab</label></fieldset>'
    out+=f'<fieldset><legend>TV setup</legend><label><input type="checkbox" name="calibrate"{check("calibrate")}> Calibrate TV safe area, interface scale and controller on first launch</label></fieldset>'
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
    out+=f'<label><input type="checkbox" name="helper"{check("helper")}> Prepare Elysium Helper and open setup instructions</label>'
    out+='<p>Recommended for watch history and TV-sized search. The installer verifies the extension and shows the exact browser address and folder. You approve Load unpacked and file access; history is still opt-in.</p>'
    shortcut_caption="Create an Elysium desktop shortcut" if os.name=="nt" else "Create the elysium terminal command"
    out+=f'<label><input type="checkbox" name="shortcut"{check("shortcut")}> {shortcut_caption}</label>'
    out+='<p>Opens Brave and starts the local helper automatically. Existing unrelated launchers are not overwritten.</p>'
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
    atomic(path,(f"window.ElysiumSetup = JSON.parse({literal});\n"+("window.ElysiumFirstRunCalibration = true;\n" if one("calibrate")=="on" else "")).encode())
    marker.unlink()
    return one("play")=="on",one("helper")=="on"


def open_in_brave(target):
    if target.startswith(("brave://","chrome://")):
        raise ValueError("Brave blocks external opening of protected browser pages. Enter the address in Brave.")
    command=find_brave()
    if not command: raise ValueError("Brave is not installed.")
    flags={"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=="nt" else {"start_new_session":True}
    subprocess.Popen([*command, target],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**flags)

POSTER_NAME="wallpaper-engine-preview37.img"
ENGINE_ID="431960"


def extend_home_overlay_manifest(app):
    """Upgrade only the known optional permissions in an existing Helper.
    Private manifests have YouTube TV rules and assets absent from the public
    edition. Never replace those. No permissions are granted by this change."""
    from elysium_update import regular,atomic
    results=app/"Results"
    helper=results/"helper.js"
    if not helper.is_file() or helper.is_symlink() or helper.stat().st_size>512*1024:return False
    if b"ElysiumHomeOverlayV1" not in helper.read_bytes():return False
    path=regular(results/"manifest.json")
    if path.stat().st_size>128*1024:raise ValueError("Helper manifest is too large.")
    data=json.loads(path.read_text(encoding="utf-8"))
    if data.get("manifest_version")!=3 or data.get("name")!="Elysium Helper":raise ValueError("Unrecognized Helper manifest.")
    current=data.get("optional_host_permissions",[])
    if not isinstance(current,list) or not all(isinstance(v,str) for v in current):raise ValueError("Invalid optional permissions.")
    hosts=("www.netflix.com","www.hulu.com","www.amazon.com","www.primevideo.com","www.disneyplus.com","www.hbomax.com","play.hbomax.com","www.max.com","play.max.com","tv.apple.com","music.apple.com","www.pandora.com","channelsurfer.tv","www.channelsurfer.tv","www.peacocktv.com","www.paramountplus.com","tubitv.com","www.tubitv.com","pluto.tv","www.pluto.tv","www.crunchyroll.com","watch.plex.tv","app.plex.tv","therokuchannel.roku.com","www.pbs.org","www.kanopy.com","www.britbox.com","www.shudder.com","www.amcplus.com","www.starz.com","mubi.com","www.viki.com","www.discoveryplus.com","athome.fandango.com","www.vudu.com")
    wanted=list(dict.fromkeys(current+["https://"+host+"/*" for host in hosts]))
    if wanted==current:return False
    data["optional_host_permissions"]=wanted
    if data.get("version")=="4.4":data["version"]="4.5"
    atomic(path,(json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode("utf-8"))
    return True


def extend_private_watch_results(app):
    from elysium_update import regular,atomic
    marker=app/"Results"/"rom-search.js"
    if not marker.is_file() or marker.stat().st_size>128*1024 or b"ElysiumSearchCatalogV1" not in marker.read_bytes():return False
    target=regular(app/"Results"/"results.js")
    if target.stat().st_size>512*1024:raise ValueError("Search script is too large.")
    code=target.read_text(encoding="utf-8")
    if "ElysiumSearchCatalogV1 private bridge" in code:return False
    replacements=[
        ("const providers=['netflix.com'", "/* ElysiumSearchCatalogV1 private bridge */ const providers=window.ElysiumWatchSearch?.domains||['netflix.com'"),
        ("if(household&&!providers.some(d=>host===d||host.endsWith('.'+d)))return null;", "if(household&&!(window.ElysiumWatchSearch?window.ElysiumWatchSearch.allows(url,params.get('providers')):providers.some(d=>host===d||host.endsWith('.'+d))))return null;"),
        ("[...providers,'paramountplus.com'","[...(window.ElysiumWatchSearch?.openExcluded||providers),'paramountplus.com'"),
        ("const names=['Netflix'", "const names=window.ElysiumWatchSearch?.names||['Netflix'"),
        ("if(branded)urls.unshift(chrome.runtime.getURL('logos/'+logos[idx]+'.png'));", "if(branded&&logos[idx])urls.unshift(chrome.runtime.getURL('logos/'+logos[idx]+'.png'));"),
    ]
    if any(code.count(old)!=1 for old,new in replacements):raise ValueError("Private search script differs from the supported version; no file changed.")
    for old,new in replacements:code=code.replace(old,new,1)
    atomic(target,code.encode("utf-8"));return True


def extend_private_rom_search(app):
    """Upgrade the known private search scripts without replacing private styling."""
    from elysium_update import regular,atomic
    marker=app/"Results"/"rom-search.js"
    if not marker.is_file() or marker.stat().st_size>128*1024 or b"ElysiumRomSearchV2" not in marker.read_bytes():return False
    changes=[]
    for path,replacements in (
        (app/"Results"/"results.js", [
            ("]:modes.hacks)","]:modes.all)"),
            ("if(!playMode||!playMode.sites.some(d=>host===d||host.endsWith('.'+d)))return null;",
             "if(!playMode||!window.ElysiumRomSearch.allows(url,playMode))return null;"),
        ]),
        (app/"play27.js", [("||'hacks'","||'all'"),("scope.value='hacks'","scope.value='all'")]),
    ):
        if not path.is_file():continue
        target=regular(path)
        if target.stat().st_size>512*1024:raise ValueError("Private ROM search script is too large.")
        code=target.read_text(encoding="utf-8")
        updated=code
        for old,new in replacements:
            if updated.count(new)==1:continue
            if updated.count(old)!=1:raise ValueError("Private ROM search script differs from supported version; no file changed.")
            updated=updated.replace(old,new,1)
        if updated!=code:changes.append((target,updated))
    for target,code in changes:atomic(target,code.encode("utf-8"))
    return bool(changes)


def engine_install_roots():
    if os.name!="nt": return []
    import winreg
    found=[]
    for hive,sub in ((winreg.HKEY_CURRENT_USER,r"Software\Valve\Steam"),(winreg.HKEY_LOCAL_MACHINE,r"Software\WOW6432Node\Valve\Steam"),(winreg.HKEY_LOCAL_MACHINE,r"Software\Valve\Steam")):
        try:
            with winreg.OpenKey(hive,sub) as key:
                for prop in ("SteamPath","InstallPath"):
                    try:
                        value=winreg.QueryValueEx(key,prop)[0]
                        if isinstance(value,str): found.append(Path(value))
                    except OSError: pass
        except OSError: pass
    for env in ("ProgramFiles(x86)","ProgramFiles"):
        if os.environ.get(env): found.append(Path(os.environ[env])/"Steam")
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
    from elysium_update import regular,library_local
    # Windows paths from Wallpaper Engine only. Its HTML, JS and scenes are
    # never opened or executed. Read at most one JSON and one raster file.
    if not active.is_absolute() or str(active).startswith(("\\\\","//")) or (os.name=="nt" and not library_local(active)):
        raise ValueError("Wallpaper Engine did not return a local file.")
    source=active.resolve(strict=True)
    if str(source).startswith(("\\\\","//")):raise ValueError("Wallpaper preview must be local.")
    image_types={".png",".jpg",".jpeg",".webp",".gif"}
    if source.is_dir(): source=source/"project.json"
    source=regular(source)
    if source.suffix.lower() in image_types: return source
    project=source if source.name.lower()=="project.json" else source.parent/"project.json"
    if not project.is_file():
        raise ValueError("This wallpaper has no still preview. Choose a local image instead.")
    project=regular(project)
    if project.stat().st_size>128*1024:
        raise ValueError("Wallpaper Engine project metadata is unexpectedly large.")
    payload=json.loads(project.read_text(encoding="utf-8-sig"))
    if not isinstance(payload,dict): raise ValueError("Invalid Wallpaper Engine project metadata.")
    for name in (payload.get("preview"),payload.get("file"),"preview.jpg","preview.png","preview.webp","preview.gif"):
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


def _engine_output(data):
    # Some builds emit UTF-16 or the current Windows code page. Do not
    # interpret logging, commands, or multiple paths as a wallpaper.
    if not data or len(data)>8192: raise ValueError("Wallpaper Engine returned no usable path.")
    encodings=("utf-16","utf-8-sig") if data.startswith((b"\xff\xfe",b"\xfe\xff")) else ("utf-16-le","utf-8-sig") if b"\x00" in data else ("utf-8-sig","mbcs")
    for encoding in encodings:
        try:
            lines=data.decode(encoding).strip().splitlines()
        except (UnicodeError,LookupError): continue
        if len(lines)==1 and 0<len(lines[0])<=2048 and "\x00" not in lines[0]:
            return Path(lines[0].strip().strip('"'))
    raise ValueError("Wallpaper Engine returned no usable path.")


def engine_saved_choices(roots=None, username=None):
    """Read only the current user's saved selections, not a disk-wide search.
    Saved values can lag behind playlists, so never silently call them live."""
    if roots is None:
        if os.name!="nt":return []
        roots=engine_install_roots()
    username=(username if username is not None else os.environ.get("USERNAME","")).casefold()
    out=[]
    for root in roots:
        config=root/"config.json"
        try:
            if config.is_symlink() or not config.is_file() or config.stat().st_size>8*1024*1024:continue
            cfg=json.loads(config.read_text(encoding="utf-8-sig"))
            if not isinstance(cfg,dict):continue
            profiles=[cfg]+[v for k,v in cfg.items() if username and k.casefold()==username and isinstance(v,dict)]
            for profile in profiles:
                general=profile.get("general",profile)
                if not isinstance(general,dict):continue
                wall=general.get("wallpaperconfig",{})
                entries=wall.get("selectedwallpapers",{}) if isinstance(wall,dict) else {}
                if not isinstance(entries,dict):continue
                for i,(monitor,entry) in enumerate(entries.items()):
                    if i>=32:break
                    raw=entry.get("file") if isinstance(entry,dict) else None
                    if not isinstance(raw,str) or not raw or len(raw)>2048:continue
                    candidate=Path(raw)
                    if not candidate.is_absolute():
                        try:candidate=_contained(root.resolve(),raw)
                        except (OSError,ValueError):continue
                    try:poster=engine_poster_file(candidate)
                    except (OSError,ValueError,TypeError):continue
                    if poster not in out:out.append(poster)
                    if len(out)>=16:return out
        except (OSError,ValueError,TypeError):continue
    return out


def _engine_poster_bytes(source):
    if source.suffix.lower()!=".gif":return _static_poster(source)
    if os.name!="nt":raise ValueError("GIF preview conversion is available on Windows.")
    # A native first-frame JPEG: no third-party developer code is opened.
    if source.stat().st_size>30*1024*1024:raise ValueError("GIF preview exceeds 30 MiB.")
    with source.open("rb") as f:
        if f.read(6) not in (b"GIF87a",b"GIF89a"):raise ValueError("Invalid GIF preview.")
    with tempfile.TemporaryDirectory() as td:
        target=Path(td)/"still.jpg"
        script="""Add-Type -AssemblyName System.Drawing
$im=[System.Drawing.Image]::FromFile($env:ELYSIUM_GIF_SOURCE)
try {
 if($im.Width -gt 8192 -or $im.Height -gt 8192){throw 'GIF dimensions exceed limit'}
 $factor=[Math]::Min(1.0,[Math]::Min(3840.0/$im.Width,2160.0/$im.Height))
 $bmp=[System.Drawing.Bitmap]::new([int][Math]::Max(1,[int]($im.Width*$factor)),[int][Math]::Max(1,[int]($im.Height*$factor)))
 try {
  $g=[System.Drawing.Graphics]::FromImage($bmp)
  try {$g.Clear([System.Drawing.Color]::Black);$g.DrawImage($im,0,0,$bmp.Width,$bmp.Height)} finally {$g.Dispose()}
  $bmp.Save($env:ELYSIUM_GIF_TARGET,[System.Drawing.Imaging.ImageFormat]::Jpeg)
 } finally {$bmp.Dispose()}
} finally {$im.Dispose()}
"""
        ps=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
        env=dict(os.environ,ELYSIUM_GIF_SOURCE=str(source),ELYSIUM_GIF_TARGET=str(target))
        subprocess.run([str(ps),"-NoProfile","-NonInteractive","-Command",script],env=env,capture_output=True,timeout=12,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        return _static_poster(target)


def save_engine_poster(app,source):
    from elysium_update import atomic
    poster=engine_poster_file(source)
    dest=app/POSTER_NAME
    if dest.is_symlink() or (dest.exists() and not dest.is_file()):
        raise ValueError("The Elysium wallpaper cache path is not a normal file.")
    atomic(dest,_engine_poster_bytes(poster))


def capture_engine_poster(app):
    if os.name!="nt": raise ValueError("Wallpaper Engine’s supported desktop app is Windows-only.")
    tasklist=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"tasklist.exe"
    flags={"creationflags":subprocess.CREATE_NO_WINDOW}
    roots=engine_install_roots()
    chosen=None
    for name in ("wallpaper64.exe","wallpaper32.exe"):
        listing=subprocess.run([str(tasklist),"/FI",f"IMAGENAME eq {name}","/FO","CSV","/NH"],capture_output=True,timeout=4,**flags)
        if listing.returncode or name.encode().lower() not in listing.stdout.lower(): continue
        chosen=next((root/name for root in roots if (root/name).is_file() and not (root/name).is_symlink()),None)
        if chosen is not None: break
    if chosen is None:
        raise ValueError("Open Wallpaper Engine from Steam and select a wallpaper, or use a saved selection below.")
    try:
        result=subprocess.run([str(chosen),"-control","getWallpaper"],cwd=chosen.parent,
                              capture_output=True,timeout=8,check=True,**flags)
        source=_engine_output(result.stdout)
        save_engine_poster(app,source)
    except (OSError,ValueError,subprocess.SubprocessError) as err:
        raise ValueError("Live wallpaper unavailable. Choose a saved wallpaper below or paste its local project/preview path.") from err

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--ensure",action="store_true")
    modes.add_argument("--appliance",action="store_true")
    modes.add_argument("--appliance-return",action="store_true")
    args=parser.parse_args()
    try:
        if args.appliance or args.appliance_return:
            appliance_launch(Path(__file__).resolve().parent,args.appliance_return);return
        ensure_brave()
    except (OSError,ValueError,subprocess.SubprocessError) as err:
        sys.exit("Brave setup stopped: "+str(err))
    print("Brave is available.")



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

# Local, edition-scoped personalization backup. This does not read browser
# cookies, passwords, extension storage, emulator files, or the rest of HOME.
PERSONALIZATION_KEYS=frozenset(("hauntTV","elysiumThemeUsage21","elysium.public.profile.v1",
    "elysium.public.usage.v1","elysium.texture.v1","elysium.surface.v1","elysium.wallpaper.source.v1",
    "elysium.wallpaper.image.v1","elysium.wallpaper.adaptive.v1","elysium.controller.mapping.v1","elysiumPlayScope27","elysium.underworld.activity.v1","elysium.idle.studio.v1","elysium.idle.image.v1","elysium.watch.search.providers.v1","elysium.watch.optional.apps.v1","elysium.layout.v1","elysium.couch.calibration.v1","elysium.workshop.palette.v1","elysium.activity.scenes.v1"))
PERSONALIZATION_LIMIT=12*1024*1024
BACKUP_MEDIA={".png",".jpg",".jpeg",".webp",".gif",".ico",".avif",".svg"}

def personalization(data,channel):
    if len(data)>PERSONALIZATION_LIMIT:raise ValueError("Personalization export is too large.")
    record=json.loads(data)
    if record.get("format")!="elysium.personalization.v1" or record.get("edition")!=channel:
        raise ValueError("This backup belongs to a different Elysium edition.")
    keys=record.get("keys")
    if not isinstance(keys,dict) or set(keys)-PERSONALIZATION_KEYS or not all(isinstance(v,str) for v in keys.values()):
        raise ValueError("Invalid personalization settings.")
    if "hauntTV" in keys and channel!="private" or "elysium.public.profile.v1" in keys and channel!="public":
        raise ValueError("This backup mixes public and personal settings.")
    return record

def managed_install(install):
    from elysium_update import Install,regular
    root=Install.directory(install.root)
    if root.parent!=Path.home().resolve() or root.name not in ("Elysium-TV","Elysium-TV-Private"):
        raise ValueError("Automatic removal supports the standard Elysium folders in your home directory only.")
    regular(root/"elysium_update.py");regular(install.app/"Elysium.html")
    return root

def backup_location(install,create=True):
    from elysium_update import Install
    home=Path.home()/".elysium-backups"
    if create:home.mkdir(mode=0o700,exist_ok=True)
    if home.exists() or home.is_symlink():Install.directory(home)
    return home/(install.channel+"-"+install.root.name)

def _media_files(folder):
    from elysium_update import Install,regular
    if not folder.exists():return
    Install.directory(folder)
    for parent,dirs,files in os.walk(folder,followlinks=False):
        for d in dirs:Install.directory(Path(parent)/d)
        for name in files:
            path=Path(parent)/name
            if path.suffix.lower() in BACKUP_MEDIA:
                yield regular(path)

def _digest_file(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def backup_personalization(install,filename):
    from elysium_update import Install,regular,atomic
    root=managed_install(install)
    if not re.fullmatch(r"Elysium-Personalization(?: \(\d+\))?\.json",filename):
        raise ValueError("Choose the exported Elysium-Personalization.json file.")
    source=regular(Path.home()/"Downloads"/filename)
    if source.stat().st_size>PERSONALIZATION_LIMIT:raise ValueError("Export exceeds the size limit.")
    data=source.read_bytes();record=personalization(data,install.channel)
    from urllib.parse import urlsplit
    from urllib.request import url2pathname
    uri=urlsplit(record.get("source",""))
    if uri.scheme!="file" or uri.netloc not in ("","localhost") or Path(url2pathname(uri.path)).resolve()!= (install.app/"Elysium.html").resolve():
        raise ValueError("That export came from a different Elysium folder. Export from this copy again.")
    destination=backup_location(install)
    stamp=__import__("uuid").uuid4().hex
    with tempfile.TemporaryDirectory(prefix=".stage-",dir=destination.parent) as tmp:
        stage=Path(tmp)/"backup";stage.mkdir(mode=0o700)
        atomic(stage/"personalization.json",data)
        count=0;size=0;digests={}
        # Artwork is local, never uploaded. Personal catalog is data only,
        # and includes wallpaper/preview locations for imported theme packs.
        for sub in ("wallpapers","icons"):
            folder=install.app/sub
            for f in _media_files(folder):
                size+=f.stat().st_size;count+=1
                if size>2*1024**3 or count>12000:raise ValueError("The media backup is too large.")
                target=stage/"media"/f.relative_to(install.app)
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(f,target)
                digest=_digest_file(target)
                if target.stat().st_size!=f.stat().st_size or digest!=_digest_file(f):raise OSError("An artwork copy was incomplete.")
                digests[f.relative_to(install.app).as_posix()]=digest
        atomic(stage/"media-digests.json",json.dumps(digests,sort_keys=True).encode())
        if install.channel=="private":
            cat=regular(install.app/"catalog27.js").read_text(encoding="utf-8").strip()
            prefix="window.ElysiumCatalog27 = "
            if not cat.startswith(prefix) or not cat.endswith(";"):raise ValueError("Unsupported personal theme catalog.")
            catalog=json.loads(cat[len(prefix):-1])
            if not isinstance(catalog.get("rows"),list) or not isinstance(catalog.get("art"),dict):raise ValueError("Invalid theme catalog.")
            atomic(stage/"catalog.json",json.dumps(catalog,ensure_ascii=False).encode())
        metadata={"id":stamp,"edition":install.channel,"root":str(root)}
        if install.channel=="private":
            download=Path.home()/"Downloads"
            archives=[p for p in download.iterdir() if re.fullmatch(r"Elysium-Private-TV(?: \(\d+\))?\.zip",p.name) and p.is_file() and not p.is_symlink()]
            if len(archives)==1 and archives[0].stat().st_size<=2*1024**3:
                metadata["privateBaseSHA256"]=_digest_file(archives[0])
        atomic(stage/"restore-ready.json",json.dumps(metadata).encode())
        if destination.exists() or destination.is_symlink():
            Install.directory(destination)
            destination.rename(destination.with_name(destination.name+"-previous-"+stamp))
        stage.rename(destination)
    return destination

def _safe_backup_svg(path):
    # Restore only passive vector art. The original is retained in the local
    # backup even if it contains unsupported or executable elements.
    from xml.etree import ElementTree as ET
    if path.stat().st_size>2*1024*1024:return False
    data=path.read_bytes()
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():return False
    try:tree=ET.fromstring(data)
    except ET.ParseError:return False
    allowed={"svg","g","path","rect","circle","ellipse","line","polyline","polygon","defs","linearGradient","radialGradient","stop","clipPath","mask","title","desc","use","symbol","text","tspan"}
    for el in tree.iter():
        if el.tag.rsplit("}",1)[-1] not in allowed:return False
        for attr,val in el.attrib.items():
            name=attr.rsplit("}",1)[-1].lower()
            if name.startswith("on") or name=="href" and not val.startswith("#"):return False
            if re.search(r"javascript:|data:|https?:|file:|@import",val,re.I):return False
            if re.search(r"url\(\s*(?!#)",val,re.I):return False
    return True

def prepare_personalization_restore(install):
    from elysium_update import Install,regular,atomic
    # Only the same local edition and standard path may auto-restore. Never
    # copy private data into a new public installation.
    if install.root.parent!=Path.home().resolve() or install.root.name not in ("Elysium-TV","Elysium-TV-Private"):return None
    folder=backup_location(install,create=False);marker=folder/"restore-pending.json"
    if not marker.is_file():return None
    Install.directory(folder)
    metadata=json.loads(regular(marker).read_text())
    if metadata.get("edition")!=install.channel or metadata.get("root")!=str(install.root) or not re.fullmatch(r"[0-9a-f]{32}",str(metadata.get("id",""))):raise ValueError("Backup does not match this installation.")
    # Work only with allowlisted raster/art files under the app. Existing files
    # are retained so that new official artwork and icons are not downgraded.
    count=0;size=0;media=[]
    digest_file=regular(folder/"media-digests.json")
    if digest_file.stat().st_size>4*1024*1024:raise ValueError("Backup digest list is too large.")
    digests=json.loads(digest_file.read_text())
    for sub in ("wallpapers","icons"):
        for f in _media_files(folder/"media"/sub):
            size+=f.stat().st_size;count+=1
            if count>12000 or size>2*1024**3:raise ValueError("Backup media exceeds its size limit.")
            rel=f.relative_to(folder/"media")
            if digests.get(rel.as_posix())!=_digest_file(f):raise ValueError("Artwork backup checksum mismatch: "+rel.name)
            media.append((f,rel))
    if set(digests)!={rel.as_posix() for _,rel in media}:raise ValueError("Backup artwork is missing.")
    for f,rel in media:
        if f.suffix.lower()==".svg" and not _safe_backup_svg(f):continue
        target=install.app/rel
        parent=install.app
        for part in rel.parts[:-1]:
            parent=parent/part
            if parent.exists() or parent.is_symlink():Install.directory(parent)
            else:parent.mkdir()
        if target.exists() or target.is_symlink():regular(target)
        else:shutil.copyfile(f,target)
    if install.channel=="private" and (folder/"catalog.json").is_file():
        old=json.loads(regular(folder/"catalog.json").read_text(encoding="utf-8"))
        target=regular(install.app/"catalog27.js")
        prefix="window.ElysiumCatalog27 = ";current_text=target.read_text(encoding="utf-8").strip()
        if not current_text.startswith(prefix) or not current_text.endswith(";"):raise ValueError("Unsupported personal catalog.")
        current=json.loads(current_text[len(prefix):-1])
        existing={r["id"] for r in current["rows"]}
        current["rows"].extend(r for r in old["rows"] if r["id"] not in existing)
        for k,v in old["art"].items():current["art"].setdefault(k,v)
        atomic(target,(prefix+json.dumps(current,ensure_ascii=True)+";\n").encode())
    data=regular(folder/"personalization.json")
    if data.stat().st_size>PERSONALIZATION_LIMIT:raise ValueError("Personalization export is too large.")
    record=personalization(data.read_bytes(),install.channel);record["restoreId"]=metadata["id"]
    # The only script is generated by this installer, never copied from the
    # backup. JSON string encoding prevents executable backup content.
    literal=json.dumps(json.dumps(record,ensure_ascii=True),ensure_ascii=True)
    atomic(install.app/"personalization-restore.js",f"window.ElysiumPersonalizationRestore = JSON.parse({literal});\n".encode())
    marker.rename(folder/"restore-prepared.json")
    return folder

def schedule_uninstall(install,backup):
    from elysium_update import atomic,regular
    root=managed_install(install)
    try:remove_helper_protocol(root,install.channel)
    except (OSError,ValueError):pass
    # A separate process starts outside the installation and waits for the
    # helper to exit. Rename first, then delete the uniquely owned directory.
    token=__import__("uuid").uuid4().hex
    marker=root/".elysium-uninstall.pending"
    if marker.exists() or marker.is_symlink():raise ValueError("Uninstall is already pending.")
    atomic(marker,token.encode())
    log=backup/"uninstall-status.txt";quarantine=root.with_name("."+root.name+"-removing-"+token)
    code=r"""
import os,sys,time,shutil,stat
from pathlib import Path
root,trash,log=map(Path,sys.argv[1:4]); token=sys.argv[4]
def msg(text):log.write_text(text,encoding='utf-8')
time.sleep(2)
try:
    marker=root/'.elysium-uninstall.pending'
    s=root.lstat()
    if not stat.S_ISDIR(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400 or marker.is_symlink() or marker.read_text()!=token or trash.exists():
        raise ValueError('Removal target changed.')
    for n in range(15):
        try:root.rename(trash);break
        except PermissionError:time.sleep(1)
    else:raise PermissionError('Close Elysium and any terminal using its folder before retrying.')
    # The original install path is gone. Make the verified backup restorable
    # even if deleting a renamed, locked Windows file later fails.
    (log.parent/'restore-ready.json').rename(log.parent/'restore-pending.json')
    # Remove Linux command only if it belongs to this exact installation.
    if os.name!='nt':
        cmd=Path.home()/'.local/bin/elysium'
        if cmd.is_file() and not cmd.is_symlink():
            text=cmd.read_text(encoding='utf-8')
            if '# Elysium user launcher\n' in text and str(root/'start_launcher.py') in text:cmd.unlink()
    if os.name=='nt':
        import subprocess
        ps=shutil.which('powershell.exe')
        if ps:
            env=dict(os.environ,ELYSIUM_REMOVE_ROOT=str(root))
            script='''$p=Join-Path ([Environment]::GetFolderPath("DesktopDirectory")) "Elysium.lnk"; if(Test-Path -LiteralPath $p -PathType Leaf){$s=(New-Object -ComObject WScript.Shell).CreateShortcut($p); if($s.Arguments -eq ('"'+(Join-Path $env:ELYSIUM_REMOVE_ROOT "start_launcher.py")+'"') -and [IO.Path]::GetFileName($s.TargetPath) -match '^python(w)?\.exe$'){Remove-Item -LiteralPath $p}}'''
            subprocess.run([ps,'-NoProfile','-NonInteractive','-Command',script],env=env,timeout=20,check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    shutil.rmtree(trash)
    msg('Removed Elysium launcher files. Backup retained. Installed browsers, game clients and saves were not changed.')
except Exception as err:
    try:
        if root.is_dir() and not marker.is_symlink() and marker.read_text()==token:marker.unlink()
    except OSError:pass
    msg('Removal stopped: '+str(err)+'. Backup retained at '+str(log.parent))
"""
    flags={"creationflags":subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=="nt" else {"start_new_session":True}
    try:
        subprocess.Popen([sys.executable,"-c",code,str(root),str(quarantine),str(log),token],cwd=root.parent,
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**flags)
    except OSError:
        marker.unlink(missing_ok=True);raise
    return log

# A fixed QR version is sufficient for a private-LAN pairing URL. The encoder
# is self-contained (byte mode, version 4-L, one Reed-Solomon block, mask 0).
# No external QR service sees the local network address or pairing token.
def pairing_qr_matrix(text):
    raw=text.encode("ascii")
    if len(raw)>78:raise ValueError("The pairing address is too long for this QR code.")
    bits=[0,1,0,0]
    def append(value,width):bits.extend((value>>i)&1 for i in range(width-1,-1,-1))
    append(len(raw),8)
    for byte in raw:append(byte,8)
    bits.extend([0]*min(4,640-len(bits)))
    bits.extend([0]*((-len(bits))%8))
    words=[sum(bits[i+j]<<(7-j) for j in range(8)) for i in range(0,len(bits),8)]
    while len(words)<80:words.append(0xec if (len(words)-(len(bits)//8))%2==0 else 0x11)
    def mul(a,b):
        result=0
        while b:
            if b&1:result^=a
            a=(a<<1)^((a>>7)*0x11d);b>>=1
        return result
    generator=[1];root=1
    for _ in range(20):
        nxt=[0]*(len(generator)+1)
        for i,v in enumerate(generator):nxt[i]^=v;nxt[i+1]^=mul(v,root)
        generator=nxt;root=mul(root,2)
    rem=words+[0]*20
    for i in range(80):
        factor=rem[i]
        if factor:
            for j,v in enumerate(generator):rem[i+j]^=mul(v,factor)
    code=words+rem[-20:];stream=[(v>>i)&1 for v in code for i in range(7,-1,-1)]
    n=33;grid=[[None]*n for _ in range(n)]
    def setmod(x,y,value):
        if 0<=x<n and 0<=y<n:grid[y][x]=bool(value)
    for cx,cy in ((3,3),(n-4,3),(3,n-4)):
        for dy in range(-4,5):
            for dx in range(-4,5):
                d=max(abs(dx),abs(dy));setmod(cx+dx,cy+dy,d not in (2,4))
    for i in range(8,n-8):setmod(6,i,i%2==0);setmod(i,6,i%2==0)
    for dy in range(-2,3):
        for dx in range(-2,3):setmod(26+dx,26+dy,max(abs(dx),abs(dy))!=1)
    fmt=0x77c4
    for i in range(0,6):setmod(8,i,(fmt>>i)&1)
    setmod(8,7,(fmt>>6)&1);setmod(8,8,(fmt>>7)&1);setmod(7,8,(fmt>>8)&1)
    for i in range(9,15):setmod(14-i,8,(fmt>>i)&1)
    for i in range(8):setmod(n-1-i,8,(fmt>>i)&1)
    for i in range(8,15):setmod(8,n-15+i,(fmt>>i)&1)
    setmod(8,n-8,True)
    pos=0;right=n-1;up=True
    while right>=1:
        if right==6:right=5
        for y in (range(n-1,-1,-1) if up else range(n)):
            for x in (right,right-1):
                if grid[y][x] is None:
                    bit=stream[pos] if pos<len(stream) else 0;pos+=1
                    grid[y][x]=bool(bit^((x+y)%2==0))
        right-=2;up=not up
    if pos!=807:raise RuntimeError("Unexpected QR matrix size.")
    return grid

def pairing_qr_svg(url):
    grid=pairing_qr_matrix(url);d="".join(f"M{x+4} {y+4}h1v1h-1z" for y,row in enumerate(grid) for x,on in enumerate(row) if on)
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 41 41" width="246" height="246" role="img" aria-label="Phone remote pairing QR code" shape-rendering="crispEdges"><rect width="41" height="41" fill="white"/><path fill="black" d="'+d+'"/></svg>'

def remote_lan_address(raw=""):
    import ipaddress,socket
    if not raw:
        # UDP connect chooses the existing route; no datagram is sent.
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1",9));raw=sock.getsockname()[0]
    address=ipaddress.IPv4Address(raw)
    if not any(address in ipaddress.IPv4Network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):
        raise ValueError("Choose an IPv4 address on your trusted home LAN (not a public, VPN or loopback address).")
    return str(address)

def companion_item(title,url=""):
    """Only display titles or explicit HTTP(S) links; never execute phone input."""
    from urllib.parse import urlsplit,parse_qsl
    title=title.strip();url=url.strip()
    if not title or len(title)>100 or any(ord(c)<32 for c in title):
        raise ValueError("Enter a title of up to 100 characters.")
    if url:
        if len(url)>600 or any(ord(c)<32 or c=="\\" for c in url):
            raise ValueError("Invalid media link.")
        p=urlsplit(url)
        if p.scheme not in ("https","http") or not p.hostname or p.username or p.password:
            raise ValueError("Use a normal HTTP(S) media link without credentials.")
        try:p.port
        except ValueError:raise ValueError("Invalid link port.")
        if any(re.search(r"token|secret|password|api[-_]?key|session|auth|access[-_]?key|^key$|^sig(nature)?$",k,re.I) for k,_ in parse_qsl(p.query,max_num_fields=64)):
            raise ValueError("Use a share link without authentication tokens.")
    return title,url


def companion_saved_queue(app):
    target=app/"phone-remote-state.js"
    if target.is_symlink() or not target.is_file() or target.stat().st_size>65536:return []
    try:
        text=target.read_text(encoding="utf-8")
        prefix="window.ElysiumRemoteState = "
        if not text.startswith(prefix):return []
        old=json.loads(text[len(prefix):].rstrip(";\n"))
        queue=[]
        for item in old.get("queue",[])[:20]:
            if not isinstance(item,dict) or not re.fullmatch(r"[A-Za-z0-9_-]{8,32}",str(item.get("id",""))):continue
            title,url=companion_item(item.get("title",""),item.get("url",""))
            queue.append(dict(id=item["id"],title=title,url=url))
        return queue
    except (OSError,ValueError,TypeError,AttributeError):return []


def companion_phone_page(path,queue,nonce,audio_html=""):
    esc=html.escape
    controls=''.join(f'<button name="action" value="{a}" class="{a}">{label}</button>' for a,label in (("up","↑"),("left","←"),("select","Select"),("right","→"),("down","↓"),("back","Back"),("home","Watch"),("keyboard","Keyboard")))
    action=esc(path+"/command",quote=True)
    rows=""
    for item in queue:
        rows+=(f'<li><span>{esc(item["title"])}</span><form action="{action}" method="post"><input type="hidden" name="action" value="queue-remove">'
               f'<input type="hidden" name="item" value="{esc(item["id"],quote=True)}"><button aria-label="Remove {esc(item["title"],quote=True)}">Remove</button></form></li>')
    queue_content=("<ul>"+rows+"</ul>"+f'<form action="{action}" method="post"><input type="hidden" name="action" value="queue-clear"><button>Clear queue</button></form>') if rows else '<p>No queued titles yet.</p>'
    return '''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Elysium remote · Companion</title>
<style>:root{color-scheme:dark}body{background:radial-gradient(ellipse at 50% 0%,#294359,#070c15 65%);color:#edf8ff;font:16px system-ui;margin:0;min-height:100dvh}main{width:min(92vw,480px);padding:16px 0 30px;margin:auto}h1{letter-spacing:.14em;margin:8px 0 0}h2{font-size:1.15rem;margin:.3rem 0 .8rem}p{color:#bbd2e6;font-size:.86rem;line-height:1.4}section{border:1px solid #92c8e755;border-radius:18px;background:linear-gradient(150deg,#ffffff12,transparent);padding:14px;margin:12px 0;box-shadow:inset 0 1px #ffffff25}button,input{font:inherit;color:inherit;border:1px solid #8fbcd9;border-radius:11px;padding:10px;box-sizing:border-box}button{min-height:45px;background:linear-gradient(#bdeaff35,#13283d 47%,#0c1a2a 51%);box-shadow:inset 0 1px #ffffff58;touch-action:manipulation}input{width:100%;background:#111f31;margin:5px 0 9px}#nav{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}#nav button{min-height:56px}.up{grid-column:2}.left{grid-column:1;grid-row:2}.select{grid-column:2;grid-row:2}.right{grid-column:3;grid-row:2}.down{grid-column:2;grid-row:3}.back,.home,.keyboard{grid-row:4}#touchPad{border:1px dashed #9dd9f2;border-radius:12px;margin-top:10px;padding:22px;text-align:center;touch-action:none;user-select:none}ul{list-style:none;padding:0}li{display:flex;gap:10px;justify-content:space-between;align-items:center;border-top:1px solid #8dc6d544;padding:8px 0}li button{min-height:36px}label{display:block}</style>
<main><h1>ELYSIUM</h1><p>Companion dashboard · trusted home Wi-Fi · pairing expires automatically</p>
<section><h2>Remote</h2><form id="nav" method="post" action="'''+action+'">'+controls+'''</form><div id="touchPad" role="group" aria-label="Swipe navigation pad">Swipe to move · tap to select</div><p id="remoteStatus" role="status">TV navigation works while the launcher is focused.</p></section>
<section><h2>Phone keyboard</h2><form method="post" action="'''+action+'''"><input type="hidden" name="action" value="text"><label>Search on Elysium<input name="text" maxlength="180" required placeholder="Type a movie, show or game"></label><button>Send to TV search</button></form><p>Fills the launcher search field only. Does not submit or type into another app.</p></section>
<section><h2>Media queue</h2><p>Build a list without interrupting the TV. The TV opens or searches an item only when someone chooses it.</p><form method="post" action="'''+action+'''"><input type="hidden" name="action" value="queue-add"><label>Title<input name="title" maxlength="100" required></label><label>Media link (optional)<input name="url" type="url" maxlength="600" placeholder="https://…"></label><button>Add to queue</button></form>'''+queue_content+'''</section>'''+audio_html+'''</main>
<script nonce="'''+nonce+'''">(()=>{const nav=document.getElementById('nav'),pad=document.getElementById('touchPad'),status=document.getElementById('remoteStatus');let start=null,busy=false,pending=[];function send(action){if(pending.length>=4){status.textContent='Remote busy; wait a moment.';return}pending.push({action,at:performance.now()});drain()}async function drain(){if(busy)return;busy=true;nav.setAttribute('aria-busy','true');try{while(pending.length){const next=pending.shift();if(performance.now()-next.at>1000){status.textContent='Remote connection is slow; old input skipped.';continue}status.textContent='Sending…';const timeout=new AbortController(),timer=setTimeout(()=>timeout.abort(),1500);try{const r=await fetch(nav.getAttribute('action'),{method:'POST',body:new URLSearchParams({action:next.action}),credentials:'same-origin',signal:timeout.signal});status.textContent=r.ok?'Sent to launcher if focused.':r.status===429?'Remote busy; try again.':'Pairing unavailable; reopen Elysium to pair again.';if(!r.ok){pending=[];break}}catch{status.textContent='Could not reach the TV.';pending=[];break}finally{clearTimeout(timer)}await new Promise(r=>setTimeout(r,100))}}finally{busy=false;nav.setAttribute('aria-busy','false')}}nav.addEventListener('submit',e=>{if(!e.submitter)return;e.preventDefault();send(e.submitter.value)});pad.addEventListener('pointerdown',e=>{start=[e.clientX,e.clientY];pad.setPointerCapture(e.pointerId)});pad.addEventListener('pointerup',e=>{if(!start)return;const dx=e.clientX-start[0],dy=e.clientY-start[1];start=null;send(Math.max(Math.abs(dx),Math.abs(dy))<22?'select':Math.abs(dx)>Math.abs(dy)?dx>0?'right':'left':dy>0?'down':'up')});pad.addEventListener('pointercancel',()=>start=null)})()</script>'''


def companion_manage_queue(app, nonce):
    queue=companion_saved_queue(app)
    out='<h2>Companion media queue</h2><p>Queued titles remain local after pairing expires. Choose them from Elysium or remove them here.</p>'
    for item in queue:
        out+=(f'<form method="post" action="/remote-queue-remove"><input type="hidden" name="token" value="{nonce}">'
              f'<input type="hidden" name="item" value="{html.escape(item["id"],quote=True)}"><span>{html.escape(item["title"])}</span> <button>Remove</button></form>')
    if queue:
        out+=f'<form method="post" action="/remote-queue-clear"><input type="hidden" name="token" value="{nonce}"><button>Clear all queued titles</button></form>'
    else:out+='<p>No queued titles.</p>'
    return out


def companion_remove_queue(app, item, session=None):
    if session is not None and session.running:
        with session.lock:
            session.queue=[] if item is None else [q for q in session.queue if q["id"]!=item]
            session.publish()
        return
    from elysium_update import atomic,regular
    target=app/"phone-remote-state.js"
    if not target.exists() and not target.is_symlink():return
    if regular(target).stat().st_size>65536 or not target.read_text(encoding="utf-8").startswith("window.ElysiumRemoteState = "):
        raise ValueError("An unrelated phone remote state file exists.")
    current=companion_saved_queue(app)
    queue=[] if item is None else [q for q in current if q["id"]!=item]
    record={"id":"","active":False,"expires":0,"commands":[],"queue":queue}
    atomic(target,("window.ElysiumRemoteState = "+json.dumps(record,ensure_ascii=True)+";\n").encode())


class PhoneRemote:
    """One time-limited, opt-in LAN navigation session. No desktop or shell access."""
    ACTIONS=frozenset(("up","down","left","right","select","back","home","keyboard"))
    def __init__(self,app,raw="",audio=False):
        from http.server import BaseHTTPRequestHandler,HTTPServer
        from secrets import token_urlsafe,compare_digest
        from threading import Thread,Lock
        from urllib.parse import parse_qs
        from ipaddress import IPv4Address,IPv4Network
        import time
        self.app=app;self.address=remote_lan_address(raw);self.token=token_urlsafe(18)
        self.id=token_urlsafe(12);self.expires=time.time()+600;self.deadline=time.monotonic()+600;self.commands=[];self.queue=companion_saved_queue(app);self.seq=0;self.peer=None;self.last=0.0;self.page_nonce=token_urlsafe(18)
        self.lock=Lock();self.running=True;self.audio_enabled=audio is True;self.audio_snapshot=None;self.audio_message="";outer=self
        allowed=IPv4Network(self.address+"/24",strict=False)
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def send(self,code,body):
                body=body.encode()
                self.send_response(code)
                for k,v in (("Content-Type","text/html; charset=utf-8"),("Content-Length",str(len(body))),("Cache-Control","no-store"),("Referrer-Policy","same-origin"),("X-Content-Type-Options","nosniff"),("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'; connect-src 'self'; script-src 'nonce-"+outer.page_nonce+"'")):self.send_header(k,v)
                self.end_headers();self.wfile.write(body)
            def permitted(self,path):
                try:peer=IPv4Address(self.client_address[0])
                except ValueError:return False
                return outer.running and time.monotonic()<outer.deadline and peer in allowed and self.headers.get("Host")==outer.host and self.path.isascii() and compare_digest(self.path,path) and (outer.peer is None or outer.peer==str(peer))
            def page(self):
                audio_html=audio_panel(phone=True,path=outer.path,snapshot=outer.audio_snapshot,message=outer.audio_message) if outer.audio_enabled else ""
                self.send(200,companion_phone_page(outer.path,outer.queue,outer.page_nonce,audio_html))
            def do_GET(self):
                if not self.permitted(outer.path):self.send(403,"Pairing link expired or unavailable.");return
                with outer.lock:
                    if outer.peer is None:outer.peer=self.client_address[0]
                self.page()
            def do_POST(self):
                if not self.permitted(outer.path+"/command") or self.headers.get("Origin")!="http://"+outer.host:
                    self.send(403,"Pairing link expired or invalid.");return
                try:
                    length=int(self.headers.get("Content-Length","0"))
                    if not 0<length<3072:raise ValueError()
                    fields=parse_qs(self.rfile.read(length).decode(),max_num_fields=4)
                    action=fields.get("action",[""])[0]
                    with outer.lock:
                        now=time.monotonic()
                        if action in ("audio-refresh","audio-up","audio-down","audio-mute","audio-output") and outer.audio_enabled:
                            if now-outer.last<.25:
                                self.send(429,"Remote busy. Try again.");return
                            outer.last=now
                            try:
                                outer.audio_message=audio_action(action[6:],fields.get("target",[""])[0]) if action!="audio-refresh" else ""
                                outer.audio_snapshot=audio_snapshot()
                            except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError) as err:
                                outer.audio_message="Audio unavailable: "+str(err);outer.audio_snapshot=None
                                self.send(409,html.escape(outer.audio_message));return
                        elif action=="queue-add":
                            if len(outer.queue)>=20:raise ValueError()
                            title,url=companion_item(fields.get("title",[""])[0],fields.get("url",[""])[0])
                            candidate=outer.queue+[dict(id=token_urlsafe(12),title=title,url=url)]
                            if len(json.dumps(candidate,ensure_ascii=True))>35000:raise ValueError()
                            outer.queue=candidate;outer.publish()
                        elif action=="queue-remove":
                            item=fields.get("item",[""])[0]
                            outer.queue=[q for q in outer.queue if q["id"]!=item];outer.publish()
                        elif action=="queue-clear":
                            outer.queue=[];outer.publish()
                        elif action in outer.ACTIONS or action=="text":
                            payload={}
                            if action=="text":
                                text=fields.get("text",[""])[0].strip()
                                if not text or len(text)>180 or any(ord(c)<32 for c in text):raise ValueError()
                                payload={"text":text}
                            if now-outer.last<.08:
                                self.send(429,"Remote busy. Try again.");return
                            previous=outer.commands;old_seq=outer.seq;old_last=outer.last
                            outer.peer=self.client_address[0];outer.last=now;outer.seq+=1
                            outer.commands=(previous+[{"seq":outer.seq,"action":action,"at":int(time.time()*1000),**payload}])[-24:]
                            try:outer.publish()
                            except (OSError,ValueError):
                                outer.commands=previous;outer.seq=old_seq;outer.last=old_last;raise
                        else:raise ValueError()
                except (ValueError,OSError,UnicodeError):self.send(400,"Invalid remote action.");return
                self.send_response(303);self.send_header("Location",outer.path);self.send_header("Cache-Control","no-store");self.end_headers()
        class Server(HTTPServer):
            def get_request(self):
                sock,addr=super().get_request();sock.settimeout(3);return sock,addr
        self.server=Server((self.address,0),Handler)
        self.host=self.address+":"+str(self.server.server_port);self.path="/p/"+self.token
        self.url="http://"+self.host+self.path
        try:self.publish()
        except BaseException:self.server.server_close();raise
        def run():
            try:
                self.server.timeout=.5
                while self.running and time.monotonic()<self.deadline:self.server.handle_request()
            finally:
                self.server.server_close();self.running=False
                try:self.publish()
                except OSError:pass
        self.thread=Thread(target=run,daemon=True);self.thread.start()
    def publish(self):
        from elysium_update import atomic,regular
        target=self.app/"phone-remote-state.js"
        if target.exists() or target.is_symlink():
            if regular(target).stat().st_size>65536 or not target.read_text(encoding="utf-8").startswith("window.ElysiumRemoteState = "):
                raise ValueError("An unrelated phone remote state file exists.")
        record={"id":self.id,"active":self.running,"expires":int(self.expires*1000),"commands":self.commands if self.running else [],"queue":self.queue}
        contents=("window.ElysiumRemoteState = "+json.dumps(record,ensure_ascii=True)+";\n").encode()
        # A Chromium reader can briefly hold the file open on Windows.
        # Retry only a temporary sharing/permission failure, never write in place.
        import time
        for attempt in range(4):
            try:atomic(target,contents);break
            except PermissionError:
                if attempt==3:raise
                time.sleep(.025*(attempt+1))
    def stop(self):
        self.running=False
        self.thread.join(timeout=4)
        self.publish()

# Optional personal collector upgrade: data-only whitelist of the existing fleet response.
OLD_FLEET="""def fleet_status(data):
    nodes=data['nodes']
    active=data.get('fleet',{}).get('requests_active')
    return {'online':len({n['node_id'] for n in nodes if n.get('status')=='online'}),
            'total':len({n['node_id'] for n in nodes}),'active':active if type(active) is int and active>=0 else '?',
            'at':int(time.time()*1000)}
"""
NEW_FLEET="""def fleet_status(data):
    nodes=data['nodes']
    active=data.get('fleet',{}).get('requests_active')
    # elysium-command-telemetry-v1: reuse the same fleet/status response.
    sampled=[]
    for n in nodes[:128]:
        if not isinstance(n,dict):continue
        name=n.get('node_id')
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_. -]{1,72}",name):continue
        state=n.get('status')
        row={'name':name}
        if isinstance(state,str) and state.lower() in ('online','offline','idle','busy','active','running','blocked','waiting','healthy','degraded','unavailable','unknown','reachable','down','completed'):
            row['status']=state.lower()
        for k in ('requests_active','gpu_memory_used_mib','gpu_memory_total_mib'):
            value=n.get(k)
            if type(value) is int and 0<=value<=1_000_000:row[k]=value
        value=n.get('gpu_utilization_percent')
        if type(value) in (int,float) and 0<=value<=100:row['gpu_utilization_percent']=value
        sampled.append(row)
    return {'online':len({n['node_id'] for n in nodes if n.get('status')=='online'}),
            'total':len({n['node_id'] for n in nodes}),'active':active if type(active) is int and active>=0 else '?',
            'at':int(time.time()*1000),'nodes':sampled}
"""
OLD_NORMAL="""        out['inventory']=known
    return out

@contextmanager"""
NEW_NORMAL="""        out['inventory']=known
    # elysium-command-telemetry-v1: whitelist optional aggregate response details.
    fleet=data.get('Herd')
    supplied=fleet.get('nodes') if isinstance(fleet,dict) else None
    if isinstance(supplied,list):
        nodes=[]
        seen=set()
        for item in supplied[:128]:
            if not isinstance(item,dict):continue
            name=item.get('name')
            if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_. -]{1,72}",name) or name in seen:continue
            seen.add(name)
            row={'name':name}
            state=item.get('status')
            if isinstance(state,str) and state.lower() in ('online','offline','idle','busy','active','running','blocked','waiting','healthy','degraded','unavailable','unknown','reachable','down','completed'):
                row['status']=state.lower()
            for k in ('requests_active','gpu_memory_used_mib','gpu_memory_total_mib'):
                value=item.get(k)
                if type(value) is int and 0<=value<=1_000_000:row[k]=value
            if row.get('gpu_memory_used_mib',0)>row.get('gpu_memory_total_mib',0):
                row.pop('gpu_memory_used_mib',None)
                row.pop('gpu_memory_total_mib',None)
            value=item.get('gpu_utilization_percent')
            if type(value) in (int,float) and 0<=value<=100:row['gpu_utilization_percent']=value
            nodes.append(row)
        out['telemetry']={'nodes':nodes}
    return out

@contextmanager"""
MARK='elysium-command-telemetry-v1'
PAIRS=(('monitor_core.py',OLD_FLEET,NEW_FLEET),('snapshot_io.py',OLD_NORMAL,NEW_NORMAL))

def safe_dir(path):
    from elysium_update import Install
    return Install.directory(path)

def safe_file(path):
    from elysium_update import regular
    return regular(path)

def _write(path,data,mode):
    fd,tmp=tempfile.mkstemp(prefix='.telemetry-',dir=path.parent)
    temp=Path(tmp)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        temp.chmod(mode)
        os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)

def upgrade_private_telemetry(app,apply=False):
    app=safe_dir(Path(app).absolute())
    safe_file(app/'private26.js')
    changes=[]
    for filename,old,new in PAIRS:
        target=safe_file(app/filename)
        original=target.read_bytes()
        text=original.decode('utf-8')
        # Preserve CRLF Windows files without affecting private constants.
        nl='\r\n' if '\r\n' in text else '\n'
        old=old.replace('\n',nl);new=new.replace('\n',nl)
        if MARK in text:
            if text.count(MARK)!=1:raise ValueError('Unexpected duplicate collector patch marker.')
            changes.append((target,original,None))
            continue
        if text.count(old)!=1:raise ValueError('Collector differs from the supported original: '+filename)
        result=text.replace(old,new)
        ast.parse(result,filename=filename,feature_version=(3,9))
        changes.append((target,original,result.encode('utf-8')))
    pending=[x for x in changes if x[2] is not None]
    if not pending:return 'Already enhanced; restart the existing collector if necessary.'
    if len(pending)!=len(changes):
        raise ValueError('Partial collector upgrade detected. Review the local backup first.')
    if not apply:return 'Compatible personal collector. No files were changed.'
    backup=app.parent/'.elysium-private-telemetry-backup'
    backup.mkdir(mode=0o700,exist_ok=False)
    modes={p:p.stat().st_mode for p,_,_ in pending}
    try:
        for path,data,_ in pending:
            out=backup/path.name
            with out.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        for path,_,data in pending:_write(path,data,modes[path])
    except BaseException:
        for path,original,_ in pending:
            if path.read_bytes()!=original:_write(path,original,modes[path])
        raise
    return 'Enhanced existing collector. Backup: '+str(backup)+'. Restart the existing collector normally; no new scans were added.'

# Repair Center is intentionally read-only until the user submits a specific,
# authenticated native form. No browser profiles, network scans or credentials.
REPAIR_HELPER_MINIMUM = (4, 4)
REPAIR_EXTENSION_FILES = frozenset((
    "helper.js", "history-core.js", "history-page.js", "history-view.js",
    "history.css", "history.html", "launcher-history.js", "netflix-history.js",
    "results.js", "rom-search.js", "start.css", "youtube-history.js",
))


def repair_report(install, play_lines=(), play_active=False):
    from elysium_update import extension_status, Install, regular, FILES
    checks = []
    def add(name, status, detail, actions=()):
        checks.append(dict(name=name, status=status, detail=detail, actions=list(actions)))
    # Check a deliberately small fixed subset, not personal artwork/templates.
    files = ["Elysium.html", "fit26.js", "glance-palette.js"]
    files += ["private26.js"] if install.channel == "private" else ["launcher.js", "launcher.css", "profiles.js"]
    bad = []
    for name in files:
        try:
            path = regular(install.app/name)
            if not path.stat().st_size: bad.append(name)
        except (OSError, ValueError): bad.append(name)
    for name in ("desktop_tools.py", "start_launcher.py", "elysium_update.py", "play_setup.py"):
        try:
            if not regular(install.root/name).stat().st_size: bad.append(name)
        except (OSError, ValueError): bad.append(name)
    add("Installation", "attention" if bad else "ok",
        "Missing, empty or invalid core files: " + ", ".join(bad) + ". Use the documented repair/reinstall path; don't delete your existing installation."
        if bad else "Core launcher and native helper files are present. This is a presence check, not a full integrity audit.")
    try:
        folder, missing = extension_status(install)
        manifest = json.loads(regular(folder/"manifest.json").read_text(encoding="utf-8"))
        # The popup scripts and dynamically injected scripts are known assets
        # not all enumerated directly in manifest.content_scripts.
        for name in REPAIR_EXTENSION_FILES:
            p = folder/name
            if not p.exists() and not p.is_symlink(): missing.append(name)
            else: regular(p)
        missing = sorted(set(missing))
        allowed = {name for name in missing if "Results/"+name in FILES[install.channel]}
        actions = []
        if missing:
            if "start.css" in missing: actions.append("stylesheet")
            if allowed - {"start.css"}: actions.append("release")
            add("Helper files", "attention", "Missing extension files: " + ", ".join(missing) +
                ". Only allowlisted absent files can be restored; no existing files will be replaced.", actions)
        else:
            add("Helper files", "ok", "Known extension assets are present. Browser activation and permissions require manual verification.")
        version = str(manifest.get("version", ""))
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version) or len(version)>24:
            add("Helper version", "attention", "The bundled manifest version is invalid. Use the documented installer.")
        elif tuple(map(int,version.split("."))) < REPAIR_HELPER_MINIMUM:
            add("Helper version", "attention", "Bundled Helper "+version+" is older than the known supported release. Check for Elysium updates, then load or reload the extension.")
        else:
            add("Helper version", "ok", "Bundled manifest reports "+version+". The version actually loaded in Brave is not visible here.")
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        add("Helper files", "attention", "The manifest or extension directory is malformed, missing or unsafe. Reinstall using the documented instructions; nothing was changed.")
    try:
        command = find_brave()
        add("Brave", "ok" if command else "attention", "Brave was found." if command else "Brave was not found. Use the official setup.", () if command else ("brave",))
    except (OSError, subprocess.SubprocessError):
        add("Brave", "unknown", "Could not complete the local browser check.")
    if play_active:
        add("Play setup", "running", "A setup job is currently active. View its live progress before retrying.")
    elif play_lines:
        problems = sum(bool(re.search(r"could not finish|did not finish|did not complete|setup stopped|not auto-detected|did not confirm|failed|canceled|stopped:", line, re.I)) for line in play_lines)
        add("Play setup", "attention" if problems else "reported", f"{problems} possible issue(s) in the most recent setup log." if problems else "No known failure phrases found in this session's setup log; this is not proof that every game client works.")
    else:
        add("Play setup", "unknown", "No setup result recorded in this helper session.")
    try:
        import play_setup
        flash=play_setup.registered_flashpoint(install)
        add("Flashpoint", "ok" if flash else "unknown", "The registered Flashpoint entry is present." if flash else "No verified Flashpoint launch target; use Play Setup or Flashpoint link settings if you installed it.")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, AttributeError):
        add("Flashpoint", "unknown", "Unable to verify the registered launch target.")
    add("Updater", "attention" if (install.state/"pending").exists() else "reported",
        "An interrupted update record remains. Reopen the desktop launcher for its normal recovery, or use the documented installer." if (install.state/"pending").exists() else
        "Offline check complete. Use Check for updates to compare with GitHub; Repair Center does not contact it automatically.")
    return checks


def restore_missing_release_extension(install):
    """Restore *absent* allowlisted extension files from the exact installed
    stable release. The existing updater verifies repository, SHA256, size,
    edition, archive and filenames. Do not replace manifests or user files."""
    from elysium_update import latest, fetch, payload, FILES, Install, extension_status, regular
    from secrets import compare_digest
    folder, _ = extension_status(install)
    missing = []
    for name in REPAIR_EXTENSION_FILES:
        target = folder/name
        if target.exists() or target.is_symlink():
            regular(target)
        elif "Results/"+name in FILES[install.channel]:
            missing.append(name)
    if not missing:
        return "No eligible missing files; existing files were left unchanged."
    version, asset = latest(install.channel)
    if version != install.version or not asset:
        raise ValueError("No verified release matching this installed version is available. Use the documented installer/recovery; no files were changed.")
    url, digest, size = asset
    data = fetch(url, size)
    if len(data) != size or not compare_digest(hashlib.sha256(data).hexdigest(), digest):
        raise ValueError("Release download could not be verified.")
    files = payload(data, install.channel, version)
    done = []
    for name in sorted(missing):
        entry = "Results/"+name
        if entry not in files or not files[entry]: continue
        Install.directory(folder)
        target=folder/name
        try:
            write_new(target, files[entry], 0o644)
            done.append(name)
        except FileExistsError: continue
    return ("Restored "+", ".join(done)+". " if done else "No missing assets were available in this release. ") + "Review the remaining checks; existing files were not overwritten."


def repair_all_missing(install):
    """Restore only missing allowlisted application files, never personal data.
    If a release is needed, enforce the exact installed stable/test revision.
    """
    from elysium_update import (latest, latest_test, payload, fetch, FILES,
                                NATIVE_FILES, Install, regular, repair_extension_stylesheet)
    from secrets import compare_digest
    if (install.state/"pending").exists() or (install.state/"pending").is_symlink():
        raise ValueError("An interrupted update must be recovered by the desktop launcher first.")
    # The private legacy stylesheet has a bundled exact copy; no network needed.
    changed=[]
    try:
        folder=Install.directory(install.app/"Results")
        if (folder/"manifest.json").is_file() and not (folder/"start.css").exists():
            repair_extension_stylesheet(install)
            if (folder/"start.css").is_file():changed.append("Results/start.css")
    except (OSError,ValueError,TypeError,KeyError):pass
    missing={}
    for name in sorted(FILES[install.channel] | NATIVE_FILES):
        if name in ("Results/manifest.json","Elysium.html"):continue  # private manifests and launcher entry are not repair targets
        base=install.root if name in NATIVE_FILES else install.app
        relative=name.split("/",1)[1] if name in NATIVE_FILES else name
        p=base
        for part in relative.split("/")[:-1]:
            p=p/part
            if not p.exists() and not p.is_symlink():break
            Install.directory(p)
        else:
            p=p/relative.split("/")[-1]
            if p.exists() or p.is_symlink():regular(p)
            else:missing[name]=p
    if not missing:
        return ("Restored "+", ".join(changed)+". " if changed else "No eligible missing files found. ")+"Personal files and installed apps are unchanged."
    version=install.version;revision=install.test_revision
    found,asset=latest_test(install.channel) if revision is not None else latest(install.channel)
    if found!=(revision if revision is not None else version) or not asset:
        raise ValueError("No verified package matching the exact installed build. Use Check for updates or the documented repair installer.")
    url,digest,size=asset;data=fetch(url,size)
    if len(data)!=size or not compare_digest(hashlib.sha256(data).hexdigest(),digest):
        raise ValueError("Repair package verification failed.")
    files=payload(data,install.channel,version)
    for name,p in missing.items():
        if not files.get(name):continue
        Install.directory(p.parent)
        try:
            write_new(p,files[name],0o755 if name.endswith(".sh") else 0o644);changed.append(name)
        except FileExistsError:continue
    # Do not claim that the unpacked extension is enabled or actually loaded.
    return ("Restored "+", ".join(changed)+". " if changed else "No eligible files available in the matching package. ")+"Existing data was untouched. Review remaining checks and reload the Helper if required."


def couch_volume(action):
    """Relative system volume, with fixed commands and no elevation."""
    if action not in ("up","down","mute"):
        raise ValueError("Unknown volume action.")
    if os.name == "nt":
        import ctypes
        # Standard Windows virtual media keys; no shell or injected text.
        code = {"mute":0xAD,"down":0xAE,"up":0xAF}[action]
        ctypes.windll.user32.keybd_event(code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(code, 0, 2, 0)
    else:
        executable = shutil.which("wpctl")
        if executable:
            args = ["set-mute","@DEFAULT_AUDIO_SINK@","toggle"] if action=="mute" else ["set-volume","-l","1.0","@DEFAULT_AUDIO_SINK@","5%+" if action=="up" else "5%-"]
        else:
            executable = shutil.which("pactl")
            if executable:
                args = ["set-sink-mute","@DEFAULT_SINK@","toggle"] if action=="mute" else ["set-sink-volume","@DEFAULT_SINK@","+5%" if action=="up" else "-5%"]
            else:
                executable = shutil.which("amixer")
                args = ["sset","Master","toggle" if action=="mute" else "5%+" if action=="up" else "5%-"]
        if not executable:
            raise ValueError("No supported system audio controller is available. Use your OS volume controls.")
        # Limit volume to 100% for PipeWire. Other audio backends obey their
        # own configured limits and increment the existing system volume.
        subprocess.run([executable,*args],check=True,timeout=8,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return {"up":"Volume increased.","down":"Volume decreased.","mute":"Mute toggled."}[action]


def couch_suspend():
    """Called once only when an explicitly scheduled sleep timer expires."""
    if os.name == "nt":
        import ctypes
        function=ctypes.windll.powrprof.SetSuspendState
        function.argtypes=[ctypes.c_ubyte]*3
        function.restype=ctypes.c_ubyte
        if not function(0,0,0):
            raise OSError("Windows declined the suspend request.")
    else:
        executable=shutil.which("systemctl")
        if not executable:
            raise ValueError("System sleep is unavailable on this installation.")
        subprocess.run([executable,"suspend"],check=True,timeout=12,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return "Sleep requested."


class CouchSleep:
    """One deadline at a time, with no thread or idle polling."""
    OPTIONS=(15,30,60,90,120)
    def __init__(self, clock=None):
        import time
        self.clock=clock or time.monotonic
        self.deadline=None
        self.status="No sleep timer is active."
    def arm(self, minutes):
        if type(minutes) is not int or minutes not in self.OPTIONS:
            raise ValueError("Choose one of the displayed sleep durations.")
        self.deadline=self.clock()+minutes*60
        self.status=f"Sleep scheduled in {minutes} minutes."
    def cancel(self):
        self.deadline=None
        self.status="Sleep timer cancelled."
    def remaining(self):
        return None if self.deadline is None else max(0,self.deadline-self.clock())
    def expire(self, busy=False, suspend=None):
        remaining=self.remaining()
        if remaining is None or remaining>0:
            return False
        self.deadline=None
        if busy:
            self.status="Sleep cancelled because Play Setup is running."
            return False
        try:
            self.status=(suspend or couch_suspend)()
            return True
        except (OSError,ValueError,subprocess.SubprocessError) as err:
            self.status="Could not sleep: "+str(err)
            return False


def appliance_files(root, channel):
    """Exact owned Linux paths and payloads; no PATH or DE settings modified."""
    if channel not in ("public","private"):raise ValueError("Unknown edition.")
    suffix="-private" if channel=="private" else ""
    script=root/"desktop_tools.py"
    python=Path(sys.executable).resolve()
    # Desktop Entry Exec quoting is distinct from shell quoting. Literal % is
    # doubled to prevent field expansion; quotes/backslashes are escaped.
    def arg(x):
        value=str(x)
        if any(ord(c)<32 for c in value):raise ValueError("Unsupported launcher path.")
        return '"'+value.replace("\\","\\\\").replace('"','\\"').replace('$','\\$').replace('`','\\`').replace('%','%%')+'"'
    command=f"{arg(python)} {arg(script)} --appliance"
    entry=(f"[Desktop Entry]\nType=Application\nName=Elysium TV{suffix}\nComment=Elysium user-owned TV mode\nExec={command}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n")
    shell=("#!/bin/sh\n# Elysium user-owned return command\n"
           f"nohup {shlex.quote(str(python))} {shlex.quote(str(script))} --appliance-return </dev/null >/dev/null 2>&1 &\n")
    return {Path.home()/".config/autostart"/("elysium-tv"+suffix+".desktop"):(entry.encode(),0o644),
            Path.home()/".local/bin"/("elysium-return"+suffix):(shell.encode(),0o755)}


def appliance_windows_links(root, channel, enable):
    """User-only startup and return shortcuts; never replace unrelated files."""
    ps=shutil.which("powershell.exe")
    if not ps:raise ValueError("Windows PowerShell is not available.")
    if channel not in ("public","private"):raise ValueError("Unknown edition.")
    py=Path(sys.executable).resolve();quiet=py.with_name("pythonw.exe")
    env=dict(os.environ,ELY_ROOT=str(root),ELY_EXE=str(quiet if quiet.is_file() else py),
             ELY_SUFFIX="-Private" if channel=="private" else "",ELY_ENABLE="1" if enable else "0")
    code=r'''
$ErrorActionPreference='Stop'
$w=New-Object -ComObject WScript.Shell
$startup=[Environment]::GetFolderPath('Startup')
$desktop=[Environment]::GetFolderPath('DesktopDirectory')
if (!$startup -or !$desktop) {throw 'Cannot locate user startup or desktop folder.'}
$scriptName=Join-Path $env:ELY_ROOT 'desktop_tools.py'
$items=@(@{Folder=$startup;Name=('Elysium-TV'+$env:ELY_SUFFIX+'.lnk');Arg='--appliance';Key=''},@{Folder=$desktop;Name=('Elysium-Return'+$env:ELY_SUFFIX+'.lnk');Arg='--appliance-return';Key='CTRL+ALT+HOME'})
foreach($i in $items){
 $out=Join-Path $i.Folder $i.Name
 $args='"'+$scriptName+'" '+$i.Arg
 if(Test-Path -LiteralPath $out){
   $old=$w.CreateShortcut($out)
   if($env:ELY_ENABLE -eq '1' -and ($old.TargetPath -ne $env:ELY_EXE -or $old.Arguments -ne $args)){throw "Unrelated shortcut exists: $out"}
 }
}
foreach($i in $items){
 $out=Join-Path $i.Folder $i.Name
 if($env:ELY_ENABLE -ne '1'){if(Test-Path -LiteralPath $out){$old=$w.CreateShortcut($out);if($old.TargetPath -eq $env:ELY_EXE -and $old.Arguments -eq ('"'+$scriptName+'" '+$i.Arg)){Remove-Item -LiteralPath $out}};continue}
 if(Test-Path -LiteralPath $out){continue}
 $tmp=Join-Path $i.Folder ('.elysium-'+[guid]::NewGuid()+'.lnk')
 try{
  $s=$w.CreateShortcut($tmp);$s.TargetPath=$env:ELY_EXE;$s.Arguments='"'+$scriptName+'" '+$i.Arg;$s.WorkingDirectory=$env:ELY_ROOT
  if($i.Key){$s.Hotkey=$i.Key}
  $s.Description='Elysium optional television mode';$s.Save();[IO.File]::Move($tmp,$out)
 }finally{if(Test-Path -LiteralPath $tmp){Remove-Item -LiteralPath $tmp}}
}
'''
    result=subprocess.run([ps,"-NoProfile","-NonInteractive","-Command",code],env=env,
                          capture_output=True,text=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if result.returncode:raise ValueError("Could not change TV mode shortcuts: "+result.stderr.strip()[:300])


def appliance_configure(root, channel, enable):
    root=Path(root)
    if os.name=="nt":
        appliance_windows_links(root,channel,enable)
    elif sys.platform.startswith("linux"):
        files=appliance_files(root,channel)
        # Validate both destinations first so an unrelated existing command
        # cannot cause a partially applied operation.
        for path,(data,mode) in files.items():
            if path.exists() or path.is_symlink():
                if enable and (path.is_symlink() or not path.is_file() or path.read_bytes()!=data):
                    raise ValueError(f"Unrelated or changed TV mode file: {path}")
        for path,(data,mode) in files.items():
            if enable:write_new(path,data,mode)
            elif path.is_file() and not path.is_symlink() and path.read_bytes()==data:path.unlink()
    else:raise ValueError("TV mode is supported on Windows and Linux.")
    return "TV mode enabled for this user." if enable else "TV mode disabled."


def appliance_focus(channel):
    """Focus a known Elysium window where the desktop supports it."""
    title="Elysium — Personal" if channel=="private" else "Elysium"
    titles=(title,title+" - Brave",title+" — Brave")
    if os.name=="nt":
        import ctypes
        from ctypes import wintypes
        user=ctypes.windll.user32;kernel=ctypes.windll.kernel32
        query=kernel.QueryFullProcessImageNameW;query.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
        kernel.OpenProcess.restype=wintypes.HANDLE;kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
        kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
        user.IsWindowVisible.argtypes=[wintypes.HWND];user.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
        user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
        user.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int];user.SetForegroundWindow.argtypes=[wintypes.HWND]
        user.EnumWindows.argtypes=[callback,wintypes.LPARAM]
        focused=[]
        @callback
        def enum(hwnd,lparam):
            if not user.IsWindowVisible(hwnd):return True
            text=ctypes.create_unicode_buffer(256);user.GetWindowTextW(hwnd,text,256)
            if text.value not in titles:return True
            pid=wintypes.DWORD();user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            process=kernel.OpenProcess(0x1000,False,pid.value)
            if not process:return True
            try:
                path=ctypes.create_unicode_buffer(1024);size=wintypes.DWORD(len(path))
                if not query(process,0,path,ctypes.byref(size)) or Path(path.value).name.lower()!="brave.exe":return True
                user.ShowWindow(hwnd,9)
                if user.SetForegroundWindow(hwnd):focused.append(True);return False
            finally:kernel.CloseHandle(process)
            return True
        user.EnumWindows(enum,0)
        return bool(focused)
    wmctrl=shutil.which("wmctrl")
    if wmctrl and os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        try:
            result=subprocess.run([wmctrl,"-l","-p"],capture_output=True,text=True,timeout=3,check=True)
            for line in result.stdout.splitlines()[:500]:
                pieces=line.split(None,4)
                if len(pieces)!=5 or pieces[4] not in titles or not re.fullmatch(r"0x[0-9a-fA-F]+",pieces[0]) or not pieces[2].isdigit():continue
                exe=Path("/proc")/pieces[2]/"exe"
                if "brave" not in Path(os.readlink(exe)).name.lower():continue
                return subprocess.run([wmctrl,"-ia",pieces[0]],timeout=3,check=False).returncode==0
        except (OSError,subprocess.SubprocessError):pass
    return False


def appliance_launch(root, returning=False):
    """Open the existing Brave profile fullscreen; no kiosk lock or sign-in changes."""
    import time
    from urllib.request import build_opener,ProxyHandler
    from elysium_update import PORTS,regular
    root=Path(root);app=root/"Elysium" if (root/"Elysium").is_dir() else root
    entry=regular(app/"Elysium.html")
    channel="private" if (app/"private26.js").is_file() else "public"
    helper=regular(root/"elysium_update.py")
    command=find_brave()
    if not command:raise ValueError("Brave is not installed.")
    flags={"creationflags":subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=="nt" else {"start_new_session":True}
    def endpoint():
        try:
            with build_opener(ProxyHandler({})).open(f"http://127.0.0.1:{PORTS[channel]}/desktop",timeout=.5) as response:
                body=html.unescape(response.read(128*1024).decode("utf-8"))
            return "Elysium Launcher Setup" in body and "Install: "+str(root)+"</p>" in body
        except (OSError,ValueError):return False
    if not endpoint():
        proc=subprocess.Popen([sys.executable,str(helper),"--channel",channel],cwd=root,
                              stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**flags)
        for _ in range(25):
            if endpoint():break
            if proc.poll() is not None:raise ValueError("The Elysium helper did not start.")
            time.sleep(.2)
        else:
            proc.terminate()
            raise ValueError("The Elysium helper did not respond.")
    if returning and appliance_focus(channel):return
    subprocess.Popen([*command,"--new-window","--start-fullscreen",entry.as_uri()],cwd=root,
                     stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**flags)


# Optional wake-on-LAN. Native local settings only; no scanning, forwarding,
# automatic wakes, arbitrary URLs, or credentials.
WOL_CLIENTS={"none":("No client",None),"steam":("Steam Link","elysium://steam"),"moon":("Moonlight","elysium://moon")}


def wol_values(mac,broadcast,client="none",show=False):
    import ipaddress
    mac=str(mac).strip().lower()
    if not re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}|(?:[0-9a-f]{2}-){5}[0-9a-f]{2}|[0-9a-f]{12}",mac):
        raise ValueError("Use the gaming PC's six-byte Ethernet MAC address.")
    raw=bytes.fromhex(mac.replace(":","").replace("-",""))
    if not any(raw) or raw[0]&1:
        raise ValueError("Use a unicast hardware MAC, not a group or all-zero address.")
    dest=ipaddress.IPv4Address(str(broadcast).strip())
    rfc1918=(ipaddress.IPv4Network("10.0.0.0/8"),ipaddress.IPv4Network("172.16.0.0/12"),ipaddress.IPv4Network("192.168.0.0/16"))
    if not any(dest in net for net in rfc1918):
        raise ValueError("Enter the broadcast address of your local private LAN, not a public or general broadcast.")
    if client not in WOL_CLIENTS or type(show) is not bool:
        raise ValueError("Choose a supported client and shortcut setting.")
    return {"mac":":".join(f"{x:02x}" for x in raw),"broadcast":str(dest),"client":client,"show":show}


def wol_interfaces():
    """Read only this device's configured IPv4 interfaces. No traffic/probes."""
    if os.name=="nt":
        ps=shutil.which("powershell.exe")
        if not ps:raise ValueError("PowerShell is needed to verify local network addresses.")
        cmd=[ps,"-NoProfile","-NonInteractive","-Command",
             "Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred | Select-Object IPAddress,PrefixLength | ConvertTo-Json -Compress"]
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=10,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        values=json.loads(result.stdout or "[]")
        if isinstance(values,dict):values=[values]
        return [(x["IPAddress"],x["PrefixLength"]) for x in values]
    if sys.platform.startswith("linux"):
        ip=shutil.which("ip")
        if not ip:raise ValueError("The iproute2 utility is needed to verify local network addresses.")
        result=subprocess.run([ip,"-j","-4","address","show","up"],capture_output=True,text=True,timeout=5,check=True)
        values=json.loads(result.stdout)
        return [(a["local"],a["prefixlen"]) for item in values for a in item.get("addr_info",[]) if a.get("family")=="inet"]
    raise ValueError("Wake-on-LAN supports Windows and Linux.")


def wol_source(broadcast,interfaces=None):
    """Require an actual configured private-subnet broadcast, not a unicast
    machine address falsely presented as a broadcast. Bind to its local IP."""
    import ipaddress
    dest=ipaddress.IPv4Address(broadcast)
    nets=(ipaddress.IPv4Network("10.0.0.0/8"),ipaddress.IPv4Network("172.16.0.0/12"),ipaddress.IPv4Network("192.168.0.0/16"))
    for address,prefix in wol_interfaces() if interfaces is None else interfaces:
        try:iface=ipaddress.IPv4Interface(f"{address}/{int(prefix)}")
        except (ValueError,TypeError):continue
        if iface.network.prefixlen>30 or not any(iface.network.subnet_of(n) for n in nets):continue
        if iface.ip not in (iface.network.network_address,iface.network.broadcast_address) and iface.network.broadcast_address==dest:
            return str(iface.ip)
    raise ValueError("That address is not the broadcast of a currently configured private IPv4 subnet on this device. Connect to the gaming PC's LAN and verify its subnet in network settings.")


def wol_config_file(install,create=False):
    from elysium_update import Install
    directory=Path.home()/".elysium-wol"
    if create:directory.mkdir(mode=0o700,exist_ok=True)
    if directory.exists() or directory.is_symlink():Install.directory(directory)
    # Private/public and different local installations never share a target.
    key=hashlib.sha256(str(install.root).encode("utf-8")).hexdigest()[:20]
    return directory/(install.channel+"-"+key+".json")


def wol_load(install):
    from elysium_update import regular
    p=wol_config_file(install)
    if not p.exists() and not p.is_symlink():return None
    if regular(p).stat().st_size>1024:raise ValueError("The wake settings file exceeds its limit.")
    record=json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(record,dict) or set(record)!={"mac","broadcast","client","show"}:
        raise ValueError("Invalid local wake settings.")
    return wol_values(**record)


def wol_marker(install):
    """Generated file is only a boolean; no MAC, address or other config."""
    from elysium_update import regular,atomic,Install
    path=Install.directory(install.app)/"wol-play-state.js"
    if path.exists() or path.is_symlink():regular(path)
    config=wol_load(install)
    atomic(path,b"window.ElysiumWakePlay = "+(b"true" if config and config["show"] else b"false")+b";\n")


def wol_save(install,mac,broadcast,client="none",show=False):
    from elysium_update import regular,atomic
    config=wol_values(mac,broadcast,client,show)
    wol_source(config["broadcast"])
    p=wol_config_file(install,True)
    if p.exists() or p.is_symlink():regular(p)
    atomic(p,json.dumps(config,sort_keys=True).encode())
    if os.name!="nt":p.chmod(0o600)
    wol_marker(install)
    return "Saved local wake settings. No packet was sent. Reload Elysium if you changed the optional Play shortcut."


def wol_forget(install):
    from elysium_update import regular
    p=wol_config_file(install)
    if p.exists() or p.is_symlink():regular(p).unlink()
    wol_marker(install)
    return "Wake settings removed. No packet was sent. Reload Elysium."


def wol_send(install):
    import socket
    config=wol_load(install)
    if not config:raise ValueError("Save the gaming PC settings first.")
    source=wol_source(config["broadcast"])
    mac=bytes.fromhex(config["mac"].replace(":",""))
    packet=b"\xff"*6+mac*16
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1)
        sock.bind((source,0))
        sock.settimeout(2)
        if sock.sendto(packet,(config["broadcast"],9))!=len(packet):
            raise OSError("The wake packet was not sent completely.")
    return "One wake packet was sent. This does not prove the PC powered on. Allow time for startup, then select the remote-play client."


def wol_page(install,nonce):
    config=wol_load(install)
    display=config or {"mac":"","broadcast":"","client":"none","show":False}
    esc=html.escape
    options="".join(f'<option value="{k}"'+(" selected" if k==display["client"] else "")+'>'+esc(v[0])+'</option>' for k,v in WOL_CLIENTS.items())
    out='<p>Wake one PC on your current private LAN. Enable Wake-on-LAN in the target PC’s firmware and Ethernet settings. This cannot wake a PC across the internet or Tailscale.</p>'
    if config:
        out+=(f'<form method="post" action="/wol-send"><input type="hidden" name="token" value="{nonce}">'
              '<button type="submit">Send one wake packet</button></form>')
        label,uri=WOL_CLIENTS[config["client"]]
        if uri:out+=f'<p><a href="{uri}">Open {esc(label)}</a> (separate click; only if already installed and configured).</p>'
    out+=(f'<form method="post" action="/wol-save"><input type="hidden" name="token" value="{nonce}">'
          f'<label>Gaming PC Ethernet MAC<input name="mac" maxlength="17" placeholder="00:11:22:33:44:55" value="{esc(display["mac"],quote=True)}" required></label>'
          f'<label>Local LAN broadcast IPv4<input name="broadcast" maxlength="15" placeholder="192.168.1.255" value="{esc(display["broadcast"],quote=True)}" required></label>'
          f'<label>Remote-play client<select name="client">{options}</select></label>'
          '<label><input type="checkbox" name="show" value="yes"'+(" checked" if display["show"] else "")+'> Show Wake gaming PC in Play</label>'
          '<button type="submit">Save settings (do not wake)</button></form>')
    if config:
        out+=(f'<form method="post" action="/wol-forget"><input type="hidden" name="token" value="{nonce}">'
              '<button type="submit">Forget saved wake settings</button></form>')
    return out+'<p>Configuration stays on this user account, outside the app installation so updates and reinstalls at the same path preserve it. Use Forget saved wake settings to erase it. It is not included in a transferable profile.</p>'


# Local-machine dashboard. Sample on a user-opened page only; no background
# process or network request. Missing/unsupported fields remain unavailable.
def _htpc_command(argv, timeout=3):
    kwargs={"creationflags":subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {}
    return subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,text=True,errors="replace",timeout=timeout,check=True,**kwargs).stdout.strip()


def _htpc_cpu_sample(path=Path("/proc/stat")):
    fields=path.read_text().splitlines()[0].split()
    if fields[0]!="cpu" or len(fields)<9:raise ValueError("CPU counters unavailable.")
    counters=list(map(int,fields[1:9])) # guest time is already included in user/nice
    return sum(counters),counters[3]+counters[4]


def _htpc_cpu_delta(before,after):
    dt=after[0]-before[0]; idle=after[1]-before[1]
    if dt<=0 or not 0<=idle<=dt:return None
    return round(100*(dt-idle)/dt)


def _htpc_linux_temperature(root=Path("/sys")):
    """Limit to identifiable CPU/package sensors, not generic chassis zones."""
    values=[]
    for chip in sorted((root/"class/hwmon").glob("hwmon*"))[:32]:
        try:name=(chip/"name").read_text().strip()
        except OSError:continue
        if name not in ("coretemp","k10temp","zenpower","cpu_thermal","soc_thermal"):continue
        for p in sorted(chip.glob("temp*_input"))[:32]:
            try:
                label=p.with_name(p.name.replace("_input","_label"))
                desc=label.read_text().strip().lower() if label.is_file() else ""
                # AMD Tctl is a control value with possible offset. Prefer Tdie;
                # Intel Package sensors represent package temperature.
                if name=="coretemp" and not re.match(r"package id [0-9]+$",desc):continue
                if name in ("k10temp","zenpower") and desc!="tdie":continue
                value=int(p.read_text())/1000
                if -20<=value<=150:values.append(value)
            except (OSError,ValueError):continue
    for zone in sorted((root/"class/thermal").glob("thermal_zone*"))[:32]:
        try:
            kind=(zone/"type").read_text().strip().lower()
            if kind not in ("cpu-thermal","cpu_thermal","cpu-therm","x86_pkg_temp","soc-thermal","soc_thermal"):continue
            value=int((zone/"temp").read_text())/1000
            if -20<=value<=150:values.append(value)
        except (OSError,ValueError):continue
    return round(max(values),1) if values else None


def _htpc_windows_snapshot():
    ps=shutil.which("powershell.exe")
    if not ps:return {}
    cmd=("$ErrorActionPreference='SilentlyContinue';"
         "$cpu=Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter \"Name='_Total'\";"
         "$os=Get-CimInstance Win32_OperatingSystem;"
         "$adapters=@(Get-NetAdapter -Physical | Select-Object Status);"
         "[pscustomobject]@{cpu=$cpu.PercentProcessorTime;total=$os.TotalVisibleMemorySize;"
         "free=$os.FreePhysicalMemory;adapters=$adapters}|ConvertTo-Json -Compress -Depth 3")
    data=json.loads(_htpc_command([ps,"-NoProfile","-NonInteractive","-Command",cmd],8) or "{}")
    return data if isinstance(data,dict) else {}


def htpc_snapshot(install):
    import platform,time
    report={k:"Unavailable" for k in ("CPU load","CPU temperature","Memory","Install volume","Audio output","Network link")}
    report["Operating system"]=platform.system()+" "+platform.release()
    report["Logical CPUs"]=str(os.cpu_count()) if os.cpu_count() else "Unavailable"
    try:
        d=shutil.disk_usage(install.root)
        report["Install volume"]=f"{d.free/1024**3:.1f} GiB free of {d.total/1024**3:.1f} GiB on the Elysium volume"
    except OSError:pass
    if sys.platform.startswith("linux"):
        try:
            first=_htpc_cpu_sample();time.sleep(.18);cpu=_htpc_cpu_delta(first,_htpc_cpu_sample())
            if cpu is not None:report["CPU load"]=f"{cpu}% busy (brief local sample)"
        except (OSError,ValueError,IndexError):pass
        try:
            t=_htpc_linux_temperature()
            if t is not None:report["CPU temperature"]=f"{t:g} °C (highest identified CPU/SoC sensor)"
        except (OSError,ValueError):pass
        try:
            mem={line.split(":")[0]:int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines() if ":" in line and len(line.split())>=2}
            if 0<=mem["MemAvailable"]<=mem["MemTotal"] and mem["MemTotal"]>0:
                report["Memory"]=f"{(mem['MemTotal']-mem['MemAvailable'])/1048576:.1f} GiB in use of {mem['MemTotal']/1048576:.1f} GiB"
        except (OSError,ValueError,KeyError,IndexError):pass
        try:
            states=[]
            for p in sorted(Path("/sys/class/net").iterdir())[:64]:
                if p.name=="lo":continue
                try:
                    # Physical link only; virtual bridges/tunnels do not imply an Internet connection.
                    if (p/"device").exists():states.append((p/"operstate").read_text().strip())
                except OSError:pass
            if states:report["Network link"]=f"{states.count('up')} physical interface(s) up of {len(states)} reported; no Internet/host probe"
        except OSError:pass
        try:
            wpctl=shutil.which("wpctl")
            if wpctl:
                value=_htpc_command([wpctl,"get-volume","@DEFAULT_AUDIO_SINK@"])
                m=re.fullmatch(r"Volume:\s*([0-9]+(?:\.[0-9]+)?)\s*(\[MUTED\])?",value)
                if m:
                    level=float(m[1])
                    if 0<=level<=10:report["Audio output"]=f"{round(level*100)}% volume · "+("muted" if m[2] else "not muted")+" (default sink)"
            elif shutil.which("pactl"):
                p=shutil.which("pactl")
                v=_htpc_command([p,"get-sink-volume","@DEFAULT_SINK@"]);m=_htpc_command([p,"get-sink-mute","@DEFAULT_SINK@"])
                levels=[int(x) for x in re.findall(r"/\s*([0-9]{1,4})%",v)]
                if levels and re.fullmatch(r"Mute: (yes|no)",m):
                    report["Audio output"]=f"{round(sum(levels)/len(levels))}% average channel volume · "+("muted" if m.endswith("yes") else "not muted")+" (default sink)"
        except (OSError,ValueError,subprocess.SubprocessError):pass
    elif os.name=="nt":
        try:
            data=_htpc_windows_snapshot()
            cpu=data.get("cpu")
            if type(cpu) in (int,float) and 0<=cpu<=100:report["CPU load"]=f"{cpu:g}% busy (Windows performance counter)"
            total,free=data.get("total"),data.get("free")
            if type(total) in (int,float) and type(free) in (int,float) and 0<=free<=total and total>0:
                report["Memory"]=f"{(total-free)/1048576:.1f} GiB in use of {total/1048576:.1f} GiB"
            adapters=data.get("adapters")
            if isinstance(adapters,list) and adapters:
                report["Network link"]=f"{sum(isinstance(x,dict) and x.get('Status')=='Up' for x in adapters)} physical interface(s) up of {len(adapters)} reported; no Internet/host probe"
            # ACPI thermal zones are not reliable evidence of CPU-package
            # temperature. Windows audio endpoint telemetry is not queried.
        except (OSError,ValueError,TypeError,subprocess.SubprocessError):pass
    return report


def htpc_page(install):
    items=htpc_snapshot(install)
    out='<p>This device only, sampled when this page opens. No homelab access or continuous monitoring.</p><div class="htpcCards">'
    for label,value in items.items():
        out+='<section><h2>'+html.escape(label)+'</h2><p>'+html.escape(value)+'</p></section>'
    out+='</div><p>Unavailable means the OS did not expose a supported reliable reading. Link state is not a connection or throughput test.</p><p><a href="/htpc">Refresh local snapshot</a> · <a href="/couch">System volume and sleep</a> · <a href="/repair">Repair Center</a></p>'
    return out


REMOTE_PLAY_CLIENTS={
    "xbox":("Xbox Remote Play","https://www.xbox.com/remoteplay","Pair and sign in using Xbox's own controls."),
    "ps5":("PlayStation / chiaki-ng","elysium://ps5","Register your console inside chiaki-ng."),
    "steam":("Steam Link / Remote Play","elysium://steam","Enable Remote Play and pair within Steam."),
    "moon":("Moonlight","elysium://moon","Configure Sunshine or a supported host, then pair in Moonlight."),
}
REMOTE_PLAY_LINUX={"ps5":"chiaki-ng","steam":"steamlink","moon":"moonlight"}


def remote_play_values(client,label,address):
    import ipaddress
    if client not in REMOTE_PLAY_CLIENTS:raise ValueError("Select a known remote-play client.")
    if not isinstance(label,str) or len(label)>70 or any(ord(c)<32 for c in label):raise ValueError("Use a short plain-text host label.")
    label=label.strip()
    if not label:raise ValueError("Enter a device label.")
    address=str(address).strip()
    if address:
        # Literal private IPv4 (including CGNAT/Tailscale), only as a local
        # reminder for the user. No probe until they explicitly request one.
        addr=ipaddress.IPv4Address(address)
        networks=(ipaddress.IPv4Network("10.0.0.0/8"),ipaddress.IPv4Network("172.16.0.0/12"),ipaddress.IPv4Network("192.168.0.0/16"),ipaddress.IPv4Network("100.64.0.0/10"))
        if not any(addr in n and addr not in (n.network_address,n.broadcast_address) for n in networks):raise ValueError("Use a private or Tailscale IPv4 address, or leave it blank.")
        address=str(addr)
    return {"client":client,"label":label,"address":address}


def remote_play_file(install,create=False):
    from elysium_update import Install
    directory=Path.home()/".elysium-remote-play"
    if create:directory.mkdir(mode=0o700,exist_ok=True)
    if directory.exists() or directory.is_symlink():Install.directory(directory)
    key=hashlib.sha256(str(install.root).encode("utf-8")).hexdigest()[:20]
    return directory/(install.channel+"-"+key+".json")


def remote_play_targets(install):
    from elysium_update import regular
    path=remote_play_file(install)
    if not path.exists() and not path.is_symlink():return []
    if regular(path).stat().st_size>4096:raise ValueError("Remote-play settings exceed the limit.")
    data=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,list) or len(data)>8:raise ValueError("Invalid saved target list.")
    clean=[]
    for row in data:
        if not isinstance(row,dict) or set(row)!={"client","label","address"}:raise ValueError("Invalid target record.")
        clean.append(remote_play_values(**row))
    return clean


def remote_play_save(install,client,label,address):
    from elysium_update import regular,atomic
    item=remote_play_values(client,label,address)
    data=remote_play_targets(install)
    data=[row for row in data if (row["client"],row["label"])!=(client,item["label"])]
    if len(data)>=8:raise ValueError("At most eight devices can be saved. Remove one first.")
    data.append(item)
    path=remote_play_file(install,True)
    if path.exists() or path.is_symlink():regular(path)
    atomic(path,json.dumps(data,ensure_ascii=True).encode())
    if os.name!="nt":path.chmod(0o600)
    return "Device saved. No connection, scan, wake or pairing attempted."


def remote_play_remove(install,index):
    from elysium_update import regular,atomic
    data=remote_play_targets(install)
    if type(index) is not int or not 0<=index<len(data):raise ValueError("Unknown saved target.")
    del data[index]
    path=regular(remote_play_file(install))
    atomic(path,json.dumps(data,ensure_ascii=True).encode())
    return "Device removed. No client settings were changed."


def remote_play_ready(install):
    from play_setup import CLIENTS,windows_exe
    readiness={"xbox":"Browser shortcut · account and console status unknown"}
    for key in ("steam","moon","ps5"):
        state="Client not detected"
        try:
            label,flatpak,winget,names,folders=CLIENTS[key]
            if os.name=="nt":
                if windows_exe(winget,names,folders):state="Client executable detected · pairing and shortcut association not verified"
            elif sys.platform.startswith("linux"):
                if shutil.which(REMOTE_PLAY_LINUX[key]):state="Client command detected · pairing and shortcut association not verified"
                elif shutil.which("flatpak"):
                    if _htpc_command([shutil.which("flatpak"),"info","--show-ref",f"app/{flatpak}//stable"],3):state="Flatpak client detected · pairing and shortcut association not verified"
            else:state="Client detection unavailable"
        except (OSError,ValueError,subprocess.SubprocessError):state="Client not detected or local detection unavailable"
        readiness[key]=state
    return readiness


def _remote_play_tailscale_status(addresses):
    """Read daemon status once and return *only* exact configured IP matches."""
    tool=shutil.which("tailscale.exe" if os.name=="nt" else "tailscale")
    if not tool or not addresses:return {}
    try:
        raw=_htpc_command([tool,"status","--json"],3)
        if len(raw)>4*1024*1024:return {}
        data=json.loads(raw)
        if data.get("BackendState")!="Running":return {}
        peers=data.get("Peer")
        if not isinstance(peers,dict):return {}
        # No names, other peers, routes, identities or debug fields are returned.
        result={}
        for peer in peers.values():
            if not isinstance(peer,dict) or not isinstance(peer.get("TailscaleIPs"),list):continue
            online=peer.get("Online")
            if type(online) is not bool:continue
            for ip in peer["TailscaleIPs"]:
                if isinstance(ip,str) and ip in addresses:
                    result[ip]="Tailscale reports online (control-plane status only)" if online else "Tailscale does not report this peer online; reachability unverified"
        return result
    except (OSError,ValueError,TypeError,AttributeError,subprocess.SubprocessError):return {}


def _remote_play_ping_allowed(ip,interfaces):
    import ipaddress
    addr=ipaddress.IPv4Address(ip)
    # Do not issue ICMP to subnet broadcasts, even if a numeric address was
    # entered in the saved device reminder. Avoid ambiguous remote routes.
    if addr.packed[-1] in (0,255):return False
    tail=ipaddress.IPv4Network("100.64.0.0/10")
    eligible=False
    for source,prefix in interfaces:
        try:iface=ipaddress.IPv4Interface(f"{source}/{int(prefix)}")
        except (ValueError,TypeError):continue
        if addr in iface.network and iface.network.prefixlen<=30:
            if addr in (iface.network.network_address,iface.network.broadcast_address):return False
            if addr not in tail:eligible=True
    # A 100.64/10 address alone is not proof of a Tailscale peer. Prefer the
    # exact daemon match above, and never probe unmatched CGNAT addresses.
    return eligible


def _remote_play_ping(ip):
    tool=shutil.which("ping.exe" if os.name=="nt" else "ping")
    if not tool:return "ICMP tool unavailable; reachability unverified"
    windows=os.name=="nt"
    args=[tool,"-4","-n","1","-w","1000",ip] if windows else [tool,"-n","-c","1","-W","1","-w","2",ip]
    kwargs={"creationflags":subprocess.CREATE_NO_WINDOW} if windows else {}
    try:
        r=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,text=True,errors="replace",timeout=2.5,check=False,**kwargs)
        # Windows ping may return success for a destination-unreachable ICMP
        # from another router. Require a reply line for the target and TTL.
        reply=r.returncode==0 and (not windows or any(re.search(r"(?<![0-9.])"+re.escape(ip)+r"(?![0-9.])",line) and re.search(r"\bTTL\s*[=:]",line,re.I) for line in r.stdout.splitlines()))
        if reply:return "ICMP response received (host reachable at check time)"
    except (OSError,subprocess.SubprocessError):pass
    return "No ICMP response verified; device may be asleep, filtered or unreachable"


def remote_play_check(install):
    """Explicit one-shot check of saved numeric IPs only. No polling or ports."""
    targets=remote_play_targets(install)
    addresses={row["address"] for row in targets if row["address"]}
    if not addresses:return {}
    result=_remote_play_tailscale_status(addresses)
    unmatched=addresses-set(result)
    if not unmatched:return result
    try:interfaces=wol_interfaces()
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):interfaces=[]
    # Bound concurrency and count (max 8 saved targets, one ping per unique IP).
    eligible=[]
    for addr in sorted(unmatched):
        if _remote_play_ping_allowed(addr,interfaces):eligible.append(addr)
        else:result[addr]="No verified local LAN route or matching Tailscale peer; not probed"
    if eligible:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(4,len(eligible))) as pool:
            result.update(zip(eligible,pool.map(_remote_play_ping,eligible)))
    return result


def remote_play_page(install,nonce,status=None):
    ready=remote_play_ready(install);targets=remote_play_targets(install)
    status=status or {}
    out='<p>Open the client you already use. These are local installation hints, not console reachability, pairing, account, latency or streaming status. Saved addresses are reminders. Connection checks happen only when explicitly requested.</p><div class="htpcCards">'
    for client,(label,uri,helptext) in REMOTE_PLAY_CLIENTS.items():
        out+='<section><h2>'+html.escape(label)+'</h2><p>'+html.escape(ready[client])+'</p><p>'+html.escape(helptext)+'</p><p><a href="'+uri+'" target="_blank" rel="noreferrer noopener">Open client</a></p></section>'
    out+='</div><h2>Your remote-play devices</h2>'
    if any(row["address"] for row in targets):
        out+=(f'<form method="post" action="/remote-play-check"><input type="hidden" name="token" value="{nonce}">'
              '<button type="submit">Check configured targets</button></form>'
              '<p>Uses available local Tailscale status for exact listed peers, otherwise one bounded ICMP request per distinct configured on-LAN IP. No continuous polling. No response is not proof that a device is offline; reachability does not prove pairing or streaming readiness.</p>')
    for i,row in enumerate(targets):
        label,uri,_=REMOTE_PLAY_CLIENTS[row["client"]]
        out+=('<section><h3>'+html.escape(row["label"])+'</h3><p>'+html.escape(label)+' · '+html.escape(row["address"] or "Address not saved")+
              ' · '+html.escape(status.get(row['address'],'Reachability not checked'))+'</p><form method="post" action="/remote-play-remove"><input type="hidden" name="token" value="'+nonce+
              '"><input type="hidden" name="index" value="'+str(i)+'"><button type="submit">Remove saved device</button></form></section>')
    if not targets:out+='<p>No devices saved. You can use any client without saving one here.</p>'
    if len(targets)<8:
        options="".join(f'<option value="{k}">{html.escape(v[0])}</option>' for k,v in REMOTE_PLAY_CLIENTS.items())
        out+=(f'<form method="post" action="/remote-play-save"><input type="hidden" name="token" value="{nonce}">'
              f'<label>Client<select name="client">{options}</select></label>'
              '<label>Device name<input name="label" maxlength="70" required placeholder="Gaming PC"></label>'
              '<label>Optional private IPv4 reminder<input name="address" maxlength="15" placeholder="192.168.1.5"></label>'
              '<button type="submit">Save device (no connection)</button></form>')
    return out+'<p><a href="/wol">Wake gaming PC (separate manual action)</a> · <a href="/play">Set up Play clients</a> · <a href="/remote-play">Refresh local client checks</a></p><p>Device reminders are saved only on this account for this edition and installation path, retained across reinstall. Remove them individually here. No usernames, passwords or pairing secrets are requested.</p>'


def dashboard_look(raw):
    """Validated visual tokens from the launcher; no image URL/path or HTML."""
    if not isinstance(raw,str) or len(raw)>160:return None
    match=re.fullmatch(r"([0-9a-fA-F]{6})-([0-9a-fA-F]{6})-([0-9a-fA-F]{6})-([0-9a-fA-F]{6})-([0-9a-fA-F]{6});([a-z0-9-]{1,40});(tablet|xmb|dashboard|dock)",raw)
    if not match:return None
    return tuple(v.lower() for v in match.groups())


def dashboard_look_css(look):
    if not look:return ""
    base,left,right,ice,glow,texture,layout=look
    css=(f":root{{--look-base:#{base};--look-left:#{left};--look-right:#{right};--look-ice:#{ice};--look-glow:#{glow};--accent:color-mix(in srgb,#{ice} 72%,#d6f3ff)}}"
         "body{background:radial-gradient(ellipse at 20% 0%,color-mix(in srgb,var(--look-left) 56%,#080d16),transparent 64%),radial-gradient(ellipse at 94% 20%,color-mix(in srgb,var(--look-right) 38%,#070b12),transparent 56%),color-mix(in srgb,var(--look-base) 42%,#070b12);color:#eff8ff}"
         "main{border-color:color-mix(in srgb,var(--accent) 56%,transparent);background:linear-gradient(150deg,#ffffff20,transparent 56%),color-mix(in srgb,var(--look-base) 25%,#101a2b99);box-shadow:inset 0 1px #ffffff50,0 16px 40px #0007}"
         "button{background:linear-gradient(#ffffff2a,transparent 45%,#0004 48%,transparent),color-mix(in srgb,var(--look-left) 32%,#111b2c);border-color:color-mix(in srgb,var(--accent) 75%,transparent)}"
         ".htpcCards section{background:linear-gradient(145deg,#ffffff16,transparent),color-mix(in srgb,var(--look-right) 26%,#101927);border-color:color-mix(in srgb,var(--accent) 40%,transparent)}"
         "input:not([type=checkbox]),select{background:color-mix(in srgb,var(--look-left) 15%,#101b2b);border-color:color-mix(in srgb,var(--accent) 44%,transparent)}")
    if texture=="minimal":css+="main,button,.htpcCards section{background:#182231;box-shadow:none;border-radius:6px}"
    elif texture=="industrial":css+="main,button,.htpcCards section{border-radius:3px;background:repeating-linear-gradient(0deg,#ffffff08 0 1px,transparent 1px 5px),linear-gradient(#29333c,#151d27);box-shadow:inset 0 1px #ffffff60,inset 0 -2px #0009}"
    elif texture.startswith("handheld-"):
        css+="main,button,.htpcCards section{border:3px double var(--accent);border-radius:0;box-shadow:inset 0 0 0 3px #0005;background:linear-gradient(#273748,#101a29)}h1,h2,h3{font-family:ui-monospace,monospace}"
    elif texture.startswith(("player-","desktop-","console-","game-")) or texture in ("cassette","silverline","bento","luna","oxygen","ambiance"):
        css+="main,button,.htpcCards section{border-radius:5px;box-shadow:inset 0 2px #ffffff50,inset 0 -3px #0008;background:linear-gradient(180deg,#ffffff28,transparent 48%,#0004 49%,#0002),color-mix(in srgb,var(--look-left) 22%,#172134)}"
        if texture.startswith("game-"):css+="h1,h2,h3{font-family:ui-monospace,Consolas,monospace;letter-spacing:.055em}"
    elif texture=="aqua":css+="button{border-radius:20px;background:linear-gradient(#d9f9ff70,#3686aa36 47%,#0a263c91 50%,#79b4d450)}"
    # Retain the chosen layout's density without compromising the native form
    # structure or narrow-screen navigation.
    if layout=="dashboard":css+="body{max-width:64rem}"
    elif layout=="xmb":css+="body{max-width:39rem}.htpcCards{grid-template-columns:1fr}"
    elif layout=="dock":css+="body{max-width:52rem}"
    css+="@media(max-width:600px){body{margin:4vh auto}}"
    return css



"""Optional, on-demand, verified system audio controls (no elevation or shell)."""
# All imports intentionally local so this block can be integrated into desktop_tools.py
# without requiring new dependencies or replacing existing helper entry points.

from threading import RLock as _audio_RLock
_audio_lock = _audio_RLock()


def _audio_command(executable, *args):
    import os, subprocess
    result = subprocess.run([executable, *args], check=True, timeout=2,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            text=True, encoding="utf-8", errors="replace",
                            env={**os.environ, "LC_ALL":"C"})
    if len(result.stdout) > 262144:
        raise ValueError("Audio device response is too large.")
    return result.stdout.strip()


def _audio_pulse_snapshot(executable):
    import json, re
    rows = json.loads(_audio_command(executable, "--format=json", "list", "sinks"))
    default = _audio_command(executable, "get-default-sink")
    if not isinstance(rows, list) or not 0 < len(rows) <= 64:
        raise ValueError("No supported audio output is available.")
    devices = []
    current = None
    for row in rows:
        name = row.get("name", "")
        index = row.get("index")
        if type(index) is not int or not 0 <= index < 2**32 or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,240}", name):
            continue
        device = {"id":str(index), "name":str(row.get("description") or name)[:140], "native":name}
        devices.append(device)
        if name == default:
            levels = [float(v["value_percent"].rstrip("%")) for v in row["volume"].values()]
            if not levels or not all(0 <= v <= 1000 for v in levels) or type(row.get("mute")) is not bool:
                raise ValueError("Current volume could not be read.")
            current = {"default":device["id"], "level":round(sum(levels)/len(levels)), "muted":row["mute"]}
    if current is None:
        raise ValueError("Default audio output could not be located.")
    return dict(backend="PulseAudio / PipeWire compatibility", devices=devices,
                switchable=True, settings=False, **current)


def _audio_wire_snapshot(executable):
    import re
    # Standard tree from wpctl status: only parse the Audio > Sinks subsection.
    # Do not treat sources, ports, filters or streams as playback devices.
    rows = _audio_command(executable, "status").splitlines()
    active = False
    devices = []
    default = None
    for line in rows:
        if re.search(r"\bSinks:\s*$", line):
            active = True
            continue
        if not active:
            continue
        if re.search(r"(?:├─|└─)\s*[^:]+:\s*$",line) or (line and line[0].isalpha()):
            break
        m = re.search(r"(\*)?\s*(\d{1,10})\.\s+(.+?)(?:\s+\[vol:.*)?\s*$", line)
        if not m:
            continue
        item = {"id":m[2],"name":m[3].strip()[:140]}
        devices.append(item)
        if m[1]:
            default = item["id"]
    if not devices or len(devices)>64 or default is None:
        raise ValueError("Default playback device could not be identified.")
    value = _audio_command(executable, "get-volume", "@DEFAULT_AUDIO_SINK@")
    m = re.fullmatch(r"Volume:\s*([0-9]+(?:\.[0-9]+)?)\s*(\[MUTED\])?",value)
    if not m or not 0 <= float(m[1]) <= 10:
        raise ValueError("Current volume could not be read.")
    return {"backend":"PipeWire","devices":devices,"default":default,
            "level":round(float(m[1])*100),"muted":bool(m[2]),"switchable":True,"settings":False}


def _audio_windows(action=None,level=None):
    """Documented Windows Core Audio: IMMDeviceEnumerator, IAudioEndpointVolume.
    No undocumented IPolicyConfig or registry default-output manipulation.
    """
    import ctypes as c
    from uuid import UUID
    from ctypes.wintypes import DWORD, BOOL
    class GUID(c.Structure):
        _fields_=[("bytes",c.c_ubyte*16)]
    def guid(s):
        return GUID((c.c_ubyte*16).from_buffer_copy(UUID(s).bytes_le))
    class KEY(c.Structure):
        _fields_=[("fmtid",GUID),("pid",DWORD)]
    class VALUE(c.Union):
        _fields_=[("pwszVal",c.c_wchar_p),("reserved",c.c_void_p*2)]
    class PROP(c.Structure):
        _fields_=[("vt",c.c_ushort),("r1",c.c_ushort),("r2",c.c_ushort),("r3",c.c_ushort),("value",VALUE)]

    ole=c.windll.ole32
    HRESULT=c.c_long
    ptr=c.c_void_p
    def check(hr):
        if hr<0:
            raise OSError("Windows audio API returned 0x%08X."%(hr&0xFFFFFFFF))
    def method(obj,index,restype,*args):
        return c.WINFUNCTYPE(restype,ptr,*args)(c.cast(obj,c.POINTER(c.POINTER(ptr))).contents[index])
    def call(obj,index,argtypes,*args):
        check(method(obj,index,HRESULT,*argtypes)(obj,*args))
    def release(obj):
        if obj:
            method(obj,2,c.c_ulong)(obj)
    def endpoint_id(obj):
        result=ptr()
        call(obj,5,[c.POINTER(ptr)],c.byref(result))
        try:
            return c.wstring_at(result)
        finally:
            ole.CoTaskMemFree.argtypes=[ptr];ole.CoTaskMemFree(result)
    def label(obj):
        store=ptr();prop=PROP()
        try:
            call(obj,4,[DWORD,c.POINTER(ptr)],0,c.byref(store))
            key=KEY(guid("a45c254e-df1c-4efd-8020-67d146a850e0"),14)
            call(store,5,[c.POINTER(KEY),c.POINTER(PROP)],c.byref(key),c.byref(prop))
            if prop.vt==31 and prop.value.pwszVal:
                return str(prop.value.pwszVal)[:140]
            return "Playback device"
        except OSError:
            return "Playback device"
        finally:
            ole.PropVariantClear.argtypes=[c.POINTER(PROP)];ole.PropVariantClear(c.byref(prop))
            release(store)

    ole.CoInitializeEx.argtypes=[ptr,DWORD];ole.CoInitializeEx.restype=HRESULT
    hr=ole.CoInitializeEx(None,2)
    own_com=hr>=0
    if not own_com and (hr&0xFFFFFFFF)!=0x80010106:check(hr)
    enum=ptr();device=ptr();endpoint=ptr();collection=ptr()
    try:
        clsid=guid("bcde0395-e52f-467c-8e3d-c4579291692e")
        iid=guid("a95664d2-9614-4f35-a746-de8db63617e6")
        ole.CoCreateInstance.argtypes=[c.POINTER(GUID),ptr,DWORD,c.POINTER(GUID),c.POINTER(ptr)]
        ole.CoCreateInstance.restype=HRESULT
        check(ole.CoCreateInstance(c.byref(clsid),None,1,c.byref(iid),c.byref(enum)))
        # eRender=0, eMultimedia=1; target the normal media endpoint.
        call(enum,4,[c.c_int,c.c_int,c.POINTER(ptr)],0,1,c.byref(device))
        default=endpoint_id(device)
        audio_iid=guid("5cdf2c82-841e-4546-9722-0cf74078229a")
        call(device,3,[c.POINTER(GUID),DWORD,ptr,c.POINTER(ptr)],c.byref(audio_iid),23,None,c.byref(endpoint))
        scalar=c.c_float();muted=BOOL()
        if action=="level":
            call(endpoint,7,[c.c_float,ptr],float(level)/100,None)
        elif action=="mute":
            call(endpoint,14,[BOOL,ptr],bool(level),None)
        call(endpoint,9,[c.POINTER(c.c_float)],c.byref(scalar))
        call(endpoint,15,[c.POINTER(BOOL)],c.byref(muted))
        if not 0 <= scalar.value <= 1:
            raise ValueError("Windows volume level could not be read.")
        devices=[{"id":default,"name":label(device)}]
        try:
            call(enum,3,[c.c_int,DWORD,c.POINTER(ptr)],0,1,c.byref(collection))
            count=c.c_uint()
            call(collection,3,[c.POINTER(c.c_uint)],c.byref(count))
            for i in range(min(count.value,64)):
                obj=ptr()
                try:
                    call(collection,4,[c.c_uint,c.POINTER(ptr)],i,c.byref(obj))
                    key=endpoint_id(obj)
                    if key!=default:
                        devices.append({"id":key,"name":label(obj)})
                finally:release(obj)
        except OSError:
            # Enumeration failure must not invalidate a verified volume reading.
            pass
        return {"backend":"Windows Core Audio","devices":devices,"default":default,
                "level":round(scalar.value*100),"muted":bool(muted.value),
                "switchable":False,"settings":True}
    finally:
        for obj in (collection,endpoint,device,enum):release(obj)
        if own_com:ole.CoUninitialize()


def _audio_backend():
    import os, shutil, subprocess
    if os.name=="nt":
        return "windows",None,_audio_windows()
    for kind,snapshot in (("pactl",_audio_pulse_snapshot),("wpctl",_audio_wire_snapshot)):
        executable=shutil.which(kind)
        if executable:
            try:
                return kind,executable,snapshot(executable)
            except (OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError):
                continue
    raise ValueError("No supported playback endpoint is accessible. Use your OS audio settings.")


def audio_snapshot():
    with _audio_lock:
        return _audio_backend()[2]


def audio_action(action,target=""):
    with _audio_lock:
        return _audio_action_unlocked(action,target)


def _audio_action_unlocked(action,target=""):
    """Apply exactly one explicit action, then verify the resulting OS state."""
    import os
    if action not in ("up","down","mute","output","settings"):
        raise ValueError("Unknown audio action.")
    if action=="settings":
        if os.name!="nt":
            raise ValueError("OS audio settings is a Windows-only action.")
        os.startfile("ms-settings:sound")
        return "Windows Sound Settings requested. Choose the playback output there and refresh."
    kind,exe,before=_audio_backend()
    if action=="output":
        if not before["switchable"] or not isinstance(target,str) or not target.isascii() or not target.isdecimal() or len(target)>10:
            raise ValueError("Choose a supported playback output.")
        chosen=next((x for x in before["devices"] if x["id"]==target),None)
        if chosen is None:raise ValueError("That playback output is no longer available. Refresh.")
        if kind=="pactl":
            _audio_command(exe,"set-default-sink",chosen["native"])
        elif kind=="wpctl":
            _audio_command(exe,"set-default",target)
        after=_audio_pulse_snapshot(exe) if kind=="pactl" else _audio_wire_snapshot(exe)
        if after["default"]!=target:
            raise ValueError("Default playback output could not be verified. Refresh.")
        return "Default playback output: "+chosen["name"]+". Existing applications may keep their previous routing."
    if action=="mute":
        expected=not before["muted"]
        if kind=="windows":
            after=_audio_windows("mute",expected)
        elif kind=="pactl":
            _audio_command(exe,"set-sink-mute","@DEFAULT_SINK@","1" if expected else "0");after=_audio_pulse_snapshot(exe)
        else:
            _audio_command(exe,"set-mute","@DEFAULT_AUDIO_SINK@","1" if expected else "0");after=_audio_wire_snapshot(exe)
        if after["muted"]!=expected or after.get("default")!=before.get("default"):
            raise ValueError("Mute change could not be verified. Refresh.")
        return "Audio muted." if expected else "Audio unmuted."
    if before["level"]>100 and action=="up":
        raise ValueError("Volume is already above 100%; Elysium will not amplify it further.")
    expected=max(0,min(100,before["level"]+(5 if action=="up" else -5)))
    if kind=="windows":after=_audio_windows("level",expected)
    elif kind=="pactl":
        _audio_command(exe,"set-sink-volume","@DEFAULT_SINK@",str(expected)+"%");after=_audio_pulse_snapshot(exe)
    else:
        _audio_command(exe,"set-volume","-l","1.0","@DEFAULT_AUDIO_SINK@",str(expected)+"%");after=_audio_wire_snapshot(exe)
    if abs(after["level"]-expected)>2 or after.get("default")!=before.get("default"):
        raise ValueError("Volume change could not be verified. Refresh.")
    return "System volume: "+str(after["level"])+"%."


def audio_panel(nonce="",snapshot=None,phone=False,path="",message=""):
    """Render only in the existing protected HTTP pages, never expose CORS."""
    import html, subprocess
    esc=html.escape
    dest=esc(path+"/command" if phone else "/audio-action",quote=True)
    token="" if phone else '<input type="hidden" name="token" value="'+esc(nonce,quote=True)+'">'
    action_prefix="audio-" if phone else ""
    def form(action,text):
        return f'<form method="post" action="{dest}">{token}<button name="action" value="{action_prefix+action}">{esc(text)}</button></form>'
    refresh=form("refresh","Refresh audio") if phone else '<p><a href="/couch">Refresh audio</a></p>'
    report='<p role="status">'+esc(message)+'</p>' if message else ""
    try:
        if phone and snapshot is None:
            return '<section><h2>System audio</h2>'+report+'<p>Read the current computer audio settings.</p>'+refresh+'</section>'
        state=audio_snapshot() if snapshot is None else snapshot
        if "error" in state:raise ValueError(state["error"])
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as err:
        return '<section><h2>System audio</h2>'+report+'<p>Unavailable: '+esc(str(err))+'</p>'+refresh+'</section>'
    devices=state["devices"];current=next((d["name"] for d in devices if d["id"]==state["default"]),"Default playback output")
    out='<section><h2>System audio</h2>'+report+'<p><strong>'+esc(str(state["level"]))+'%</strong> · '+("Muted" if state["muted"] else "Unmuted")+' · '+esc(current)+'</p>'
    out+='<div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px">'+form("down","Volume −")+form("up","Volume +")+form("mute","Unmute" if state["muted"] else "Mute")+'</div>'
    if state["switchable"]:
        opts="".join(f'<option value="{esc(d["id"],quote=True)}"'+(" selected" if d["id"]==state["default"] else "")+'>'+esc(d["name"])+'</option>' for d in devices)
        out+=f'<form method="post" action="{dest}">{token}<input type="hidden" name="action" value="{action_prefix}output"><label>Playback output <select name="target">{opts}</select></label><button>Set default output</button></form>'
    elif state["settings"]:
        out+='<p>Detected outputs: '+esc(", ".join(d["name"] for d in devices))+".</p>"
        out+=form("settings","Choose output in Windows Sound Settings") if not phone else '<p>Choose the output on your TV in Windows Sound Settings.</p>'
    out+='<p>Controls apply to the computer’s system media output, not the TV amplifier or individual streaming volume. '+'System decides whether existing streams move. Refresh for a new reading.</p></section>'
    return out.replace('</section>',refresh+'</section>')

# Optional Home Assistant local-only lighting webhook integration. Webhook
# credentials stay in native app state; only a scoped random launch capability
# is visible to the local launcher. No cloud access, discovery or shell.
LIGHTING_SCENES={"movie":"Movie Night","game":"Game Night","work":"Work Mode"}

def lighting_url(raw):
    from ipaddress import IPv4Address,IPv4Network
    from urllib.parse import urlsplit
    u=urlsplit(raw)
    try: host=IPv4Address(u.hostname or "");port=u.port
    except ValueError:raise ValueError("Use your Home Assistant private LAN IPv4 address and port.") from None
    if not any(host in IPv4Network(net) for net in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):
        raise ValueError("Use a private LAN IPv4 address.")
    if u.scheme not in ("http","https") or u.username or u.password or u.query or u.fragment or not re.fullmatch(r"/api/webhook/[A-Za-z0-9_-]{24,160}",u.path):
        raise ValueError("Use a local Home Assistant webhook URL with a unique secret ID of at least 24 characters.")
    return u.geturl()

def lighting_read(install):
    from elysium_update import regular
    p=install.state/"lighting-scenes.json"
    if not p.exists() and not p.is_symlink():return {}
    p=regular(p)
    if p.stat().st_size>8192:raise ValueError("Lighting configuration is invalid.")
    raw=json.loads(p.read_text())
    if not isinstance(raw,dict) or set(raw)-set(LIGHTING_SCENES):raise ValueError("Lighting configuration is invalid.")
    for key,value in raw.items():
        if not isinstance(value,dict) or set(value)!={"url","cap"} or not re.fullmatch(r"[a-f0-9]{64}",value["cap"]):raise ValueError("Lighting configuration is invalid.")
        lighting_url(value["url"])
    return raw

def lighting_publish(install,raw):
    from elysium_update import atomic,regular
    # Only this purpose-specific capability (never the webhook URL or HA
    # credential) is available to the installed file: launcher.
    p=install.app/"lighting-scene-state.js"
    if p.exists() or p.is_symlink():regular(p)
    atomic(p,("window.ElysiumLightingScenes="+json.dumps({k:v["cap"] for k,v in raw.items()})+";\n").encode())

def lighting_configure(install,scene,raw=None):
    from elysium_update import atomic,regular
    from secrets import token_hex
    if scene not in LIGHTING_SCENES:raise ValueError("Unknown Elysium scene.")
    config=lighting_read(install)
    if raw is None:config.pop(scene,None)
    else:config[scene]={"url":lighting_url(raw),"cap":token_hex(32)}
    path=install.state/"lighting-scenes.json"
    if path.exists() or path.is_symlink():regular(path)
    atomic(path,json.dumps(config).encode())
    lighting_publish(install,config)
    return "Lighting mapping removed." if raw is None else "Lighting mapping saved. Reload Elysium to enable the scene."

def lighting_trigger(install,scene,cap):
    from secrets import compare_digest
    from urllib.request import Request,HTTPRedirectHandler,ProxyHandler,build_opener
    if scene not in LIGHTING_SCENES or not isinstance(cap,str) or not re.fullmatch(r"[a-f0-9]{64}",cap):raise ValueError("Invalid lighting request.")
    config=lighting_read(install);record=config.get(scene)
    if not record or not compare_digest(cap,record["cap"]):raise ValueError("Lighting mapping not authorized.")
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):raise ValueError("Lighting webhook redirect refused.")
    try:
        opener=build_opener(ProxyHandler({}),NoRedirect())
        with opener.open(Request(lighting_url(record["url"]),data=b"{}",headers={"Content-Type":"application/json"},method="POST"),timeout=4) as response:
            if not 200<=response.status<300:raise ValueError("Lighting request not accepted.")
    except (OSError,ValueError):
        # Do not disclose the credential-bearing URL, response body, or error.
        raise ValueError("Home Assistant lighting request did not complete.") from None
    return "Home Assistant accepted the lighting request; actual lamp state is not verified."

def lighting_page(install,nonce):
    raw=lighting_read(install)
    body='<p>Optional Home Assistant lighting. Create a separate <a href="https://www.home-assistant.io/triggers/webhook/" target="_blank" rel="noreferrer">local-only POST webhook</a> automation for each lighting scene. Use a private LAN IPv4 URL and a unique secret ID; use HTTPS where configured. Only use these for lighting, never locks, garage doors or other safety-sensitive devices.</p><p>Saving does not activate a scene. Once mapped, Elysium sends the lighting request when you manually run that scene. Brave may ask to open the registered Helper link. Keep the webhook URL secret.</p>'
    for key,label in LIGHTING_SCENES.items():
        hidden=f'<input type="hidden" name="token" value="{nonce}"><input type="hidden" name="scene" value="{key}">'
        body+=f'<section><h2>{label}</h2><p>{"Mapped" if key in raw else "Not connected"}</p><form action="/lighting-save" method="post">{hidden}<label>Home Assistant webhook URL <input name="url" type="password" maxlength="300" required autocomplete="new-password"></label><label><input type="checkbox" name="consent" value="yes" required> This is a local-only lighting automation.</label><button>Save lighting mapping</button></form>'
        if key in raw:
            body+=f'<form action="/lighting-test" method="post">{hidden}<button>Test lighting now</button></form><form action="/lighting-remove" method="post">{hidden}<button>Remove mapping</button></form>'
        body+='</section>'
    return body

def lighting_protocol_request(root,channel,uri):
    from elysium_update import Install,atomic,regular
    prefix=helper_protocol_scheme(channel)+"://scene/"
    if not uri.startswith(prefix):return False
    m=re.fullmatch(re.escape(prefix)+r"(movie|game|work)/([a-f0-9]{64})/?",uri)
    if not m:raise ValueError("Invalid lighting link.")
    install=Install(root,channel)
    # Failed authorization never calls a device nor changes the status file.
    raw=lighting_read(install);scene,cap=m.groups()
    from secrets import compare_digest
    if scene not in raw or not compare_digest(raw[scene]["cap"],cap):raise ValueError("Lighting mapping not authorized.")
    try:message=lighting_trigger(install,scene,cap)
    except ValueError:message="Lighting request failed. Check the Home Assistant mapping."
    status=install.app/"lighting-scene-status.js"
    if status.exists() or status.is_symlink():regular(status)
    atomic(status,("window.ElysiumLightingStatus="+json.dumps({"scene":scene,"message":message})+";\n").encode())
    return True


# User-selected, personal-use animation library. No third-party media is
# distributed in the application/update or requested until a user chooses it.
IDLE_LOOP_SOURCES={
 "zelda-master":("Zelda · Master Sword forest","zelda","legend-of-zelda-master-sword-forest-magic-animated-pc-wallpaper"),
 "zelda-horse":("Zelda · Riding at sunset","zelda","link-legend-of-zelda-riding-horse-sunset-live-pc-wallpaper"),
 "totoro-stars":("Ghibli · Totoro under the stars","ghibli","cute-totoro-in-space-stars-anime-animated-desktop-wallpaper"),
 "totoro-pixel":("Ghibli · Totoro pixel landscape","ghibli","my-neighbor-totoro-pixel-art-animated-desktop-wallpaper"),
 "ghibli-noface":("Ghibli · No-Face night forest","ghibli","studio-ghibli-noface-night-forest-animated-desktop-wallpaper"),
 "pokemon-gengar":("Pokémon · Sleeping Gengar","pokemon","gengar-pokemon-sleeping-night-animated-desktop-wallpaper"),
 "pokemon-mimikyu":("Pokémon · Mimikyu moonlight","pokemon","mimikyu-pokemon-night-sky-crescent-moon-animated-desktop-wallpaper"),
 "pokemon-pokopia":("Pokémon · Floating island waterfall","pokemon","pokemon-pokopia-mosslax-floating-island-waterfall-live-wallpaper"),
 "minecraft-rain":("Minecraft · Rainy forest window","minecraft","minecraft-rainy-window-forest-view-live-desktop-wallpaper"),
 "hollow-knight":("Hollow Knight · Blue forest cave","zelda","hollow-knight-the-knight-blue-forest-cave-live-desktop-wallpaper"),
 "cyberpunk-neon":("Cyberpunk · Rainy neon city","cyber","cyberpunk-rainy-city-neon-signs-animated-desktop-wallpaper"),
 "cyberpunk-oni":("Cyberpunk · Oni mask","cyber","cyberpunk-oni-mask-swords-animated-desktop-wallpaper"),
}
IDLE_LOOP_MANUAL={
 "castlevania-castle":("Castlevania · Moonlit castle","castlevania","https://www.desktophut.com/PC-Castlevania-Castle-Live-Wallpaper-Free"),
 "metroid-space":("Metroid · Space collection","metroid","https://ko-fi.com/s/e731a0042a"),
 "skyrim-whiterun":("Skyrim · Whiterun","skyrim","https://www.desktophut.com/Skyrim-Whiterun-Live-Wallpaper-Free"),
 "silent-hill":("Silent Hill · Foggy town","silent","https://www.desktophut.com/Silent-Hill-Live-Wallpaper"),
 "cult-lamb":("Cult of the Lamb · Artist GIF","castlevania","https://www.newgrounds.com/art/view/cryptidodo/cult-of-the-lamb-gif"),
 "ghibli-train":("Ghibli · Spirited Away train (artist pack)","ghibli","https://ko-fi.com/s/5b6d5672fa"),
}
IDLE_LOOP_LIMIT=32*1024*1024
IDLE_LOOP_TOTAL=256*1024*1024

def idle_loop_catalog():
    return {**{k:(title,palette,"https://sweezy-wallpapers.com/wallpapers/"+slug,True) for k,(title,palette,slug) in IDLE_LOOP_SOURCES.items()},
            **{k:(title,palette,url,False) for k,(title,palette,url) in IDLE_LOOP_MANUAL.items()}}

def idle_loop_dir(install,create=False):
    from elysium_update import Install
    folder=install.app/"idle-loops"
    if create:folder.mkdir(exist_ok=True)
    if not folder.exists() and not folder.is_symlink():return None
    return Install.directory(folder)

def idle_loop_index(install):
    from elysium_update import regular
    folder=idle_loop_dir(install)
    if folder is None:return {}
    p=folder/"index.json"
    if not p.exists() and not p.is_symlink():return {}
    if regular(p).stat().st_size>4096:raise ValueError("Idle library index too large.")
    raw=json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(raw,dict) or any(k not in idle_loop_catalog() or v not in ("gif","mp4") for k,v in raw.items()):raise ValueError("Invalid idle library index.")
    return {k:v for k,v in raw.items() if (folder/(k+"."+v)).exists() and not (folder/(k+"."+v)).is_symlink()}

def idle_loop_validate(data,kind):
    if not data or len(data)>IDLE_LOOP_LIMIT:raise ValueError("Animation must be at most 32 MiB.")
    if kind=="gif":
        if data[:6] not in (b"GIF87a",b"GIF89a") or len(data)<14:raise ValueError("Not a GIF animation.")
        w,h=struct.unpack("<HH",data[6:10])
        if not 1<=w<=3840 or not 1<=h<=2160:raise ValueError("GIF exceeds 4K display dimensions.")
    elif kind=="mp4":
        if len(data)<24 or data[4:8]!=b"ftyp":raise ValueError("Not an MP4 file.")
    else:raise ValueError("Unsupported animation format.")

def idle_loop_save(install,scene,kind,data):
    from elysium_update import atomic,regular
    if scene not in idle_loop_catalog():raise ValueError("Unknown idle animation.")
    idle_loop_validate(data,kind)
    folder=idle_loop_dir(install,True);index=idle_loop_index(install);p=folder/(scene+"."+kind)
    total=0
    for k,v in index.items():
        if k!=scene:total+=regular(folder/(k+"."+v)).stat().st_size
    if total+len(data)>IDLE_LOOP_TOTAL:raise ValueError("Idle library is full. Remove a cached animation first.")
    if p.exists() or p.is_symlink():regular(p)
    atomic(p,data)
    old=index.get(scene);index[scene]=kind
    atomic(folder/"index.json",json.dumps(index).encode())
    atomic(folder/"index.js",("window.ElysiumIdleLoopIndex="+json.dumps(index)+";\n").encode())
    if old and old!=kind:
        previous=folder/(scene+"."+old)
        if previous.exists() and not previous.is_symlink():regular(previous).unlink()
    return "Saved "+idle_loop_catalog()[scene][0]+" locally. Go back to Elysium and preview that idle scene."

def idle_loop_download(install,scene,kind):
    from urllib.request import Request,HTTPRedirectHandler,build_opener,ProxyHandler
    from urllib.parse import urlsplit
    if scene in IDLE_LOOP_MANUAL:raise ValueError("This source requires downloading from the linked page, then Import local animation.")
    if scene not in IDLE_LOOP_SOURCES or kind not in ("gif","mp4"):raise ValueError("Unknown source or format.")
    if idle_loop_index(install).get(scene)==kind:return "This animation is already installed."
    url=idle_loop_catalog()[scene][2]+"/downloads/"+("gif_1k" if kind=="gif" else "video_1k")
    hosts={"sweezy-wallpapers.com","sweezy-wallpapers.5cf9aed3fa2eaca0030d93da0ae93649.r2.cloudflarestorage.com"}
    class IdleRedirect(HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            u=urlsplit(newurl)
            if u.scheme!="https" or u.hostname not in hosts or u.port not in (None,443) or u.username or u.password:raise ValueError("Unexpected wallpaper download host.")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    mime="image/gif" if kind=="gif" else "video/mp4"
    with build_opener(IdleRedirect()).open(Request(url,headers={"User-Agent":"Elysium-Idle-Library","Accept":mime}),timeout=15) as response:
        content_type=response.headers.get("Content-Type","").split(";")[0].strip().lower()
        if content_type not in (mime,"application/octet-stream"):raise ValueError("Source did not return animation media.")
        length=response.headers.get("Content-Length")
        if length and int(length)>IDLE_LOOP_LIMIT:raise ValueError("This file exceeds 32 MiB; choose efficient MP4 or import a smaller loop.")
        data=response.read(IDLE_LOOP_LIMIT+1)
    return idle_loop_save(install,scene,kind,data)

def idle_loop_import(install,scene,raw):
    from elysium_update import library_local,regular
    if not raw or len(raw)>1024 or any(c in raw for c in "\x00\r\n"):raise ValueError("Choose one local downloaded GIF or MP4.")
    p=Path(raw).expanduser()
    if not library_local(p) or p.suffix.lower() not in (".gif",".mp4") or not p.is_file():raise ValueError("Choose one ordinary local GIF or MP4 file.")
    if regular(p).stat().st_size>IDLE_LOOP_LIMIT:raise ValueError("File exceeds 32 MiB.")
    with p.open("rb") as f:data=f.read(IDLE_LOOP_LIMIT+1)
    return idle_loop_save(install,scene,p.suffix.lower()[1:],data)

def idle_loop_remove(install,scene):
    from elysium_update import atomic,regular
    if scene not in idle_loop_catalog():raise ValueError("Unknown idle animation.")
    index=idle_loop_index(install);kind=index.pop(scene,None)
    if kind:
        directory=idle_loop_dir(install)
        atomic(directory/"index.json",json.dumps(index).encode())
        atomic(directory/"index.js",("window.ElysiumIdleLoopIndex="+json.dumps(index)+";\n").encode())
        regular(directory/(scene+"."+kind)).unlink()
    return "Cached animation removed; the offline scene remains available."

def idle_loop_page(install,nonce,selected=""):
    catalog=idle_loop_catalog();index=idle_loop_index(install)
    selected=selected if selected in catalog else next(iter(catalog))
    options="".join(f'<option value="{key}"{" selected" if key==selected else ""}>{html.escape(row[0])}{" · installed" if key in index else ""}</option>' for key,row in catalog.items())
    token=f'<input type="hidden" name="token" value="{nonce}">'
    select=f'<label>Franchise loop <select name="scene">{options}</select></label>'
    consent='<label><input type="checkbox" name="personal" value="yes" required> I am downloading this wallpaper for my own personal, non-commercial device only.</label>'
    body='<p>Source animations are downloaded individually for use on this personal device. No media is bundled or downloaded in the background. The efficient 1080p MP4 version generally uses less bandwidth and decoding work; GIF remains available where supported. For entries marked download from source, use the linked page and import the file. Each cached file is limited to 32 MiB.</p>'
    body+='<p><a href="https://sweezy-wallpapers.com/terms" target="_blank" rel="noreferrer">Source terms</a>. Original authors retain their rights; do not redistribute these files.</p>'
    body+=f'<form method="post" action="/idle-download">{token}{select}<label>Format <select name="format"><option value="gif">Original GIF (1080p)</option><option value="mp4">Efficient MP4 (1080p)</option></select></label>{consent}<button>Download selected loop</button></form>'
    body+=f'<form method="post" action="/idle-import">{token}{select}<label>Downloaded local GIF or MP4 <input name="file" maxlength="1024" required placeholder="Absolute local file path"></label>{consent}<button>Import local animation</button></form>'
    body+=f'<form method="post" action="/idle-remove">{token}{select}<button>Remove selected cached loop</button></form>'
    body+='<h2>Sources and available animations</h2><ul>'
    for key,(title,_,url,direct) in catalog.items():
        body+=f'<li><a href="{html.escape(url,quote=True)}" target="_blank" rel="noreferrer">{html.escape(title)}</a> · {"GIF / MP4 direct download" if direct else "Download from source and import"}{" · installed "+index[key].upper() if key in index else ""}</li>'
    return body+'</ul>'


if __name__=="__main__":
    main()
