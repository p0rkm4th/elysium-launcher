"""Optional local play shortcuts for Windows. No administrator rights needed."""
import argparse
import ctypes
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys

CLIENTS = {
    "ps5": "chiaki-ng", "steam": "Steam Link", "moon": "Moonlight",
    "retro": "RetroArch", "dolphin": "Dolphin", "ps2": "PCSX2",
    "psp": "PPSSPP", "flashpoint": "Flashpoint Infinity",
}
SCHEMES = {"elysium": set(CLIENTS) - {"flashpoint"}, "elysium-flashpoint": {"flashpoint"}}
CONFIG = r"Software\ElysiumLauncher\Clients"
CLASSES = "Software\\Classes\\"
OWNER = "Elysium Launcher: Windows client links"

def route(uri):
    """An exact URI can only select a saved, fixed slot; no URL options survive."""
    for key in CLIENTS:
        base = "elysium-flashpoint://play" if key == "flashpoint" else "elysium://" + key
        if uri == base or uri == base + "/":
            return key
    return None

def local_path(raw):
    p = PureWindowsPath(raw)
    return (p.is_absolute() and re.fullmatch(r"[A-Za-z]:",p.drive)
            and not re.search(r'[\x00-\x1f:"<>|?*]',str(p)[2:])
            and all(x not in (".","..") for x in p.parts[1:]))

def selected_exe(path):
    picked = Path(path).expanduser()
    if not local_path(str(picked)) or picked.suffix.lower() != ".exe":
        raise ValueError("Choose an installed .exe using its full local drive path.")
    picked = picked.resolve(strict=True)
    if not picked.is_file() or not local_path(str(picked)) or picked.suffix.lower() != ".exe":
        raise ValueError("The selected executable is not a local file.")
    return picked

def registry():
    if sys.platform != "win32":
        raise ValueError("This helper is for Windows. On Linux use install.py --clients.")
    import winreg
    return winreg

def value(reg, root, key, name=""):
    try:
        with reg.OpenKey(root,key) as h:
            return reg.QueryValueEx(h,name)[0]
    except FileNotFoundError:
        return None

def exists(reg, root, key):
    try:
        with reg.OpenKey(root,key):
            return True
    except FileNotFoundError:
        return False

def put(reg, key, name, data):
    with reg.CreateKey(reg.HKEY_CURRENT_USER,key) as h:
        reg.SetValueEx(h,name,0,reg.REG_SZ,data)

def command():
    script = Path(__file__).resolve()
    py = Path(sys.executable).resolve()
    pyw = py.with_name("pythonw.exe")
    if pyw.is_file():
        py = pyw
    for path in (script,py):
        if not local_path(str(path)) or "%" in str(path):
            raise ValueError("Move Elysium to a regular local path without % in its name.")
    return f'"{py}" -I -B "{script}" dispatch "%1"'

def scheme_for(slot):
    return "elysium-flashpoint" if slot == "flashpoint" else "elysium"

def command_key(base):
    return base+r"\shell\open\command"

def remove_key(reg, base):
    for suffix in (r"\shell\open\command",r"\shell\open",r"\shell",""):
        try:
            reg.DeleteKey(reg.HKEY_CURRENT_USER,base+suffix)
        except FileNotFoundError:
            pass

def register(reg, scheme):
    key = CLASSES+scheme
    current, merged = reg.HKEY_CURRENT_USER,reg.HKEY_CLASSES_ROOT
    expected = command()
    present = exists(reg, current, key)
    if present:
        if (value(reg,current,key,"ElysiumOwner") != OWNER
                or value(reg,current,command_key(key)) != expected):
            raise ValueError(f"{scheme}: a different handler or another Elysium folder already owns this link.")
        return
    if exists(reg,merged,scheme):
        raise ValueError(f"{scheme}: a different handler already owns this link.")
    try:
        put(reg,key,"ElysiumOwner",OWNER)
        put(reg,key,"","URL:Elysium "+scheme)
        put(reg,key,"URL Protocol","")
        put(reg,command_key(key),"",expected)
        if value(reg,current,command_key(key)) != expected:
            raise RuntimeError("Windows did not retain the handler.")
    except Exception:
        remove_key(reg,key)
        raise

def configure(reg, slot, raw):
    path = selected_exe(raw)
    register(reg,scheme_for(slot))
    put(reg,CONFIG,slot,str(path))
    print(f"{CLIENTS[slot]}: {path}")

def remove(reg, slot):
    scheme=scheme_for(slot)
    key=CLASSES+scheme
    current=reg.HKEY_CURRENT_USER
    owned=(value(reg,current,key,"ElysiumOwner")==OWNER
           and value(reg,current,command_key(key))==command())
    if not owned:
        raise ValueError("This folder does not own the shortcut. No changes made.")
    try:
        with reg.OpenKey(current,CONFIG,0,reg.KEY_SET_VALUE) as h:
            reg.DeleteValue(h,slot)
    except FileNotFoundError:
        pass
    if not any(value(reg,current,CONFIG,k) for k in SCHEMES[scheme]):
        remove_key(reg,key)
    print(f"Removed {CLIENTS[slot]} shortcut.")

def dispatch(reg, raw):
    slot=route(raw)
    if slot is None:
        return 2
    path=value(reg,reg.HKEY_CURRENT_USER,CONFIG,slot)
    if not path:
        raise ValueError(f"Set up {CLIENTS[slot]} using the Windows instructions first.")
    exe=selected_exe(path)
    subprocess.Popen([str(exe)],cwd=exe.parent,shell=False)
    return 0

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    cfg=sub.add_parser("configure");cfg.add_argument("slot",choices=CLIENTS);cfg.add_argument("exe")
    rm=sub.add_parser("remove");rm.add_argument("slot",choices=CLIENTS)
    sub.add_parser("list")
    launch=sub.add_parser("dispatch",help=argparse.SUPPRESS);launch.add_argument("url")
    x=parser.parse_args()
    try:
        reg=registry()
        if x.action=="dispatch":
            return dispatch(reg,x.url)
        if x.action=="configure":
            configure(reg,x.slot,x.exe)
        elif x.action=="remove":
            remove(reg,x.slot)
        else:
            for k,label in CLIENTS.items():
                print(f"{k:11} {label:20} {value(reg,reg.HKEY_CURRENT_USER,CONFIG,k) or 'not set'}")
        return 0
    except (OSError, ValueError, RuntimeError) as e:
        if x.action=="dispatch" and sys.platform=="win32" and sys.stderr is None:
            ctypes.windll.user32.MessageBoxW(0,str(e),"Elysium",0x30)
        else:
            print(f"Elysium: {e}",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
