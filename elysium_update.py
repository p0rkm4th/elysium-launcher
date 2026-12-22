"""Elysium's opt-in, local updater. No elevated rights or browser profile access."""
import argparse
import hashlib
import html
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from secrets import token_urlsafe, compare_digest
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

REPO = "p0rkm4th/elysium-launcher"
BASE_VERSION = 34
PORTS = {"public": 17660, "private": 17661}
LIMIT = 20 * 1024 * 1024
SHARED = frozenset(("fit26.js", "glance-palette.js", "rom-search.js", "icons/brands/flashpoint.svg",
    "Results/helper.js", "Results/history-core.js", "Results/history-page.js",
    "Results/history-view.js", "Results/history.css", "Results/history.html",
    "Results/launcher-history.js", "Results/netflix-history.js", "Results/rom-search.js",
    "Results/youtube-history.js"))
FILES = {
    "private": SHARED,
    "public": SHARED | frozenset(("Elysium.html", "glass26.css", "launcher.css", "launcher.js",
        "party27.js", "play-search-ui.js", "profiles.js",
        "Results/results.js", "Results/start.css", "Results/manifest.json")),
}
ASSETS = {k: "elysium-" + ("private-compatible" if k == "private" else k) + "-update.zip" for k in FILES}
# Native updates use separate assets so v34 can continue consuming its browser-only ZIP.
NATIVE_FILES = frozenset("launcher/" + n for n in ("desktop_tools.py","start_launcher.py","elysium_update.py",
    "open-elysium-linux.sh","play_setup.py","starter_arcade.py"))
FULL_ASSETS = {channel:name.replace("-update.zip","-full-update.zip") for channel,name in ASSETS.items()}



class Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        if u.scheme != "https" or u.netloc not in ("github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"):
            raise ValueError("Unexpected download host.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit):
    req = Request(url, headers={"User-Agent": "Elysium-Desktop-Updater"})
    with build_opener(Redirects()).open(req, timeout=12) as response:
        result = response.read(limit + 1)
    if len(result) > limit:
        raise ValueError("Download is larger than the allowed size.")
    return result


def latest(channel):
    release = json.loads(fetch("https://api.github.com/repos/" + REPO + "/releases/latest", 1024 * 1024))
    tag = release.get("tag_name", "")
    if not re.fullmatch(r"v[1-9][0-9]{0,5}", tag) or release.get("draft") or release.get("prerelease"):
        raise ValueError("No stable Elysium release was found.")
    assets=[a for a in release.get("assets", []) if a.get("state")=="uploaded"]
    asset_name=FULL_ASSETS[channel] if any(a.get("name")==FULL_ASSETS[channel] for a in assets) else ASSETS[channel]
    matches=[a for a in assets if a.get("name")==asset_name]
    if len(matches) != 1:
        return int(tag[1:]), None
    asset = matches[0]
    url = f"https://github.com/{REPO}/releases/download/{tag}/{asset_name}"
    digest = asset.get("digest") or ""
    size = asset.get("size")
    if asset.get("browser_download_url") != url or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest) or type(size) is not int or not 0 < size <= LIMIT:
        raise ValueError("The release asset is missing trusted download metadata.")
    return int(tag[1:]), (url, digest[7:], size)


TEST_BRANCH="v40-testing"

def latest_test(channel):
    """Read a numbered test manifest and assets from one immutable Git commit."""
    commit=json.loads(fetch("https://api.github.com/repos/"+REPO+"/commits/"+TEST_BRANCH,1024*1024))
    sha=commit.get("sha","")
    if not re.fullmatch(r"[a-f0-9]{40}",sha):raise ValueError("Invalid testing branch commit.")
    base="https://raw.githubusercontent.com/"+REPO+"/"+sha+"/test-updates/"
    manifest=json.loads(fetch(base+"manifest.json",64*1024))
    revision=manifest.get("revision")
    if manifest.get("version")!=40 or type(revision) is not int or not 1<=revision<=999999:
        raise ValueError("Invalid v40 test manifest.")
    name=FULL_ASSETS[channel];entry=manifest.get("files",{}).get(name,{})
    digest,size=entry.get("sha256"),entry.get("size")
    if not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest) or type(size) is not int or not 0<size<=LIMIT:
        raise ValueError("No verified compatible test package.")
    return revision,(base+name,digest,size)


def payload(data, channel, version):
    if len(data) > LIMIT:
        raise ValueError("Update archive is too large.")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)) or "update.json" not in names or len(names) < 2:
            raise ValueError("Invalid update archive.")
        if set(names) - (FILES[channel] | NATIVE_FILES | {"update.json"}):
            raise ValueError("Archive contains files outside the updater's allowlist.")
        if sum(i.file_size for i in infos) > LIMIT or any(stat.S_IFMT(i.external_attr >> 16) not in (0, stat.S_IFREG) for i in infos):
            raise ValueError("Invalid update archive entries.")
        if json.loads(archive.read("update.json")) != {"version": version, "channel": channel}:
            raise ValueError("The update does not match this edition or release.")
        return {n: archive.read(n) for n in names if n != "update.json"}


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular app file: " + path.name)
    return path


# The legacy personal bundle omitted this manifest-referenced stylesheet.
# Use the exact public stylesheet; do not replace any existing extension files.
EXTENSION_START_CSS = b"/* Hide only after the Elysium overlay is ready. Never mask a consent page or challenge. */\nhtml.etv-ready:not(.etv-original) body>:not(#elysium-results-host){visibility:hidden}\n"

def extension_status(install):
    folder=Install.directory(install.app/"Results")
    manifest=json.loads(regular(folder/"manifest.json").read_text(encoding="utf-8"))
    refs=set()
    for script in manifest.get("content_scripts",[]):
        refs.update(script.get("js",[]))
        refs.update(script.get("css",[]))
    refs.update(x for x in (manifest.get("background",{}).get("service_worker"),manifest.get("action",{}).get("default_popup")) if x)
    missing=[]
    for name in sorted(refs):
        if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9_.-]+",name) or name in (".",".."):
            raise ValueError("Unexpected extension asset path.")
        target=folder/name
        if not target.exists() and not target.is_symlink():
            missing.append(name)
        else:
            regular(target)
    return folder,missing

def repair_extension_stylesheet(install):
    folder,missing=extension_status(install)
    if "start.css" in missing:
        # Exclusive creation keeps existing user files intact, even if a second
        # process restores the stylesheet after our check.
        with (folder/"start.css").open("xb") as f:
            f.write(EXTENSION_START_CSS)
    return extension_status(install)

def atomic(path, contents):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".elysium-", delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(contents)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            out.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class Install:
    def __init__(self, root, channel):
        self.root = root.resolve()
        self.app = self.root if (self.root / "Elysium.html").is_file() else self.root / "Elysium"
        self.channel = channel
        self.state = self.root / ".elysium-update"
        regular(self.app / "Elysium.html")
        self.directory(self.app)
        self.state.mkdir(exist_ok=True)
        self.directory(self.state)

    @staticmethod
    def directory(path):
        # Reject links and Windows junctions instead of touching files outside this install.
        s = path.lstat()
        if not stat.S_ISDIR(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
            raise ValueError("Expected an ordinary install directory.")
        return path

    def dest(self, name):
        if name in NATIVE_FILES:
            return regular(self.root / name.split("/",1)[1])
        if name not in FILES[self.channel]:
            raise ValueError("Update path is not allowed.")
        path = self.app
        parts = name.split("/")
        for part in parts[:-1]:
            path = self.directory(path / part)
        return regular(path / parts[-1])

    @property
    def version(self):
        p = self.state / "version"
        baseline = self.root / "elysium-version.txt"
        default = int(regular(baseline).read_text()) if baseline.is_file() else BASE_VERSION
        return max(default,int(regular(p).read_text())) if p.exists() else default

    @property
    def test_revision(self):
        path=self.state/"test-revision"
        if not path.exists() and not path.is_symlink():return None
        text=regular(path).read_text().strip()
        if not re.fullmatch(r"[1-9][0-9]{0,5}",text):raise ValueError("Invalid test revision.")
        return int(text)

    def restore(self, folder):
        self.directory(folder)
        record = json.loads(regular(folder / "backup.json").read_text())
        if record["channel"] != self.channel:
            raise ValueError("The rollback is for a different edition.")
        for i, name in enumerate(record["files"]):
            self.replace(name,regular(folder / str(i)).read_bytes())
        atomic(self.state / "version", str(record["version"]).encode())
        if "test_revision" in record:
            marker=self.state/"test-revision"
            if record["test_revision"] is None:marker.unlink(missing_ok=True)
            else:atomic(marker,str(record["test_revision"]).encode())

    def replace(self,name,data):
        path=self.dest(name)
        mode=path.stat().st_mode
        atomic(path,data)
        if os.name!="nt":
            path.chmod(stat.S_IMODE(mode))

    def recover(self):
        folder = self.state / "pending"
        if folder.exists():
            self.restore(folder)
            shutil.rmtree(folder)

    def apply(self, data, version, test_revision=None):
        if test_revision is None:
            if version <= self.version:raise ValueError("Elysium is already on that version or newer.")
        elif version!=40 or self.version!=40 or self.test_revision is None or test_revision<=self.test_revision:
            raise ValueError("This v40 test build is not newer or the installation has not opted in.")
        files = payload(data, self.channel, version)
        if test_revision is None and self.test_revision is not None and "launcher/elysium_update.py" not in files:
            raise ValueError("Leaving testing requires a full native stable update.")
        originals = {n: self.dest(n).read_bytes() for n in files}
        # Do not rewrite identical extension/native files. Brave invalidates
        # content-script contexts when an unpacked extension is reloaded.
        files={n:content for n,content in files.items() if content!=originals[n]}
        originals={n:originals[n] for n in files}
        with tempfile.TemporaryDirectory(dir=self.state) as tmp:
            staging = Path(tmp) / "backup"
            staging.mkdir()
            for i, original in enumerate(originals.values()):
                atomic(staging / str(i), original)
            atomic(staging / "backup.json", json.dumps({"version": self.version, "channel": self.channel,
                      "files": list(files), "test_revision":self.test_revision}).encode())
            pending = self.state / "pending"
            os.rename(staging, pending)
            try:
                for name, content in files.items():
                    self.replace(name,content)
                atomic(self.state / "version", str(version).encode())
                if test_revision is not None:atomic(self.state/"test-revision",str(test_revision).encode())
                else:(self.state/"test-revision").unlink(missing_ok=True)
                last = self.state / "last"
                if last.exists():
                    shutil.rmtree(self.directory(last))
                os.rename(pending, last)
            except BaseException:
                self.recover()
                raise
        return set(files)

    def rollback(self):
        last = self.state / "last"
        if not last.exists():
            return False
        os.rename(self.directory(last), self.state / "pending")
        self.recover()
        return True


# Device-local game library; no directory walk, account access or external request.
GAME_LIMIT = 200
GAME_SCAN_LIMIT = 1600


def library_local(path):
    """Reject remote drives, junctions and network mounts before opening game files."""
    path = Path(path)
    if not path.is_absolute() or '..' in path.parts:
        return False
    try:
        if os.name == "nt":
            import ctypes
            if not re.fullmatch(r"[a-zA-Z]:\\", path.anchor):
                return False
            if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3):
                return False
        elif os.name == "posix":
            # The most specific mount decides: CIFS, NFS, sshfs, autofs etc. are not local.
            known = {"ext2", "ext3", "ext4", "btrfs", "xfs", "f2fs", "ntfs", "ntfs3", "exfat",
                     "vfat", "fat", "msdos", "fuseblk", "overlay", "tmpfs", "zfs", "bcachefs"}
            best = (-1, "")
            with open("/proc/self/mountinfo", encoding="utf-8") as f:
                for line in f:
                    before, sep, after = line.partition(" - ")
                    fields = before.split()
                    if not sep or len(fields) < 5:
                        continue
                    m = Path(re.sub(r"\\([0-7]{3})", lambda x: chr(int(x[1], 8)), fields[4]))
                    if (m == path or m in path.parents) and len(m.parts) >= best[0]:
                        best = (len(m.parts), after.split()[0])
            if best[1] not in known:
                return False
        else:
            return False
        # Never resolve arbitrary symbolic links into another tree/remote filesystem.
        for p in reversed((path, *path.parents)):
            s = p.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
                return False
        return True
    except (OSError, ValueError):
        return False


