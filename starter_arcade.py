"""Install a fixed, licensed starter library. Never fetch platform BIOS or commercial ROM sets."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
import zipfile

from elysium_update import Install, fetch

GEN = "https://github.com/monteslu/retro-homebrew-games"
GEN_GAMES = {"battle-4tris.bin": "Battle 4Tris", "breakout.bin": "Breakout", "pong.bin": "Pong",
             "snake.bin": "Snake Arena", "space-shooter.bin": "Space Shooter", "tank-battle.bin": "Tank Battle"}
GEN_URL = GEN + "/releases/download/build-26/free-retro-games.zip"
GEN_HASH = "fa7c3af325986aec5cad557a3f1ae4f493ce1c0f5c779dffbc1a814c2e88e293"
GAMES = (
    ("NES", "Codemaster", "nes", 24592, "ca5c79562c8b87eea91c4c79d668fceb812ab8c7f1c1f1e79ac890341977a03d",
     "https://raw.githubusercontent.com/DanielVukelich/Codemaster-NES-homebrew/db5405b2860af7f6238dca13f398c505f4a4529d/Game/ROM/CodeMaster_Main.nes",
     "https://github.com/DanielVukelich/Codemaster-NES-homebrew/tree/db5405b2860af7f6238dca13f398c505f4a4529d", "GPL-3.0"),
    ("Game Boy Color", "uCity", "gbc", 131072, "9422ee2ca7b7ea1d46b58b2a429fff3f354dfd3e732dee1e7ae6220f148ce6e0",
     "https://github.com/AntonioND/ucity/releases/download/v1.3/ucity.gbc",
     "https://github.com/AntonioND/ucity/tree/v1.3", "GPL-3.0-or-later; art and music CC BY-SA 4.0; see project notices"),
    ("Game Boy Advance", "Solar Guard", "gba", 4272776, "cfd07990e0fa05611fb36b3230d68cea4b65ae11482e822b5b6f97a32a8b88b0",
     "https://github.com/Deft-Spade/Solar-Guard/releases/download/GBA-JAM-2021/Solar_Guard_GBA_JAM_2021.gba",
     "https://github.com/Deft-Spade/Solar-Guard/tree/GBA-JAM-2021", "GPL-3.0 for code and original assets; see project readme for third-party art licenses"),
)
SYSTEMS = {
    "NES": ("Nintendo - Nintendo Entertainment System", "FCEUmm"),
    "Game Boy Color": ("Nintendo - Game Boy Color", "Gambatte"),
    "Game Boy Advance": ("Nintendo - Game Boy Advance", "mGBA"),
    "Mega Drive": ("Sega - Mega Drive - Genesis", "Genesis Plus GX"),
}

def pack_folder():
    return Path.home() / "Games" / "Elysium Starter Arcade"

def verified(url, size, digest):
    u = urlsplit(url)
    if u.scheme != "https" or u.netloc not in {"github.com", "raw.githubusercontent.com"}:
        raise ValueError("Unrecognized source for this ROM.")
    result = fetch(url, size)
    if len(result) != size or sha256(result).hexdigest() != digest:
        raise ValueError("A ROM did not match its verified release. No pack installed.")
    return result

def plan():
    for system, name, ext, *_ in GAMES:
        yield system, name, ext
    for name in GEN_GAMES.values():
        yield "Mega Drive", name, "md"

def setup(report):
    target = pack_folder()
    target.parent.mkdir(exist_ok=True)
    Install.directory(target.parent)
    if target.exists() or target.is_symlink():
        Install.directory(target)
        if all((target / system / (name + "." + ext)).is_file() for system, name, ext in plan()):
            report(f"Starter Arcade is already installed: {target}")
            return
        raise ValueError(f"That game folder already exists and was not changed: {target}")

    with tempfile.TemporaryDirectory(prefix=".elysium-arcade-",dir=target.parent) as temp:
        staging = Path(temp) / "Starter Arcade"
        staging.mkdir()
        credits = ["Elysium Starter Arcade", "", "The games are downloaded directly from their creators.",
                   "Original releases and license details:", ""]
        items = []
        for system in SYSTEMS:
            (staging / system).mkdir()

        def put(system, name, ext, data):
            relative = Path(system) / (name + "." + ext)
            (staging / relative).write_bytes(data)
            items.append({"path": str(target / relative), "label": name, "core_path": "DETECT",
                          "core_name": "DETECT", "crc32": "DETECT", "db_name": SYSTEMS[system][0]+".lpl"})

        for system, name, ext, size, digest, url, project, license in GAMES:
            report(f"Downloading {name} ({system})…")
            put(system,name,ext,verified(url,size,digest))
            credits += [f"{name} [{license}]", project, url, ""]
        report("Downloading the six Mega Drive homebrew games…")
        with zipfile.ZipFile(io.BytesIO(verified(GEN_URL,211166,GEN_HASH))) as pack:
            infos = pack.infolist()
            if len(infos) != len(GEN_GAMES) or {i.filename for i in infos} != GEN_GAMES.keys() or any(i.file_size != 131072 for i in infos):
                raise ValueError("The Mega Drive archive does not have the expected game files.")
            for entry, name in GEN_GAMES.items():
                put("Mega Drive",name,"md",pack.read(entry))
        credits += ["Mega Drive games [MIT, see upstream license and source]", GEN + "/tree/build-26", GEN_URL, "",
                    "RetroArch: choose Load Content and browse to the relevant system folder.",
                    "Optional: copy Elysium Starter Arcade.lpl into RetroArch’s configured Playlists directory.",
                    "The suggested cores are:"] + [f"{s}: {v[1]}" for s,v in SYSTEMS.items()]
        (staging / "START HERE.txt").write_text("\n".join(credits)+"\n",encoding="utf-8")
        (staging / "Elysium Starter Arcade.lpl").write_text(json.dumps(
            {"version":"1.5", "default_core_path":"DETECT", "default_core_name":"DETECT", "items":items},
            indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        if target.exists() or target.is_symlink():
            raise ValueError("A game folder appeared while downloading. Nothing overwritten.")
        staging.rename(target)
    report(f"Starter Arcade installed: 9 games across 4 systems in {target}. No BIOS files were needed or downloaded.")

def open_folder():
    target = Install.directory(pack_folder())
    if os.name == "nt":
        os.startfile(str(target))
    elif sys.platform.startswith("linux"):
        xdg = shutil.which("xdg-open")
        if xdg is None:
            raise ValueError(f"Open this folder in your file manager: {target}")
        subprocess.Popen([xdg,str(target)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL)