def library_steam_roots():
    home = Path.home()
    if os.name == "nt":
        roots = [Path(os.environ[k]) / "Steam" for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") if os.environ.get(k)]
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                value = winreg.QueryValueEx(key, "SteamPath")[0]
                if isinstance(value, str):
                    roots.insert(0, Path(value))
        except (OSError, ValueError):
            pass
        return roots
    return [home / ".local/share/Steam", home / ".steam/debian-installation",
            home / ".var/app/com.valvesoftware.Steam/data/Steam"]


def library_vdf(path, maximum=2*1024*1024):
    """Bounded Valve KeyValues subset, supporting nested objects and escaped path values."""
    if not library_local(path) or not path.is_file():
        return {}
    try:
        with path.open("rb") as f:
            raw = f.read(maximum + 1)
        if len(raw) > maximum:
            return {}
        data = raw.decode("utf-8-sig")
        pattern = re.compile(r'\s+|//[^\n]*|"(?:\\.|[^"\\])*"|[{}]')
        def tokens():
            i = 0
            while i < len(data):
                match = pattern.match(data, i)
                if not match:
                    raise ValueError("Malformed Steam metadata")
                v = match[0]
                i = match.end()
                if not v.isspace() and not v.startswith("//"):
                    yield v
        stream = iter(tokens())
        def quoted(v):
            if not v.startswith('"'):
                raise ValueError("Expected string")
            return re.sub(r'\\(["\\])', r'\1', v[1:-1])
        def obj(depth, nested):
            if depth > 12:
                raise ValueError("Steam metadata too deeply nested")
            out = {}
            for v in stream:
                if v == "}" and nested:
                    return out
                key = quoted(v).lower()
                item = next(stream)
                if key in out:
                    raise ValueError("Duplicate Steam key")
                out[key] = obj(depth+1, True) if item == "{" else quoted(item)
            if nested:
                raise ValueError("Incomplete Steam metadata")
            return out
        return obj(0, False)
    except (OSError, UnicodeError, ValueError, StopIteration):
        return {}


def library_steam(roots=None):
    """Return only installed Steam app records with an existing ordinary game directory."""
    roots = library_steam_roots() if roots is None else roots
    stores = []
    for root in roots[:8]:
        apps = Path(root) / "steamapps"
        if library_local(apps) and apps.is_dir():
            stores.append(apps)
            folders = library_vdf(apps / "libraryfolders.vdf").get("libraryfolders", {})
            if isinstance(folders, dict):
                for key, value in list(folders.items())[:32]:
                    if not key.isdecimal():
                        continue
                    value = value.get("path") if isinstance(value, dict) else value
                    if isinstance(value, str) and len(value) <= 1024:
                        other = Path(value) / "steamapps"
                        if library_local(other) and other.is_dir():
                            stores.append(other)
    unique = {}
    scanned = 0
    for apps in list(dict.fromkeys(stores))[:32]:
        try:
            with os.scandir(apps) as entries:
                for entry in entries:
                    scanned += 1
                    if scanned > GAME_SCAN_LIMIT or len(unique) >= GAME_LIMIT:
                        return sorted(unique.values(), key=lambda g:g[1].casefold())
                    match = re.fullmatch(r"appmanifest_([1-9][0-9]{0,9})\.acf", entry.name)
                    if not match or not entry.is_file(follow_symlinks=False):
                        continue
                    aid = match[1]
                    app = library_vdf(Path(entry.path), 128*1024).get("appstate", {})
                    if not isinstance(app, dict) or app.get("appid") != aid:
                        continue
                    try:
                        # StateFlags FullyInstalled bit; skip tools? Steam does not reliably record app type in ACF.
                        if not int(app.get("stateflags", "0")) & 4:
                            continue
                    except (ValueError, TypeError):
                        continue
                    name, folder = app.get("name"), app.get("installdir")
                    if not isinstance(name, str) or not name.strip() or len(name)>240 or not isinstance(folder,str):
                        continue
                    if folder in ("", ".", "..") or re.search(r'[\\/\x00-\x1f:]', folder):
                        continue
                    location = apps / "common" / folder
                    if not library_local(location) or not location.is_dir():
                        continue
                    unique[aid] = ("steam", name.strip(), aid)
        except OSError:
            continue
    return sorted(unique.values(), key=lambda g:g[1].casefold())


def library_launch(game, install):
    kind, _, identifier = game
    opts = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if kind == "steam":
        if not re.fullmatch(r"[1-9][0-9]{0,9}", identifier) or not any(g[2] == identifier for g in library_steam()):
            raise ValueError("Steam title is no longer verified installed; refresh the library.")
        uri = "steam://rungameid/" + identifier
        if os.name == "nt":
            os.startfile(uri)
        else:
            browser = shutil.which("xdg-open")
            if not browser:
                raise ValueError("Steam's desktop protocol handler is unavailable.")
            subprocess.Popen([browser, uri], **opts)
    elif kind == "flashpoint":
        import play_setup
        linked = play_setup.flashpoint_ready(install)
        if not linked:
            raise ValueError("Flashpoint is no longer linked.")
        folder, exe = linked
        subprocess.Popen([str(exe)], cwd=exe.parent if os.name=="nt" else folder, **opts)
    else:
        raise ValueError("Unknown library item")

_LIBRARY_ROM_CORES = {".nes":"fceumm", ".gb":"gambatte", ".gbc":"gambatte",
                      ".gba":"mgba", ".sfc":"snes9x", ".smc":"snes9x",
                      ".md":"genesis_plus_gx", ".gen":"genesis_plus_gx"}


def library_retroarch():
    """The fixed core locations for supported RetroArch installations; no arbitrary commands."""
    if os.name == "nt":
        import play_setup
        exe = play_setup.windows_exe("Libretro.RetroArch", ("retroarch.exe",), ("RetroArch",))
        if exe and library_local(exe):
            return ([str(exe)], [exe.parent / "cores"])
    else:
        exe = shutil.which("retroarch")
        if exe:
            return ([exe], [Path.home()/".config/retroarch/cores", Path("/usr/lib/libretro"),
                           Path("/usr/lib/x86_64-linux-gnu/libretro"), Path("/usr/lib64/libretro")])
        flatpak = shutil.which("flatpak")
        folder = Path.home()/".var/app/org.libretro.RetroArch/config/retroarch/cores"
        if flatpak and library_local(folder) and folder.is_dir():
            return ([flatpak,"run","org.libretro.RetroArch"], [folder])
    return ([], [])


def library_roms(raw, retro=None):
    if not raw:
        return []
    if len(raw)>1024 or any(c in raw for c in "\r\n\x00"):
        raise ValueError("Choose one ordinary local folder.")
    folder = Path(raw).expanduser()
    if not library_local(folder) or not folder.is_dir():
        raise ValueError("Choose an existing local folder, not a network share or symbolic link.")
    prefix, cores = library_retroarch() if retro is None else retro
    ext = ".dll" if os.name=="nt" else ".so"
    available = {}
    for core in set(_LIBRARY_ROM_CORES.values()):
        for root in cores:
            candidate = root / (core + "_libretro" + ext)
            if library_local(candidate) and candidate.is_file():
                available[core] = candidate
                break
    records = []
    with os.scandir(folder) as files:
        for i, f in enumerate(files):
            if i >= GAME_SCAN_LIMIT or len(records) >= GAME_LIMIT:
                break
            p = Path(f.path)
            if p.suffix.lower() not in _LIBRARY_ROM_CORES or not f.is_file(follow_symlinks=False):
                continue
            if not library_local(p) or not p.stem or len(p.stem)>240:
                continue
            core = available.get(_LIBRARY_ROM_CORES[p.suffix.lower()])
            records.append(("rom", p.stem, str(p), bool(prefix and core)))
    return sorted(records, key=lambda g:g[1].casefold())


def library_rom_launch(game):
    _, _, raw, _ = game
    path = Path(raw)
    if not library_local(path) or not path.is_file() or path.suffix.lower() not in _LIBRARY_ROM_CORES:
        raise ValueError("That ROM is no longer present locally.")
    prefix, cores = library_retroarch()
    ext = ".dll" if os.name=="nt" else ".so"
    for root in cores:
        core = root / (_LIBRARY_ROM_CORES[path.suffix.lower()] + "_libretro" + ext)
        if prefix and library_local(core) and core.is_file():
            subprocess.Popen([*prefix,"-L",str(core),str(path)],stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            return
    raise ValueError("Install the matching RetroArch core before launching this title.")


def library_page(nonce, items, ran, folder):
    esc = html.escape
    content = ('<p>Discover installed Steam titles stored on this device. To include ROMs you own, '
               'optionally enter one local folder. Only that folder (not subfolders) is inspected. '
               'No account, network scan, downloads or background discovery.</p>'
               '<form method="post" action="/library-scan">'
               f'<input type="hidden" name="token" value="{nonce}">'
               f'<label for="romFolder">Optional ROM folder</label><input id="romFolder" name="folder" maxlength="1024" value="{esc(folder,quote=True)}" placeholder="Absolute local folder">'
               '<button type="submit">Find local games</button></form>')
    if not ran:
        return content
    content += f'<p>{len(items)} items found. Steam may include locally installed utilities. Flashpoint opens its own launcher; its entire downloadable catalogue is not counted as installed.</p>'
    for key, game in items.items():
        kind, name, *_ = game
        caption = "Launch with Steam" if kind=="steam" else "Open Flashpoint launcher" if kind=="flashpoint" else "Launch in RetroArch"
        can_launch = kind!="rom" or game[3]
        content += f'<section style="border-top:1px solid #aadefa33;padding:.45em 0"><strong>{esc(name)}</strong>'
        if can_launch:
            content += (f'<form method="post" action="/library-launch"><input type="hidden" name="token" value="{nonce}">'
                        f'<input type="hidden" name="item" value="{esc(key,quote=True)}"><button type="submit">{caption}</button></form>')
        else:
            content += '<p>ROM present; matching RetroArch core not found. Install the core in RetroArch, then scan again.</p>'
        content += '</section>'
    if not items:
        content += '<p>No supported installed titles found. Steam must have a local library, or choose a local ROM folder. <a href="/play">Play Setup</a></p>'
    return content



# Smart local ROM discovery. Only the explicitly selected folder is traversed.
# This is filename/extension classification, not a checksum match or ROM validator.
_SMART_SYSTEMS = {
    "nes": ("NES", "Nintendo - Nintendo Entertainment System", ("fceumm", "nestopia", "mesen")),
    "gb": ("Game Boy", "Nintendo - Game Boy", ("gambatte", "sameboy", "mgba")),
    "gbc": ("Game Boy Color", "Nintendo - Game Boy Color", ("gambatte", "sameboy", "mgba")),
    "gba": ("Game Boy Advance", "Nintendo - Game Boy Advance", ("mgba", "vbam", "gpsp")),
    "snes": ("Super Nintendo", "Nintendo - Super Nintendo Entertainment System", ("snes9x", "bsnes", "snes9x2010")),
    "md": ("Genesis / Mega Drive", "Sega - Mega Drive - Genesis", ("genesis_plus_gx", "picodrive")),
    "n64": ("Nintendo 64", "Nintendo - Nintendo 64", ("mupen64plus_next", "parallel_n64")),
    "nds": ("Nintendo DS", "Nintendo - Nintendo DS", ("melonds", "desmume")),
    "sms": ("Master System", "Sega - Master System - Mark III", ("genesis_plus_gx", "picodrive")),
    "gg": ("Game Gear", "Sega - Game Gear", ("genesis_plus_gx", "picodrive")),
    "pce": ("PC Engine", "NEC - PC Engine - TurboGrafx 16", ("mednafen_pce_fast", "mednafen_pce")),
    "a26": ("Atari 2600", "Atari - 2600", ("stella", "stella2014")),
    "vb": ("Virtual Boy", "Nintendo - Virtual Boy", ("mednafen_vb",)),
    "psx": ("PlayStation", "Sony - PlayStation", ("mednafen_psx_hw", "mednafen_psx", "pcsx_rearmed")),
    "ps2": ("PlayStation 2", "Sony - PlayStation 2", ()),
    "psp": ("PlayStation Portable", "Sony - PlayStation Portable", ("ppsspp",)),
    "gc": ("GameCube", "Nintendo - GameCube", ("dolphin",)),
    "wii": ("Wii", "Nintendo - Wii", ("dolphin",)),
    "dolphin": ("GameCube / Wii", "", ("dolphin",)),
}
_SMART_SUFFIX = {
    ".nes":"nes", ".gb":"gb", ".gbc":"gbc", ".gba":"gba", ".sfc":"snes", ".smc":"snes",
    ".md":"md", ".gen":"md", ".z64":"n64", ".n64":"n64", ".v64":"n64", ".nds":"nds",
    ".sms":"sms", ".gg":"gg", ".pce":"pce", ".a26":"a26", ".vb":"vb",
    ".gcm":"gc", ".wbfs":"wii",
}
_SMART_DISCS = {".iso", ".chd", ".rvz", ".gcz", ".cso"}
_SMART_LABELS = {
    "psx": {"ps1","psx","playstation","sonyplaystation"},
    "ps2": {"ps2","playstation2","sonyplaystation2"},
    "psp": {"psp","playstationportable","sonyplaystationportable"},
    "gc": {"gc","gcn","gamecube","nintendogamecube"},
    "wii": {"wii","nintendowii"},
}
_SMART_NATIVE = {
    "ps2": ("ps2", ("pcsx2-qt", "pcsx2"), ("-batch", "--"), "PCSX2"),
    "psp": ("psp", ("PPSSPPSDL", "PPSSPPQt", "ppsspp"), (), "PPSSPP"),
    "gc": ("dolphin", ("dolphin-emu",), ("-e",), "Dolphin"),
    "wii": ("dolphin", ("dolphin-emu",), ("-e",), "Dolphin"),
    "dolphin": ("dolphin", ("dolphin-emu",), ("-e",), "Dolphin"),
}

def smart_library_system(path, root=None):
    ext=path.suffix.lower()
    if ext in _SMART_SUFFIX:return _SMART_SUFFIX[ext]
    if ext not in _SMART_DISCS:return None
    # Disc formats overlap. A recognized console folder disambiguates them.
    # Only inspect ancestor names within the selected import tree.
    for parent in path.parents:
        label=re.sub("[^a-z0-9]","",parent.name.casefold())
        system=next((key for key,names in _SMART_LABELS.items() if label in names),None)
        if system:
            if ext in (".rvz",".gcz"):return system if system in {"gc","wii"} else "dolphin"
            if ext==".iso":return system if system in {"psx","ps2","psp","gc","wii"} else None
            if ext==".chd":return system if system in {"psx","ps2","psp"} else None
            if ext==".cso":return system if system in {"ps2","psp"} else None
        if root is None or parent==root:break
    return "dolphin" if ext in (".rvz",".gcz") else None

def smart_library_native(system):
    """Recognize only known installed clients, including the supported Flatpaks."""
    if system not in _SMART_NATIVE:return None
    slot, names, options, label=_SMART_NATIVE[system]
    from play_setup import CLIENTS,windows_exe
    _,app_id,package,exes,folders=CLIENTS[slot]
    if os.name=="nt":
        exe=windows_exe(package,exes,folders)
        if exe and library_local(exe):return (label,[str(exe),*options])
    else:
        for name in names:
            exe=shutil.which(name)
            if exe and library_local(Path(exe)):return (label,[exe,*options])
        flatpak=shutil.which("flatpak")
        if flatpak and library_local(Path(flatpak)):
            try:
                proc=subprocess.run([flatpak,"info",app_id],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL,timeout=2,check=False)
                if proc.returncode==0:return (label,[flatpak,"run",app_id,*options])
            except (OSError,subprocess.SubprocessError):pass
    return None

def smart_library_core(system, retro):
    if system not in _SMART_SYSTEMS:return None
    prefix,roots=retro
    if not prefix:return None
    ext=".dll" if os.name=="nt" else ".so"
    for name in _SMART_SYSTEMS[system][2]:
        for root in roots:
            candidate=Path(root)/(name+"_libretro"+ext)
            if library_local(candidate) and candidate.is_file():
                return ("RetroArch · "+name,[*prefix,"-L",str(candidate)])
    return None

def smart_library_client(system, retro=None):
    # Standalone clients are preferred for modern 3D/disc systems.
    return smart_library_native(system) or smart_library_core(system,library_retroarch() if retro is None else retro)

def smart_library_scan(raw, recursive=False, retro=None):
    """Bounded discovery. Never reads ROM payloads, extracts archives or follows links."""
    if not raw:return []
    if len(raw)>1024 or any(c in raw for c in "\r\n\x00"):
        raise ValueError("Choose one ordinary local folder.")
    folder=Path(raw).expanduser()
    if not library_local(folder) or not folder.is_dir():
        raise ValueError("Choose an existing local folder, not a network share or symbolic link.")
    retro=library_retroarch() if retro is None else retro
    pending=[(folder,0)]; scanned=0; records=[]; selected={}
    while pending and scanned<GAME_SCAN_LIMIT and len(records)<GAME_LIMIT:
        current,depth=pending.pop()
        try:
            with os.scandir(current) as files:
                for entry in files:
                    scanned+=1
                    if scanned>GAME_SCAN_LIMIT or len(records)>=GAME_LIMIT:break
                    p=Path(entry.path)
                    if recursive and depth<8 and entry.is_dir(follow_symlinks=False):
                        # Also check Windows junction and mount boundary.
                        if len(pending)<256 and library_local(p):pending.append((p,depth+1))
                        continue
                    if not entry.is_file(follow_symlinks=False):continue
                    system=smart_library_system(p,folder)
                    if system is None or not p.stem or len(p.stem)>240 or not library_local(p):continue
                    if system not in selected:selected[system]=smart_library_client(system,retro)
                    client=selected[system]
                    title=p.stem.replace("_"," ").strip() or p.stem
                    # Keep filename and chosen console for cover matching and revalidation.
                    records.append(("rom",title,str(p),bool(client),system,client[0] if client else "",str(folder)))
        except OSError:
            if current==folder:raise ValueError("Cannot read the selected local folder.")
    return sorted(records,key=lambda g:(g[1].casefold(),g[4]))

def smart_library_launch(game):
    path=Path(game[2]);root=Path(game[6]);system=game[4]
    if not library_local(root) or not library_local(path) or not path.is_file() or root not in path.parents or smart_library_system(path,root)!=system:
        raise ValueError("This ROM is no longer verified in the selected folder; scan again.")
    client=smart_library_client(system)
    if not client:raise ValueError("Install the matching emulator or RetroArch core, then scan again.")
    subprocess.Popen([*client[1],str(path)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

_SMART_COVER_LIMIT=256*1024
_SMART_COVER_HOST="thumbnails.libretro.com"

def smart_library_png(data):
    # A bounded PNG thumbnail, not HTML or SVG. Browsers decode it inertly.
    if len(data)<33 or len(data)>_SMART_COVER_LIMIT or data[:8]!=b"\x89PNG\r\n\x1a\n" or data[8:16]!=b"\x00\x00\x00\rIHDR":return None
    w=int.from_bytes(data[16:20],"big");h=int.from_bytes(data[20:24],"big")
    if not (0<w<=1536 and 0<h<=1536):return None
    import base64
    return "data:image/png;base64,"+base64.b64encode(data).decode("ascii")

def smart_library_cover(game, online=False):
    """Local sidecar PNG first. Only explicit online lookup sends the filename."""
    if game[0]!="rom" or len(game)<7:return None
    p=Path(game[2]);root=Path(game[6]);system=game[4]
    if root not in p.parents or not library_local(p) or smart_library_system(p,root)!=system:return None
    sidecar=p.with_suffix(".png")
    if library_local(sidecar) and sidecar.is_file():
        try:
            with sidecar.open("rb") as f: art=smart_library_png(f.read(_SMART_COVER_LIMIT+1))
            if art:return art
        except OSError:pass
    if not online:return None
    collection=_SMART_SYSTEMS[system][1]
    if not collection:return None
    from urllib.parse import quote
    # No local path, file contents, credentials, or user-identifying query.
    name=re.sub(r'[&*/:`<>?\\|]',"_",p.stem)
    url="https://"+_SMART_COVER_HOST+"/"+quote(collection,safe="")+"/Named_Boxarts/"+quote(name,safe="")+".png"
    class CoverRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            raise ValueError("Thumbnail redirect refused.")
    try:
        with build_opener(CoverRedirect()).open(Request(url,headers={"User-Agent":"Elysium-Game-Library","Accept":"image/png"}),timeout=3) as response:
            if response.headers.get("Content-Type","").split(";")[0].strip().lower()!="image/png":return None
            return smart_library_png(response.read(_SMART_COVER_LIMIT+1))
    except (OSError,ValueError,HTTPError):return None

def smart_library_resume_record(install):
    path=install.state/"last-local-game.json"
    if not path.exists() and not path.is_symlink():return None
    try:
        if regular(path).stat().st_size>8192:return None
        record=json.loads(path.read_text(encoding="utf-8"));game=record.get("game")
        if not isinstance(game,list) or len(game) not in (3,7) or game[0] not in ("steam","rom","flashpoint") or not isinstance(game[1],str) or len(game[1])>240:return None
        if game[0]=="rom":
            if len(game)!=7 or not all(isinstance(game[i],str) for i in (2,4,5,6)) or game[4] not in _SMART_SYSTEMS:return None
        elif len(game)!=3 or not isinstance(game[2],str):return None
        if not re.fullmatch(r"[a-f0-9]{64}",record.get("cap","")) or type(record.get("at")) is not int:return None
        return record
    except (OSError,ValueError,TypeError,AttributeError,KeyError):return None

def smart_library_resume_read(install):
    record=smart_library_resume_record(install)
    return tuple(record["game"]) if record else None

def smart_library_resume_write(install,game,cap=None):
    import time
    from secrets import token_hex
    path=install.state/"last-local-game.json"
    public=install.app/"last-local-game-state.js"
    for p in (path,public):
        if p.exists() or p.is_symlink():regular(p)
    if game is None:
        path.unlink(missing_ok=True);meta=None
    else:
        record={"game":game,"cap":cap or token_hex(32),"at":int(time.time()*1000)}
        atomic(path,json.dumps(record).encode())
        # No game path, command, or credential leaves the native install state.
        meta={"title":game[1],"cap":record["cap"],"at":record["at"]}
    atomic(public,("window.ElysiumLastLocalGame="+json.dumps(meta)+";\n").encode())

def smart_library_resume_protocol(root,channel,uri):
    from secrets import compare_digest
    from desktop_tools import helper_protocol_scheme
    prefix=helper_protocol_scheme(channel)+"://game-resume/"
    if not uri.startswith(prefix):return False
    match=re.fullmatch(re.escape(prefix)+r"([a-f0-9]{64})/?",uri)
    if not match:raise ValueError("Invalid saved game link.")
    install=Install(root,channel);record=smart_library_resume_record(install)
    if not record or not compare_digest(record["cap"],match[1]):raise ValueError("Last game link not authorized. Scan your local library again.")
    game=tuple(record["game"])
    if game[0]=="rom":smart_library_launch(game)
    else:library_launch(game,install)
    smart_library_resume_write(install,game,record["cap"])
    return True

def smart_library_page(nonce, items, ran, folder, recursive=False, covers=None, recent=None, remember=False):
    """Couch-friendly forms; opaque item keys only, never paths in game actions."""
    esc=html.escape;covers=covers or {}
    content=('<p>Find installed Steam games and ROMs you already own. Import identifies systems from filenames and known console folders, not game checksums. '
             'Unclear disc images, archives and executable files are skipped. No game data is moved or uploaded.</p>'
             '<form method="post" action="/library-scan">'
             f'<input type="hidden" name="token" value="{nonce}">'
             f'<label for="romFolder">Optional ROM folder</label><input id="romFolder" name="folder" maxlength="1024" value="{esc(folder,quote=True)}" placeholder="Absolute local folder">'
             f'<label><input type="checkbox" name="recursive" value="1"{" checked" if recursive else ""}> Include console subfolders (up to 8 levels)</label>'
             '<button type="submit">Find local games</button></form>')
    if recent:
        content+=(f'<section><h2>Continue last local game</h2><p>{esc(recent[1])} · Reopen game, not a saved-state restore.</p><form method="post" action="/library-resume"><input type="hidden" name="token" value="{nonce}"><button>Reopen last game</button></form><form method="post" action="/library-forget"><input type="hidden" name="token" value="{nonce}"><button>Forget last local game</button></form></section>')
    if not ran:return content
    content+=f'<p>{len(items)} items found (up to {GAME_LIMIT} per scan). Choose a console folder for a very large collection. Box art is optional; a lookup sends only the ROM filename and console to Libretro’s public thumbnail server. Cached images last until you scan again or restart the helper.</p>'
    for key,game in items.items():
        kind,name,*_=game
        caption="Launch with Steam" if kind=="steam" else "Open Flashpoint launcher" if kind=="flashpoint" else "Launch in RetroArch"
        can_launch=kind!="rom" or game[3]
        content+=f'<section style="border-top:1px solid #aadefa33;padding:.75em 0"><strong>{esc(name)}</strong>'
        smart=kind=="rom" and len(game)>=7
        if smart:
            label=_SMART_SYSTEMS[game[4]][0]
            content+=f'<p>{esc(label)} · {esc(game[5] or "Matching emulator/core not installed")}</p>'
            if game[5]:caption="Launch with "+esc(game[5])
            art=covers.get(key)
            if art and art.startswith("data:image/png;base64,"):
                content+=f'<img src="{esc(art,quote=True)}" alt="Cover art" style="display:block;max-width:min(10rem,40vw);max-height:10rem;object-fit:contain;border-radius:8px">'
            elif _SMART_SYSTEMS[game[4]][1] and len(covers)<12:
                content+=(f'<form method="post" action="/library-cover"><input type="hidden" name="token" value="{nonce}">'
                          f'<input type="hidden" name="item" value="{esc(key,quote=True)}"><button type="submit">Fetch cover art</button></form>')
        if can_launch:
            content+=(f'<form method="post" action="/library-launch"><input type="hidden" name="token" value="{nonce}">'
                     f'<input type="hidden" name="item" value="{esc(key,quote=True)}"><label><input type="checkbox" name="remember" value="yes"{" checked" if remember else ""}> Remember this launch on this computer</label><button type="submit">{caption}</button></form>')
        elif not smart:
            content+='<p>ROM present; matching RetroArch core not found. Install the core in RetroArch, then scan again.</p>'
        else:content+='<p>Open <a href="/play">Play Setup</a> or install the required core, then scan again. BIOS and setup may still be required.</p>'
        content+='</section>'
    if not items:content+='<p>No supported installed titles found. Steam must have a local library, or choose a local ROM folder. <a href="/play">Play Setup</a></p>'
    return content



def serve(root, channel):
    port = PORTS[channel]
    origin = f"http://127.0.0.1:{port}"
    nonce = token_urlsafe(32)
    install = None
    chosen = None
    play_job = None
    play_lines = []
    restart = False
    relaunch = False
    extension_help = False
    remote_session = None
    found = []
    discovery_notes = []
    discovery_ran = False
    library_items, library_ran, library_folder = {}, False, ""
    library_recursive, library_covers = False, {}
    import desktop_tools
    sleep_timer = desktop_tools.CouchSleep()
    chosen_dashboard_look=None

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def page(self, message="", action=None, code=200, play=False, desktop=False, accent="b0e7f0", welcome=False, values=None, wallpaper=False, themes=False, flashpoint=False, extensions=False, uninstall=False, remote=False, telemetry=False, repair=False, couch=False, wol=False, appliance=False, library=False, htpc=False, remote_play=False, target_status=None, lighting=False, idle_loops=False, idle_selected=""):
            form = lambda cmd, label: (f'<form method="post" action="/{cmd}"><input type="hidden" name="token" value="{nonce}">'
                                       f'<button type="submit">{label}</button></form>')
            main = form(*action) if action else form("check", "Check GitHub for updates")
            undo = form("rollback", "Restore previous version") if (install.state / "last").is_dir() else ""
            refresh = ""
            if play:
                active = play_job is not None and play_job.is_alive()
                if active:
                    refresh = '<meta http-equiv="refresh" content="3;url=/play">'
                    message = "Setup is running. Status updates automatically."
                elif not message and play_lines:
                    message = "Setup finished. Check the results below for any apps that need attention."
                main = ('<p><a href="/play">Refresh setup status</a></p>' if active else
                        form("play-install", "Install and link Play apps") +
                        form("arcade-install", "Get started: install 9 homebrew games"))
                if (Path.home() / "Games" / "Elysium Starter Arcade").is_dir():
                    main += form("arcade-folder", "Open Starter Arcade folder")
                if not active:
                    import play_setup
                    linked=play_setup.flashpoint_ready(install) if hasattr(play_setup,"flashpoint_ready") else None
                    if linked:
                        main += f'<p>Flashpoint ready: <code>{html.escape(str(linked[0]))}</code></p>'+form("flashpoint-launch","Launch Flashpoint")
                    main += '<p><a href="/flashpoint">Flashpoint install and link status</a></p>'
                main += '<p>Starter Arcade installs nine creator-released homebrew games across NES, Game Boy Color, Game Boy Advance, and Sega Genesis. It saves ROMs and an optional RetroArch playlist under your Games folder, with no BIOS or commercial game sets.</p>'
                main += '<p>Uses WinGet on Windows or Flathub on Linux. If Flatpak or WinGet is missing, setup tries the supported system installer. Your operating system may ask permission. Existing browser data and Work settings are not modified.</p>'
                main += "<ul>" + "".join("<li>" + html.escape(i) + "</li>" for i in list(play_lines)) + "</ul>"
                main += '<p><a href="https://flashpointarchive.org/downloads" target="_blank" rel="noreferrer">Official Flashpoint installer</a> · <a href="https://apps.microsoft.com/detail/9nblggh4nns1" target="_blank" rel="noreferrer">Microsoft App Installer</a> · <a href="https://docs.libretro.com/guides/navigating/" target="_blank" rel="noreferrer">RetroArch homebrew and free content</a></p>'
                undo = ""
            if desktop:
                caption = "Create or refresh Elysium desktop shortcut" if os.name=="nt" else "Create the elysium terminal command"
                main = (f'<form method="post" action="/desktop-create"><input type="hidden" name="token" value="{nonce}">'
                        f'<input type="hidden" name="accent" value="{accent}"><button type="submit">{caption}</button></form>'
                        '<p>Starts the local helper and opens Elysium in your existing Brave browser profile. '
                        'No changes to the default browser or sign-in.</p>')
                undo = ""
            if welcome:
                import desktop_tools
                undo=""
                if (install.root / ".elysium-welcome.pending").is_file():
                    main=desktop_tools.welcome_form(nonce,values,found,discovery_notes,discovery_ran)
                else:
                    main='<p>Your first-run setup is complete. Return to the Elysium tab to start using it. Connect a controller by USB or Bluetooth; open Settings → Controller setup for a test or custom mapping.</p>'
                    main+=form("welcome-open","Open Elysium")
                    if extension_help:
                        folder=html.escape(str(install.app/"Results"))
                        main+=(f'<h2>Elysium Helper</h2><p>Open Brave Extensions, turn on Developer mode, then select '
                               f'<strong>Load unpacked</strong> and choose <code>{folder}</code>. '
                               'In the extension details, enable <strong>Allow access to file URLs</strong>.</p>')
                        main+='<p><a href="/extensions">Open Helper setup instructions</a> · In Brave, enter <code>brave://extensions/</code> in the address bar.</p>'
                    if play_lines or (play_job is not None and play_job.is_alive()):
                        main+='<p><a href="/play">View Play software setup progress</a></p>'
            if desktop:main+=form("restart-helper","Restart local helper without reopening Elysium")
            if wallpaper:
                undo=""
                if os.name=="nt":
                    main=form("wallpaper-capture","Import current Wallpaper Engine still")
                    main+='<p>Keep Wallpaper Engine running. If live detection fails, select one of its saved monitor wallpapers or paste the path of a project or preview file. Saved selections may not reflect a currently rotating playlist.</p>'
                    import desktop_tools
                    candidates=desktop_tools.engine_saved_choices()
                    if candidates:
                        options="".join(f'<option value="{html.escape(str(f),quote=True)}">{html.escape(f.parent.name+" / "+f.name)}</option>' for f in candidates)
                        main+=f'<form method="post" action="/wallpaper-saved"><input type="hidden" name="token" value="{nonce}"><label>Saved wallpaper <select name="path">{options}</select></label><button type="submit">Import saved selection</button></form>'
                    else:main+='<p>No saved project with an image preview was found.</p>'
                    main+=f'<form method="post" action="/wallpaper-manual"><input type="hidden" name="token" value="{nonce}"><label>Local project folder or image path <input name="path" maxlength="2048" placeholder="C:\\...\\preview.jpg" required></label><button type="submit">Import local preview</button></form>'
                    main+='<p>After import, return to Elysium and select <strong>Use Wallpaper Engine still</strong>. GIF previews are converted to a single frame, not animated.</p>'

                else:
                    main='<p>Wallpaper Engine does not offer an official Linux desktop client. Return to Appearance and choose a local image instead.</p>'
                main+='<p>Only a local raster image or the project’s still preview is copied; no wallpaper projects or scripts are opened. Your texture and palette stay separate.</p>'
            if themes:
                undo = ""
                if channel == "private":
                    main = (f'<form method="post" action="/themes-import"><input type="hidden" name="token" value="{nonce}">'
                            '<label>ZIP in your Downloads folder<input name="filename" value="Elysium-Franchise-10Plus.zip" required></label>'
                            '<button type="submit">Import downloaded franchise collection</button></form>'
                            '<p>Download the personal collection first. Elysium reads only its theme and WebP files, not any scripts. Existing artwork and settings are retained.</p>')
                else:
                    main='<p>Public franchise-inspired palettes are built in. Artwork is optional; <a href="https://github.com/p0rkm4th/elysium-launcher/blob/main/THEME-SOURCES.md" target="_blank" rel="noreferrer">browse artwork sources</a> and use Wallpaper source to import a local image.</p>'
            if telemetry:
                import desktop_tools
                undo=""
                if channel!="private":
                    main='<p>This is available in the personal edition only.</p>'
                else:
                    try:
                        check=desktop_tools.upgrade_private_telemetry(install.app,False)
                        main='<p>'+html.escape(check)+'</p>'
                        if check.startswith("Compatible"):
                            main+=form("telemetry-apply","Enhance existing personal collector")
                        main+='<p>Reuses the existing fleet response and only reports fields that the fleet supplies. No new network probes, agent actions, or restarts. After enhancement, restart your existing local collector normally.</p>'
                    except (OSError,ValueError,TypeError,KeyError,SyntaxError) as err:
                        main='<p>Collector unchanged: '+html.escape(str(err))+'</p>'
            if remote:
                import desktop_tools
                undo=""
                if remote_session is not None and remote_session.running:
                    main=('<p>Scan with a phone on the same trusted home Wi-Fi. Keep Elysium focused on the TV. '
                          'The pairing link expires in ten minutes and permits navigation and media queue controls.'+(' System audio controls are enabled.' if remote_session.audio_enabled else ' System audio controls are off.')+'</p>'+
                          desktop_tools.pairing_qr_svg(remote_session.url)+
                          f'<p><code>{html.escape(remote_session.url)}</code></p>'+form("remote-stop","Stop phone remote"))
                else:
                    main=(f'<form method="post" action="/remote-start"><input type="hidden" name="token" value="{nonce}">'
                          '<p>Start an optional ten-minute LAN-only remote. This does not open a firewall, use the internet, or expose your browser or homelab.</p>'
                          '<label>Local IPv4 address (leave blank for automatic)<input name="lan" maxlength="15" placeholder="192.168.x.x"></label>'
                          '<label><input type="checkbox" name="audio" value="yes"> Allow this paired phone to control system audio</label>'
                          '<button type="submit">Start phone remote and display QR</button></form>')
                main+=desktop_tools.companion_manage_queue(install.app,nonce)
            if uninstall:
                undo=""
                main=(f'<form method="post" action="/uninstall-confirm"><input type="hidden" name="token" value="{nonce}">'
                      '<p>In Settings, Export &amp; uninstall downloads your Elysium-only personalization JSON. Keep it in Downloads.</p>'
                      '<label>Export filename<input name="filename" value="Elysium-Personalization.json" required></label>'
                      '<p>Your local backup includes saved app shortcuts, themes, preferences and artwork. It may include private addresses and Wi-Fi details. It is not uploaded.</p>'
                      '<p>The entire Elysium installation folder is removed. Brave, streaming logins, browser history, emulators, games and saves outside this folder remain installed. Shared game links are retained. For a completely fresh browser-extension test, remove Elysium Helper manually in Brave Extensions.</p>'
                      '<label><input type="checkbox" name="confirm" value="yes" required> I have saved the export and want to remove this Elysium installation.</label>'
                      '<button type="submit">Back up &amp; remove Elysium</button></form>')
            if extensions:
                undo=""
                try:
                    folder,missing=extension_status(install)
                    main=(f'<label for="helperFolder">Load the Elysium Helper folder:</label><input id="helperFolder" readonly value="{html.escape(str(folder),quote=True)}">'
                          '<button type="button" id="copyHelperFolder">Copy Helper folder</button><p id="copyHelperStatus" role="status"></p>'
                          '<p><strong>Already installed?</strong> Open Brave Extensions, find Elysium Helper, and select its circular Reload button. Do not remove it: Reload retains local history and permissions.</p>'
                          '<p><strong>First-time setup?</strong> Enable Developer mode, select Load unpacked, and choose the folder above. Then enable Allow access to file URLs in Details. Brave requires these approvals.</p>')
                    if missing:
                        main+='<p>Missing extension assets: '+html.escape(", ".join(missing))+'</p>'
                        if "start.css" in missing:
                            main+=form("extension-repair","Restore missing stylesheet")
                    else:
                        main+='<p>All manifest-referenced files are present.</p>'
                except (OSError,ValueError,TypeError,KeyError) as err:
                    main='<p>Extension check: '+html.escape(str(err))+'</p>'
                main+=('<h2>Open Brave Extensions</h2><p>Brave blocks external applications from opening protected browser settings directly. '
                       'Copy the address below, press <strong>Ctrl+L</strong>, paste and press Enter. '
                       'Alternatively use Brave’s menu → Extensions. In fullscreen, press F11 first.</p>'
                       '<label for="extensionAddress">Brave Extensions address</label><input id="extensionAddress" readonly value="brave://extensions/">'
                       '<button type="button" id="copyExtensionAddress">Copy Brave Extensions address</button>'
                       '<p id="copyExtensionStatus" role="status"></p>')
            if appliance:
                undo=""
                main='<p>Optional TV appliance mode opens Elysium in a new fullscreen Brave window at login. It uses your existing browser profile and never locks you into kiosk mode. F11 leaves fullscreen.</p>'
                if os.name=="nt":
                    main+='<p>Enable creates per-user Startup and Desktop shortcuts, with Ctrl+Alt+Home assigned to the return shortcut. Existing unrelated shortcuts remain untouched. Windows can restrict bringing another window to the foreground; the fallback opens a new Elysium window.</p>'
                else:
                    command=Path.home()/".local/bin"/("elysium-return-private" if channel=="private" else "elysium-return")
                    main+='<p>Enable installs a standard user login entry and a return command. To bind a global shortcut, open KDE System Settings → Shortcuts, or Cinnamon/GNOME Keyboard → Custom shortcuts, and choose Ctrl+Alt+Home with this command:</p><p><code>'+html.escape(str(command))+'</code></p><p>On X11, wmctrl can focus the existing Brave window. On Wayland or if that capability is unavailable, the command opens Elysium fullscreen again.</p>'
                main+=form("appliance-enable","Enable auto-launch at login")+form("appliance-disable","Disable auto-launch and return shortcut")+form("appliance-launch","Open fullscreen now")
            if wol:
                import desktop_tools
                undo=""
                try:main=desktop_tools.wol_page(install,nonce)
                except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
                    main='<p>Wake settings could not be read safely. No packet was sent.</p>'+form("wol-forget","Forget saved wake settings")
            if couch:
                import desktop_tools
                undo=""
                remaining=sleep_timer.remaining()
                message=message or sleep_timer.status
                main=desktop_tools.audio_panel(nonce)
                main+='<h2>Sleep timer</h2><p>Put this computer to sleep at the end of a selected interval. Sleep is skipped during Play Setup and cancelled if the local helper restarts. Nothing is shut down.</p>'
                if remaining is not None:
                    main+=f'<p>About {max(1,int((remaining+59)//60))} minute(s) remaining.</p>'+form("couch-cancel","Cancel sleep timer")
                    main+='<p><a href="/couch">Refresh remaining time</a></p>'
                else:
                    main+=(f'<form method="post" action="/couch-sleep"><input type="hidden" name="token" value="{nonce}">'
                           '<label>Sleep in <select name="minutes">'+''.join(f'<option value="{m}">{m} minutes</option>' for m in sleep_timer.OPTIONS)+'</select></label>'
                           '<button type="submit">Start sleep timer</button></form>')
                main+='<p>Close this tab to return to Elysium. When the timer expires, the computer enters its normal system sleep state, pausing the launcher and playback.</p>'
                main+='<button type="button" id="couchReturn">Return to Elysium</button>'
            if idle_loops:
                import desktop_tools
                undo=""
                try:main=desktop_tools.idle_loop_page(install,nonce,idle_selected)
                except (OSError,ValueError,TypeError,KeyError):main="<p>Idle animation library could not be read safely.</p>"
            if lighting:
                import desktop_tools
                undo=""
                try:main=desktop_tools.lighting_page(install,nonce)
                except (OSError,ValueError,TypeError,KeyError):main="<p>Lighting configuration could not be read safely.</p>"
            if repair:
                import desktop_tools
                undo=""
                main='<p>Local checks only. No browser data, settings, artwork, games or personal configuration is changed by diagnostics.</p>'
                main+=form("repair-all","Repair missing files")+'<p>Restores absent Elysium files only from the matching verified build where available; never overwrites an existing file or installs a third-party app.</p>'
                actions={"stylesheet":("repair-stylesheet","Restore missing stylesheet"),"release":("repair-release","Restore missing files from matching verified release")}
                for item in desktop_tools.repair_report(install, list(play_lines), play_job is not None and play_job.is_alive()):
                    main+='<section style="border-top:1px solid #aadefa55;padding:.6rem 0"><h2>'+html.escape(item["name"])+' · '+html.escape(item["status"].title())+'</h2><p>'+html.escape(item["detail"])+'</p>'
                    for key in item["actions"]:
                        if key in actions:main+=form(*actions[key])
                    main+='</section>'
                main+='<p><a href="/extensions">Open Helper setup and reload instructions</a> · <a href="/play">View or retry Play setup</a> · <a href="/">Check for Elysium updates</a> · <a href="https://github.com/p0rkm4th/elysium-launcher#installation" target="_blank" rel="noreferrer">Official Elysium installation instructions</a></p>'
                main+='<p><a href="/repair">Run local checks again</a></p><button id="couchReturn" type="button">Return to Elysium</button>'
            if flashpoint:
                import play_setup
                undo = ""
                active=play_job is not None and play_job.is_alive()
                linked=play_setup.flashpoint_ready(install) if not active else None
                if active:
                    main='<p>Play Setup is still running. <a href="/play">Check progress</a>.</p>'
                elif linked:
                    main=f'<p>Flashpoint is linked at <code>{html.escape(str(linked[0]))}</code>.</p>'+form("flashpoint-launch","Launch Flashpoint")
                else:
                    main='<p>Find and link Flashpoint from the usual installation folders without downloading it again.</p>'+form("flashpoint-link","Find and link installed Flashpoint")+'<p><a href="/play">Install with Play Setup</a> if not already installed.</p>'
            if library:
                recent=smart_library_resume_read(install)
                main=smart_library_page(nonce,library_items,library_ran,library_folder,library_recursive,library_covers,recent,recent is not None)+'<p><a href="/remote-play">Remote-play dashboard</a></p><p><button id="couchReturn" type="button">Return to Elysium</button></p>'
                undo=""
            if htpc or remote_play:
                import desktop_tools
                undo=""
                try:main=desktop_tools.htpc_page(install) if htpc else desktop_tools.remote_play_page(install,nonce,target_status)
                except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as err:
                    main='<p>Dashboard unavailable: '+html.escape(str(err))+'</p>'
                main+='<p><button id="couchReturn" type="button">Return to Elysium</button></p>'
            heading = "Franchise animation library" if idle_loops else "Activity scene lighting" if lighting else "HTPC dashboard" if htpc else "Remote-play dashboard" if remote_play else "Elysium Game Library" if library else "Elysium TV appliance mode" if appliance else "Wake gaming PC" if wol else "Elysium Couch Controls" if couch else "Elysium Repair Center" if repair else "Haunt collector telemetry" if telemetry else "Phone remote" if remote else "Uninstall Elysium" if uninstall else "Browser extensions" if extensions else "Flashpoint Infinity" if flashpoint else "Franchise themes" if themes else "Wallpaper sources" if wallpaper else "Welcome to Elysium" if welcome else "Elysium Launcher Setup" if desktop else ("Elysium Play Setup" if play else "Elysium Updates")
            label = "Private edition (shared components only)" if channel == "private" else "Public edition"
            try:
                display_version="v"+str(install.version)
                if install.test_revision is not None:display_version+=" · Testing build "+str(install.test_revision)
            except (ValueError,OSError):display_version="Version unavailable"
            visual=desktop_tools.dashboard_look_css(chosen_dashboard_look) if htpc or remote_play else ""
            extension_js=(f'<script nonce="{nonce}">'+"""
            (()=>{function bind(button,input,status,ok,fail){const b=document.getElementById(button),p=document.getElementById(input),s=document.getElementById(status);if(!b||!p||!s)return;b.onclick=async()=>{try{await navigator.clipboard.writeText(p.value);s.textContent=ok}catch{p.focus();p.select();s.textContent=fail}}}bind('copyHelperFolder','helperFolder','copyHelperStatus','Folder copied. Paste it in the Load unpacked dialog.','Folder selected. Press Ctrl+C, then paste it in the Load unpacked dialog.');bind('copyExtensionAddress','extensionAddress','copyExtensionStatus','Address copied. Press Ctrl+L, paste, then Enter.','Address selected. Press Ctrl+C, then Ctrl+L, paste, and Enter.')})()
            """+'</script>') if extensions else ''
            body = (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">{refresh}'
                    f'<title>{heading}</title><style>:root{{--accent:#{accent};color-scheme:dark}}'
                    'body{background:radial-gradient(ellipse at 72% -15%,#1e344e 0,transparent 56%),#080d16;'
                    'color:#eff6ff;font:18px system-ui;'
                     'max-width:44rem;margin:8vh auto;padding:0 1rem}main{padding:clamp(1rem,4vw,2.2rem);'
                    'border:1px solid #aadefa55;border-radius:20px;background:linear-gradient(155deg,#b6e1ff13,#9ecbff04 40%);'
                    'box-shadow:inset 0 1px #f2fbff30,0 16px 45px #0006}h1{margin-top:0}p{overflow-wrap:anywhere}'
                    'button{background:linear-gradient(#c2e8ff28,#1f385178 48%,#10253c88 49%);'
                    'color:inherit;border:1px solid var(--accent);border-radius:12px;padding:.7em 1em;margin:.45em 0;'
                    'font:inherit}button:focus-visible{outline:3px solid var(--accent);outline-offset:3px}a{color:var(--accent)}.welcome fieldset{border:1px solid #aadefa55;border-radius:12px;margin:1rem 0;padding:1rem}'
                    'legend{padding:0 .4em}legend span{font-size:.78em;color:#c6d4e0}.welcome label{display:block;margin:.45em 0}'
                    'input:not([type=checkbox]),select{width:100%;max-width:100%;box-sizing:border-box;color:inherit;background:#13243b;'
                    'border:1px solid #94cde766;border-radius:8px;padding:.44em;font:inherit}'
                    '.shortcut{display:grid;grid-template-columns:1fr 1.3fr 1.8fr;gap:8px;border-top:1px solid #aadefa33}'
                    '@media(max-width:600px){.shortcut{grid-template-columns:1fr}}.htpcCards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:10px}.htpcCards section{padding:12px;border:1px solid #aadefa55;border-radius:12px;background:linear-gradient(155deg,#b6e1ff13,transparent);min-width:0}.htpcCards h2{font-size:1.1em;margin:0}.htpcCards p{margin:.5rem 0}.htpcCards a{display:inline-block;padding:.45em 0}label{display:block;margin:.45em 0}code{overflow-wrap:anywhere}' + visual + '</style>'
                    f'<main><h1>{heading}</h1><p>{label} · {display_version}</p>'
                    f'<p>Install: {html.escape(str(install.root))}</p>'
                    f'<p role="status">{html.escape(message)}</p>{main}{undo}'
                    + ('' if (desktop or welcome or wallpaper or themes or flashpoint or extensions or uninstall or remote or telemetry or repair or couch or wol or appliance or library or htpc or remote_play or lighting or idle_loops) else '<p>Updates leave browser data and local configuration alone. After installing, reload Elysium.</p>') + '</main>' + (f'<script nonce="{nonce}">'+"""(()=>{const b=document.getElementById('couchReturn');b.onclick=()=>window.close();let t=0,last=-1;function tick(){clearTimeout(t);if(document.hidden||!document.hasFocus()){last=-1;return}let p;try{p=[...(navigator.getGamepads?.()||[])].find(p=>p?.connected&&p.mapping==='standard')}catch{}if(!p)return;const a=[12,13,14,15,0,1].findIndex(i=>p.buttons[i]?.pressed);if(a>=0&&a!==last){const nodes=[...document.querySelectorAll('button,select,a[href],input:not([type=hidden])')];const i=nodes.indexOf(document.activeElement);if(a<4){if(document.activeElement.matches('select')&&a<2){const s=document.activeElement;s.selectedIndex=Math.max(0,Math.min(s.options.length-1,s.selectedIndex+(a===0?-1:1)))}else nodes[(Math.max(0,i)+(a===0||a===2?-1:1)+nodes.length)%nodes.length]?.focus()}else if(a===4){document.activeElement.click()}else window.close()}last=a;t=setTimeout(tick,100)}for(const e of ['gamepadconnected','gamepaddisconnected','focus','blur'])addEventListener(e,tick);document.addEventListener('visibilitychange',tick);tick()})()"""+"</script>" if couch or library or htpc or remote_play or repair else "") + extension_js).encode()
            self.send_response(code)
            for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body))),
                         ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                         ("Referrer-Policy", "same-origin"), ("Content-Security-Policy",
                          "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'" + (f"; script-src 'nonce-{nonce}'" if couch or library or htpc or remote_play or repair or extensions else "") + ("; img-src data:" if library else ""))):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def good_host(self):
            return self.headers.get("Host") == f"127.0.0.1:{port}"

        def do_GET(self):
            nonlocal chosen_dashboard_look
            u = urlsplit(self.path)
            if self.good_host() and u.path=="/status":
                identity=hashlib.sha256(os.path.normcase(str(install.root.resolve())).encode("utf-8")).hexdigest()
                body=json.dumps({"service":"elysium-helper","channel":channel,"install":identity,"instance":hashlib.sha256(nonce.encode()).hexdigest()[:24]}).encode()
                self.send_response(200);self.send_header("Content-Type","application/json")
                self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(body)))
                self.end_headers();self.wfile.write(body);return
            if not self.good_host() or u.path not in ("/", "/play", "/desktop", "/welcome", "/wallpaper", "/themes", "/flashpoint", "/extensions", "/uninstall", "/remote", "/telemetry", "/repair", "/couch", "/wol", "/appliance", "/library", "/htpc", "/remote-play","/lighting","/idle-loops"):
                self.send_error(404)
                return
            accent = self.accent(u.query)
            if u.path in ("/htpc","/remote-play"):
                try:raw=parse_qs(u.query,max_num_fields=2).get("look",[""])[0]
                except ValueError:raw=""
                if raw:chosen_dashboard_look=desktop_tools.dashboard_look(raw)
            self.page(play=u.path=="/play",desktop=u.path=="/desktop",accent=accent,welcome=u.path=="/welcome",wallpaper=u.path=="/wallpaper",themes=u.path=="/themes",flashpoint=u.path=="/flashpoint",extensions=u.path=="/extensions",uninstall=u.path=="/uninstall",remote=u.path=="/remote",telemetry=u.path=="/telemetry",repair=u.path=="/repair",couch=u.path=="/couch",wol=u.path=="/wol",appliance=u.path=="/appliance",library=u.path=="/library",htpc=u.path=="/htpc",remote_play=u.path=="/remote-play",lighting=u.path=="/lighting",idle_loops=u.path=="/idle-loops",idle_selected=parse_qs(u.query,max_num_fields=4).get("scene",[""])[0] if u.path=="/idle-loops" and u.query.count("&")<4 else "")

        @staticmethod
        def accent(value):
            try:
                a=parse_qs(value,max_num_fields=2).get("accent",[""])[0]
            except ValueError:
                a=""
            return a.lower() if re.fullmatch(r"[0-9a-fA-F]{6}",a) else "b0e7f0"

        def do_POST(self):
            nonlocal chosen, play_job, restart, relaunch, extension_help, found, discovery_notes, discovery_ran, remote_session, library_items, library_ran, library_folder, library_recursive, library_covers
            if not self.good_host() or self.headers.get("Origin") != origin:
                self.send_error(403)
                return
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n < (12000 if self.path in ("/welcome-save","/welcome-discover","/library-scan","/wallpaper-saved","/wallpaper-manual","/lighting-save","/idle-import") else 512):
                    raise ValueError()
                form = self.rfile.read(n).decode()
                token = parse_qs(form, max_num_fields=44).get("token", [""])[0]
                if not compare_digest(token.encode(), nonce.encode()):
                    raise ValueError()
            except (ValueError, UnicodeError):
                self.send_error(403)
                return
            try:
                if self.path=="/restart-helper":
                    if (play_job is not None and play_job.is_alive()) or sleep_timer.remaining() is not None:
                        self.page("Helper restart postponed: finish Play Setup or cancel the active sleep timer first.",desktop=True)
                    else:
                        self.page("Restarting local Elysium helper. Your launcher tab remains open.",desktop=True)
                        restart=True;relaunch=True
                elif self.path=="/setup-pause":
                    if play_job is not None and play_job.is_alive():
                        self.page("Finish Play Setup before repairing Elysium.")
                    else:
                        self.page("Setup helper paused.")
                        restart=True
                elif self.path=="/remote-play-check":
                    import desktop_tools
                    try:
                        result=desktop_tools.remote_play_check(install)
                        self.page("One-time target check completed; no pairing or streaming status was tested.",remote_play=True,target_status=result)
                    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as err:
                        self.page("Target check unavailable: "+str(err),remote_play=True)
                elif self.path in ("/remote-play-save","/remote-play-remove"):
                    import desktop_tools
                    values=parse_qs(form,max_num_fields=44)
                    try:
                        if self.path=="/remote-play-save":
                            msg=desktop_tools.remote_play_save(install,values.get("client",[""])[0],values.get("label",[""])[0],values.get("address",[""])[0])
                        else:msg=desktop_tools.remote_play_remove(install,int(values.get("index",[""])[0]))
                    except (OSError,ValueError,TypeError,KeyError) as err:msg="Remote-play settings unchanged: "+str(err)
                    self.page(msg,remote_play=True)
                elif self.path in ("/library-scan","/library-launch","/library-cover","/library-resume","/library-forget"):
                    try:
                        values=parse_qs(form,max_num_fields=44)
                        if self.path=="/library-forget":
                            smart_library_resume_write(install,None);msg="Last local game forgotten."
                        elif self.path=="/library-resume":
                            recent=smart_library_resume_read(install)
                            if not recent:raise ValueError("No remembered game. Scan and choose a game first.")
                            if recent[0]=="rom":smart_library_launch(recent)
                            else:library_launch(recent,install)
                            smart_library_resume_write(install,recent)
                            msg="Launch requested. Your emulator or game handles any saved progress."
                        elif self.path=="/library-scan":
                            import play_setup
                            folder=values.get("folder",[""])[0].strip()
                            recursive=values.get("recursive",[""])[0]=="1"
                            steam_games,rom_games=library_steam(),smart_library_scan(folder,recursive=recursive)
                            found_games=(rom_games+steam_games) if folder else steam_games
                            if play_setup.flashpoint_ready(install):
                                found_games.insert(0,("flashpoint","Flashpoint Infinity","launcher"))
                            library_items={token_urlsafe(12):g for g in found_games[:GAME_LIMIT]}
                            library_folder,library_ran=folder,True
                            library_recursive,library_covers=recursive,{}
                            msg="Local discovery complete."
                        else:
                            selected=library_items.get(values.get("item",[""])[0])
                            if selected is None:raise ValueError("The selected title is no longer in this scan. Refresh the library.")
                            if self.path=="/library-cover":
                                key=values.get("item",[""])[0]
                                if selected[0]!="rom" or len(library_covers)>=12:raise ValueError("Cover lookup unavailable for this title or cache full; scan again.")
                                art=smart_library_cover(selected,online=True)
                                if art:library_covers[key]=art;msg="Cover found. Review the game below."
                                else:msg="No matching cover found; you can keep a local PNG beside the ROM."
                            else:
                                if selected[0]=="rom":smart_library_launch(selected)
                                else:library_launch(selected,install)
                                msg="Launch requested. The selected desktop client will open."
                                if values.get("remember")==["yes"]:smart_library_resume_write(install,selected)
                                elif smart_library_resume_read(install):smart_library_resume_write(install,None)
                    except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as err:msg="Library action stopped: "+str(err)
                    self.page(msg,library=True)
                elif self.path in ("/appliance-enable","/appliance-disable","/appliance-launch"):
                    import desktop_tools
                    try:
                        if self.path=="/appliance-launch":
                            script=regular(install.root/"desktop_tools.py")
                            flags={"creationflags":subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=="nt" else {"start_new_session":True}
                            subprocess.Popen([sys.executable,str(script),"--appliance"],cwd=install.root,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**flags)
                            msg="Fullscreen launcher requested."
                        else:msg=desktop_tools.appliance_configure(install.root,channel,self.path=="/appliance-enable")
                    except (OSError,ValueError,subprocess.SubprocessError) as err:msg="TV mode unchanged: "+str(err)
                    self.page(msg,appliance=True)
                elif self.path in ("/wol-save","/wol-send","/wol-forget"):
                    import desktop_tools
                    try:
                        if self.path=="/wol-save":
                            values=parse_qs(form,max_num_fields=44)
                            msg=desktop_tools.wol_save(install,values.get("mac",[""])[0],values.get("broadcast",[""])[0],values.get("client",["none"])[0],values.get("show")==["yes"])
                        elif self.path=="/wol-send":msg=desktop_tools.wol_send(install)
                        else:msg=desktop_tools.wol_forget(install)
                    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as err:msg="Wake action stopped. "+str(err)
                    self.page(msg,wol=True)
                elif self.path in ("/idle-download","/idle-import","/idle-remove"):
                    import desktop_tools
                    values=parse_qs(form,max_num_fields=44);scene=values.get("scene",[""])[0]
                    try:
                        if self.path=="/idle-remove":msg=desktop_tools.idle_loop_remove(install,scene)
                        elif values.get("personal")!=["yes"]:raise ValueError("Confirm personal use before downloading or importing.")
                        elif self.path=="/idle-download":msg=desktop_tools.idle_loop_download(install,scene,values.get("format",[""])[0])
                        else:msg=desktop_tools.idle_loop_import(install,scene,values.get("file",[""])[0])
                    except (OSError,ValueError,TypeError,KeyError) as err:msg="Idle animation action stopped: "+str(err)
                    self.page(msg,idle_loops=True,idle_selected=scene)
                elif self.path in ("/lighting-save","/lighting-test","/lighting-remove"):
                    import desktop_tools
                    values=parse_qs(form,max_num_fields=44);scene=values.get("scene",[""])[0]
                    try:
                        if self.path=="/lighting-save":
                            if values.get("consent")!=["yes"]:raise ValueError("Confirm that this is a local-only lighting automation.")
                            msg=desktop_tools.lighting_configure(install,scene,values.get("url",[""])[0])
                        elif self.path=="/lighting-remove":msg=desktop_tools.lighting_configure(install,scene)
                        else:
                            record=desktop_tools.lighting_read(install).get(scene)
                            if not record:raise ValueError("No configured lighting mapping.")
                            msg=desktop_tools.lighting_trigger(install,scene,record["cap"])
                    except (OSError,ValueError,TypeError,KeyError):msg="Lighting action stopped. Verify the local-only webhook URL and configuration."
                    self.page(msg,lighting=True)
                elif self.path=="/audio-action":
                    import desktop_tools
                    values=parse_qs(form,max_num_fields=44)
                    try:msg=desktop_tools.audio_action(values.get("action",[""])[0],values.get("target",[""])[0])
                    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as err:msg="Audio control stopped: "+str(err)
                    self.page(msg,couch=True)
                elif self.path in ("/couch-down","/couch-up","/couch-mute","/couch-sleep","/couch-cancel"):
                    import desktop_tools
                    try:
                        if self.path=="/couch-sleep":
                            if play_job is not None and play_job.is_alive():
                                raise ValueError("Wait for Play Setup to finish before scheduling sleep.")
                            sleep_timer.arm(int(parse_qs(form,max_num_fields=44).get("minutes",[""])[0]))
                            msg=sleep_timer.status
                        elif self.path=="/couch-cancel":
                            sleep_timer.cancel();msg=sleep_timer.status
                        else:
                            msg=desktop_tools.couch_volume(self.path.removeprefix("/couch-") if hasattr(str,"removeprefix") else self.path[7:])
                    except (OSError,ValueError,subprocess.SubprocessError) as err:
                        msg="System control stopped: "+str(err)
                    self.page(msg,couch=True)
                elif self.path in ("/repair-stylesheet","/repair-release","/repair-all"):
                    import desktop_tools
                    try:
                        if play_job is not None and play_job.is_alive():
                            raise ValueError("Wait for Play Setup to finish.")
                        if self.path=="/repair-stylesheet":
                            _,missing=repair_extension_stylesheet(install)
                            msg="Stylesheet checked; existing files were not overwritten. "+("Remaining manifest assets missing: "+", ".join(missing) if missing else "Manifest assets are present.")
                        elif self.path=="/repair-all":msg=desktop_tools.repair_all_missing(install)
                        else:msg=desktop_tools.restore_missing_release_extension(install)
                    except (OSError, ValueError, TypeError, KeyError, zipfile.BadZipFile, AttributeError) as err:
                        msg="Repair stopped. "+str(err)
                    self.page(msg,repair=True)
                elif self.path=="/telemetry-apply":
                    import desktop_tools
                    if channel!="private":
                        self.send_error(403);return
                    try:msg=desktop_tools.upgrade_private_telemetry(install.app,True)
                    except (OSError,ValueError,TypeError,KeyError,SyntaxError) as err:msg="Collector unchanged: "+str(err)
                    self.page(msg,telemetry=True)
                elif self.path in ("/remote-queue-remove","/remote-queue-clear"):
                    import desktop_tools
                    item=parse_qs(form,max_num_fields=44).get("item",[""])[0]
                    if self.path=="/remote-queue-remove" and not re.fullmatch(r"[A-Za-z0-9_-]{8,32}",item):
                        self.page("Invalid queue item.",remote=True)
                    else:
                        desktop_tools.companion_remove_queue(install.app,None if self.path=="/remote-queue-clear" else item,remote_session)
                        self.page("Companion queue updated.",remote=True)
                elif self.path in ("/remote-start","/remote-stop"):
                    import desktop_tools
                    try:
                        if remote_session is not None:remote_session.stop();remote_session=None
                        if self.path=="/remote-start":
                            values=parse_qs(form,max_num_fields=44)
                            lan=values.get("lan",[""])[0].strip()
                            remote_session=desktop_tools.PhoneRemote(install.app,lan,audio=values.get("audio")==["yes"])
                            self.page("Pairing is ready.",remote=True)
                        else:self.page("Phone remote stopped.",remote=True)
                    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as err:
                        self.page("Remote setup stopped. "+str(err),remote=True)
                elif self.path=="/uninstall-confirm":
                    import desktop_tools
                    values=parse_qs(form,max_num_fields=44)
                    if values.get("confirm")!=["yes"]:
                        self.page("Confirm you want to remove this installation.",uninstall=True)
                    elif play_job is not None and play_job.is_alive():
                        self.page("Wait for Play Setup to finish before uninstalling.",uninstall=True)
                    else:
                        try:
                            if remote_session is not None:remote_session.stop();remote_session=None
                            backup=desktop_tools.backup_personalization(install,values.get("filename",[""])[0])
                            try:desktop_tools.appliance_configure(install.root,channel,False)
                            except (OSError,ValueError,subprocess.SubprocessError):pass
                            log=desktop_tools.schedule_uninstall(install,backup)
                            self.page("Backup verified at "+str(backup)+". Removal is scheduled. Close Elysium and this tab. See "+str(log)+" for the result.",uninstall=True)
                            restart=True
                        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as err:
                            self.page("Uninstall stopped. "+str(err),uninstall=True)
                elif self.path in ("/extensions-open","/extension-repair"):
                    import desktop_tools
                    try:
                        if self.path=="/extension-repair":
                            _,missing=repair_extension_stylesheet(install)
                            msg="Stylesheet restored. "+("Still missing: "+", ".join(missing) if missing else "All manifest assets are present.")
                        else:
                            msg="Copy the Brave Extensions address and paste it in Brave’s address bar."
                    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as err:
                        msg="Extension setup stopped. "+str(err)
                    self.page(msg,extensions=True)
                elif self.path in ("/flashpoint-link","/flashpoint-launch"):
                    import play_setup
                    if play_job is not None and play_job.is_alive():
                        self.page("Wait for Play Setup to finish.",flashpoint=True)
                    else:
                        try:
                            if self.path=="/flashpoint-link":
                                log=[]
                                play_setup.link_existing_flashpoint(install,log.append)
                                msg=" ".join(log)
                            else:
                                linked=play_setup.flashpoint_ready(install)
                                if not linked:raise ValueError("No verified launch link; choose Find and link installed Flashpoint first.")
                                folder,exe=linked
                                subprocess.Popen([str(exe)],cwd=exe.parent if os.name=="nt" else folder,
                                                 stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                                msg="Launch requested. Flashpoint is opening on this device."
                        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as err:
                            msg="Flashpoint stopped. "+str(err)
                        self.page(msg,flashpoint=True)
                elif self.path=="/themes-import":
                    import desktop_tools
                    try:
                        msg=desktop_tools.import_franchise_pack(install,parse_qs(form,max_num_fields=44).get("filename",[""])[0])
                    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as err:
                        msg="Import stopped. "+str(err)
                    self.page(msg,themes=True)
                elif self.path in ("/wallpaper-capture","/wallpaper-saved","/wallpaper-manual"):
                    import desktop_tools
                    try:
                        if os.name!="nt":raise ValueError("Wallpaper Engine integration is Windows-only.")
                        if self.path=="/wallpaper-capture":
                            desktop_tools.capture_engine_poster(install.app)
                        else:
                            raw=parse_qs(form,max_num_fields=44).get("path",[""])[0].strip().strip('"')
                            if not raw or len(raw)>2048:raise ValueError("Choose a local project or preview path.")
                            source=Path(raw)
                            if self.path=="/wallpaper-saved" and source not in desktop_tools.engine_saved_choices():
                                raise ValueError("Saved selection changed. Refresh and choose again.")
                            desktop_tools.save_engine_poster(install.app,source)
                        msg="Still imported. Return to Elysium and select Use Wallpaper Engine still."
                    except (OSError,ValueError,subprocess.SubprocessError) as err:
                        msg="No wallpaper changed. "+str(err)
                    self.page(msg,wallpaper=True)
                elif self.path=="/welcome-discover":
                    if channel!="public" or not (install.root/".elysium-welcome.pending").is_file():
                        self.send_error(409);return
                    import desktop_tools
                    values=parse_qs(form,max_num_fields=44,keep_blank_values=True)
                    found,discovery_notes=desktop_tools.discover_express()
                    discovery_ran=True
                    self.page(f"Found {len(found)} local suggestions. Review before adding them.",welcome=True,values=values)
                elif self.path=="/welcome-save":
                    if channel!="public" or not (install.root/".elysium-welcome.pending").is_file():
                        self.send_error(409)
                        return
                    import desktop_tools
                    values=parse_qs(form,max_num_fields=44,keep_blank_values=True)
                    try:
                        poster=False;poster_note=""
                        if os.name=="nt" and values.get("wallengine")==["on"]:
                            try:
                                desktop_tools.capture_engine_poster(install.app)
                                poster=True
                            except (OSError,ValueError,subprocess.SubprocessError) as err:
                                poster_note=" Wallpaper Engine still not imported: "+str(err)
                        selected,extension_help=desktop_tools.seed_profile(install.root,install.app,values,found,wallpaper=poster)
                        shortcut_note=""
                        if values.get("shortcut")==["on"]:
                            try:
                                shortcut_note=" "+desktop_tools.make_shortcut(install.root)
                            except (OSError,ValueError,subprocess.SubprocessError) as err:
                                shortcut_note=" Launcher shortcut needs attention: "+str(err)
                        if selected and (play_job is None or not play_job.is_alive()):
                            import play_setup
                            play_lines.clear()
                            play_job=Thread(target=play_setup.setup,args=(install,play_lines.append),daemon=True)
                            play_job.start()
                        desktop_tools.open_in_brave((install.app/"Elysium.html").as_uri())
                        extension_note=""
                        if extension_help:
                            try:
                                _, missing=repair_extension_stylesheet(install)
                                if missing:
                                    extension_note=" Helper files missing: "+", ".join(missing)+". Open the extension check below."
                                else:
                                    desktop_tools.open_in_brave(origin+"/extensions")
                                    extension_note=" Helper setup instructions opened; use the Brave Extensions address shown below."
                            except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as err:
                                extension_note=" Extension setup needs attention: "+str(err)
                        self.page("Setup saved."+poster_note+shortcut_note+extension_note,welcome=True)
                    except (ValueError,OSError,subprocess.SubprocessError) as err:
                        self.page(str(err),welcome=True,values=values)
                elif self.path in ("/welcome-open","/welcome-extension"):
                    if (install.root/".elysium-welcome.pending").is_file():
                        self.send_error(409);return
                    import desktop_tools
                    if self.path=="/welcome-extension":
                        self.page("Copy the Brave Extensions address and paste it in Brave’s address bar.",extensions=True)
                    else:
                        desktop_tools.open_in_brave((install.app/"Elysium.html").as_uri())
                        self.page("Opened Brave.",welcome=True)
                elif self.path == "/desktop-create":
                    import desktop_tools
                    accent=self.accent(form)
                    try:
                        msg=desktop_tools.make_shortcut(install.root,accent)
                    except (OSError,ValueError,subprocess.SubprocessError) as err:
                        msg="Launcher setup stopped. "+str(err)
                    self.page(msg,desktop=True,accent=accent)
                elif self.path == "/arcade-folder":
                    import starter_arcade
                    starter_arcade.open_folder()
                    self.page("Opened your Starter Arcade games folder.", play=True)
                elif self.path == "/arcade-install":
                    if play_job is None or not play_job.is_alive():
                        import starter_arcade
                        def arcade():
                            try:
                                starter_arcade.setup(play_lines.append)
                            except (OSError, ValueError, zipfile.BadZipFile) as err:
                                play_lines.append(f"Starter Arcade stopped: {err}")
                        play_lines.clear()
                        play_job = Thread(target=arcade, daemon=True)
                        play_job.start()
                    self.page("Starter Arcade download started.", play=True)
                elif self.path == "/play-install":
                    if play_job is None or not play_job.is_alive():
                        import play_setup
                        play_lines.clear()
                        play_job = Thread(target=play_setup.setup, args=(install, play_lines.append), daemon=True)
                        play_job.start()
                    self.page("Package setup started. You can keep using Elysium.", play=True)
                elif self.path == "/check":
                    chosen = None
                    test=install.test_revision
                    # A numbered stable release supersedes the finished v40
                    # testing channel. The user still confirms the install.
                    if test is not None:
                        try:stable_version,stable_asset=latest(channel)
                        except (OSError,ValueError,KeyError,TypeError):stable_version,stable_asset=0,None
                        if stable_version>install.version and stable_asset:
                            version,asset,revision=stable_version,stable_asset,None
                        else:
                            version,asset=latest_test(channel);revision=version
                    else:
                        version,asset=latest(channel);revision=None
                    if version <= (test if revision is not None else install.version):
                        self.page("You’re up to date.")
                    elif not asset:
                        self.page("No compatible update was published for this edition.")
                    else:
                        chosen = (40 if revision is not None else version, asset, revision)
                        title=f"v40 testing build {version}" if revision is not None else f"v{version}"
                        hint=" This leaves the testing channel." if test is not None and revision is None else ""
                        self.page(f"{title} is ready. Close Elysium on your other tabs before installing."+hint,
                                  ("apply", f"Install {title}"))
                elif self.path == "/apply" and chosen:
                    version, (url, digest, size), test_revision = chosen
                    chosen = None
                    data = fetch(url, size)
                    if len(data) != size or not compare_digest(hashlib.sha256(data).hexdigest(), digest):
                        raise ValueError("Update download could not be verified.")
                    package=payload(data,channel,version)
                    names={n for n,content in package.items() if install.dest(n).read_bytes()!=content}
                    native=bool(NATIVE_FILES.intersection(names))
                    if native and play_job is not None and play_job.is_alive():
                        raise ValueError("Let Play Setup finish, then check for updates again.")
                    names=install.apply(data, version, test_revision)
                    native=bool(NATIVE_FILES.intersection(names))
                    title=f"v40 testing build {test_revision}" if test_revision is not None else f"v{version}"
                    self.page(f"Installed {title}. " + ("Reload Elysium. Its local helper will restart automatically; if it does not respond, reopen from the launcher." if native else "Reload Elysium to use it.") + (" Then go to Settings → Browser extensions to reload the existing Helper; do not remove it." if any(n.startswith("Results/") for n in names) else ""))
                    restart=native
                    relaunch=native
                elif self.path == "/rollback":
                    chosen = None
                    if play_job is not None and play_job.is_alive():
                        raise ValueError("Let Play Setup finish before restoring the previous version.")
                    restored=install.rollback()
                    self.page("Restored the prior app files. Reload Elysium; the helper will restart automatically." if restored else "No previous version is available.")
                    restart=restored
                    relaunch=restored
                else:
                    self.send_error(404)
            except HTTPError as err:
                self.page("No GitHub release is available yet." if err.code == 404 else f"GitHub returned HTTP {err.code}. No update installed.")
            except (ValueError, OSError, KeyError, TypeError, zipfile.BadZipFile) as err:
                self.page("Setup stopped. " + str(err) if self.path.startswith("/arcade-") else "Update stopped. " + str(err), play=self.path.startswith("/arcade-"))

    class Server(HTTPServer):
        def get_request(self):
            sock, addr = super().get_request()
            sock.settimeout(5)
            return sock, addr

    if os.name == "nt":
        # Winsock does not use SO_REUSEADDR with POSIX's exclusive bind semantics.
        Server.allow_reuse_address = False
    with Server(("127.0.0.1", port), Handler) as server:
        install = Install(root, channel)
        install.recover()
        import desktop_tools
        try:
            restored=desktop_tools.prepare_personalization_restore(install)
            if restored: print("Personalization prepared from "+str(restored),flush=True)
        except (OSError,ValueError,TypeError,KeyError) as err:
            print("Personalization restore stopped: "+str(err),flush=True)
        try:desktop_tools.wol_marker(install)
        except (OSError,ValueError,TypeError,KeyError) as err:print("Wake Play shortcut unavailable: "+str(err),flush=True)
        import play_setup
        if hasattr(play_setup,"flashpoint_ready"):play_setup.flashpoint_ready(install)
        # Socket readiness wakes us immediately for a request. No per-second idle wake.
        while not restart:
            sleep_timer.expire(play_job is not None and play_job.is_alive())
            due=sleep_timer.remaining()
            # The helper is a local service. It must not silently expire
            # every 12 hours. Idle socket waits consume no polling CPU.
            server.timeout=None if due is None else max(.1,due)
            server.handle_request()
        if remote_session is not None:remote_session.stop()
    return relaunch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", choices=PORTS, default="public")
    args = parser.parse_args()
    root=Path(__file__).resolve().parent
    if serve(root,args.channel):
        # The listening socket has closed before the new helper reads the
        # updated modules. Don't restart after uninstall or setup-pause.
        launcher=regular(root/"start_launcher.py")
        flags={"creationflags":subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=="nt" else {"start_new_session":True}
        try:
            args=[sys.executable,str(launcher),"--no-open"]
            if "--retry-start" in launcher.read_text(encoding="utf-8"):args.append("--retry-start")
            subprocess.Popen(args,cwd=root,stdin=subprocess.DEVNULL,stdout=sys.stdout,stderr=sys.stderr,**flags)
        except (OSError,ValueError) as err:
            print("Helper restart could not start; reopen Elysium from its launcher: "+str(err),flush=True)


if __name__ == "__main__":
    main()
