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
        "Results/results.js", "Results/start.css")),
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

    def restore(self, folder):
        self.directory(folder)
        record = json.loads(regular(folder / "backup.json").read_text())
        if record["channel"] != self.channel:
            raise ValueError("The rollback is for a different edition.")
        for i, name in enumerate(record["files"]):
            self.replace(name,regular(folder / str(i)).read_bytes())
        atomic(self.state / "version", str(record["version"]).encode())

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

    def apply(self, data, version):
        if version <= self.version:
            raise ValueError("Elysium is already on that version or newer.")
        files = payload(data, self.channel, version)
        originals = {n: self.dest(n).read_bytes() for n in files}
        with tempfile.TemporaryDirectory(dir=self.state) as tmp:
            staging = Path(tmp) / "backup"
            staging.mkdir()
            for i, original in enumerate(originals.values()):
                atomic(staging / str(i), original)
            atomic(staging / "backup.json", json.dumps({"version": self.version, "channel": self.channel,
                      "files": list(files)}).encode())
            pending = self.state / "pending"
            os.rename(staging, pending)
            try:
                for name, content in files.items():
                    self.replace(name,content)
                atomic(self.state / "version", str(version).encode())
                last = self.state / "last"
                if last.exists():
                    shutil.rmtree(self.directory(last))
                os.rename(pending, last)
            except BaseException:
                self.recover()
                raise

    def rollback(self):
        last = self.state / "last"
        if not last.exists():
            return False
        os.rename(self.directory(last), self.state / "pending")
        self.recover()
        return True


def serve(root, channel):
    port = PORTS[channel]
    origin = f"http://127.0.0.1:{port}"
    nonce = token_urlsafe(32)
    install = None
    chosen = None
    play_job = None
    play_lines = []
    restart = False
    extension_help = False
    found = []
    discovery_notes = []
    discovery_ran = False

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def page(self, message="", action=None, code=200, play=False, desktop=False, accent="b0e7f0", welcome=False, values=None, wallpaper=False, themes=False, flashpoint=False, extensions=False):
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
                    main='<p>Your first-run setup is complete. Return to the Elysium tab to start using it.</p>'
                    main+=form("welcome-open","Open Elysium")
                    if extension_help:
                        folder=html.escape(str(install.app/"Results"))
                        main+=(f'<h2>Elysium Helper</h2><p>Open Brave Extensions, turn on Developer mode, then select '
                               f'<strong>Load unpacked</strong> and choose <code>{folder}</code>. '
                               'In the extension details, enable <strong>Allow access to file URLs</strong>.</p>')
                        main+='<p><a href="/extensions">Verify or repair Helper files</a></p>'+form("welcome-extension","Open Brave Extensions")
                    if play_lines or (play_job is not None and play_job.is_alive()):
                        main+='<p><a href="/play">View Play software setup progress</a></p>'
            if wallpaper:
                undo=""
                if os.name=="nt":
                    main=form("wallpaper-capture","Import current Wallpaper Engine still")
                    main+='<p>Keep Wallpaper Engine running and choose the wallpaper there. Then import or refresh its still here. Return to Elysium and select <strong>Use Wallpaper Engine still</strong>.</p>'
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
            if extensions:
                undo=""
                try:
                    folder,missing=extension_status(install)
                    main=(f'<p>Load the Elysium Helper folder: <code>{html.escape(str(folder))}</code></p>'
                          '<p>In Brave, enable Developer mode, select <strong>Load unpacked</strong>, and choose that folder. '
                          'Then enable <strong>Allow access to file URLs</strong> in the extension details. If it is already installed, use Reload instead.</p>')
                    if missing:
                        main+='<p>Missing extension assets: '+html.escape(", ".join(missing))+'</p>'
                        if "start.css" in missing:
                            main+=form("extension-repair","Restore missing stylesheet")
                    else:
                        main+='<p>All manifest-referenced files are present.</p>'
                    main+=form("extensions-open","Open Brave Extensions")
                except (OSError,ValueError,TypeError,KeyError) as err:
                    main='<p>Extension check: '+html.escape(str(err))+'</p>'+form("extensions-open","Open Brave Extensions")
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
            heading = "Browser extensions" if extensions else "Flashpoint Infinity" if flashpoint else "Franchise themes" if themes else "Wallpaper sources" if wallpaper else "Welcome to Elysium" if welcome else "Elysium Launcher Setup" if desktop else ("Elysium Play Setup" if play else "Elysium Updates")
            label = "Private edition (shared components only)" if channel == "private" else "Public edition"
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
                    '@media(max-width:600px){.shortcut{grid-template-columns:1fr}}code{overflow-wrap:anywhere}</style>'
                    f'<main><h1>{heading}</h1><p>{label} · v{install.version}</p>'
                    f'<p>Install: {html.escape(str(install.root))}</p>'
                    f'<p role="status">{html.escape(message)}</p>{main}{undo}'
                    + ('' if (desktop or welcome or wallpaper or themes or flashpoint or extensions) else '<p>Updates leave browser data and local configuration alone. After installing, reload Elysium.</p>') + '</main>').encode()
            self.send_response(code)
            for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body))),
                         ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                         ("Referrer-Policy", "same-origin"), ("Content-Security-Policy",
                          "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def good_host(self):
            return self.headers.get("Host") == f"127.0.0.1:{port}"

        def do_GET(self):
            u = urlsplit(self.path)
            if not self.good_host() or u.path not in ("/", "/play", "/desktop", "/welcome", "/wallpaper", "/themes", "/flashpoint", "/extensions"):
                self.send_error(404)
                return
            accent = self.accent(u.query)
            self.page(play=u.path=="/play",desktop=u.path=="/desktop",accent=accent,welcome=u.path=="/welcome",wallpaper=u.path=="/wallpaper",themes=u.path=="/themes",flashpoint=u.path=="/flashpoint",extensions=u.path=="/extensions")

        @staticmethod
        def accent(value):
            try:
                a=parse_qs(value,max_num_fields=2).get("accent",[""])[0]
            except ValueError:
                a=""
            return a.lower() if re.fullmatch(r"[0-9a-fA-F]{6}",a) else "b0e7f0"

        def do_POST(self):
            nonlocal chosen, play_job, restart, extension_help, found, discovery_notes, discovery_ran
            if not self.good_host() or self.headers.get("Origin") != origin:
                self.send_error(403)
                return
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n < (12000 if self.path in ("/welcome-save","/welcome-discover") else 512):
                    raise ValueError()
                form = self.rfile.read(n).decode()
                token = parse_qs(form, max_num_fields=44).get("token", [""])[0]
                if not compare_digest(token.encode(), nonce.encode()):
                    raise ValueError()
            except (ValueError, UnicodeError):
                self.send_error(403)
                return
            try:
                if self.path in ("/extensions-open","/extension-repair"):
                    import desktop_tools
                    try:
                        if self.path=="/extension-repair":
                            _,missing=repair_extension_stylesheet(install)
                            msg="Stylesheet restored. "+("Still missing: "+", ".join(missing) if missing else "All manifest assets are present.")
                        else:
                            desktop_tools.open_in_brave("brave://extensions")
                            msg="Brave Extensions opened."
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
                elif self.path=="/wallpaper-capture":
                    import desktop_tools
                    try:
                        desktop_tools.capture_engine_poster(install.app)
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
                                    desktop_tools.open_in_brave("brave://extensions")
                                    extension_note=" Brave Extensions opened; load the folder shown below."
                            except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as err:
                                extension_note=" Extension setup needs attention: "+str(err)
                        self.page("Setup saved."+poster_note+extension_note,welcome=True)
                    except (ValueError,OSError,subprocess.SubprocessError) as err:
                        self.page(str(err),welcome=True,values=values)
                elif self.path in ("/welcome-open","/welcome-extension"):
                    if (install.root/".elysium-welcome.pending").is_file():
                        self.send_error(409);return
                    import desktop_tools
                    desktop_tools.open_in_brave("brave://extensions" if self.path=="/welcome-extension" else (install.app/"Elysium.html").as_uri())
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
                    version, asset = latest(channel)
                    if version <= install.version:
                        self.page("You’re up to date.")
                    elif not asset:
                        self.page("No compatible update was published for this edition.")
                    else:
                        chosen = (version, asset)
                        self.page(f"Version {version} is ready. Close Elysium on your other tabs before installing.",
                                  ("apply", f"Install v{version}"))
                elif self.path == "/apply" and chosen:
                    version, (url, digest, size) = chosen
                    chosen = None
                    data = fetch(url, size)
                    if len(data) != size or not compare_digest(hashlib.sha256(data).hexdigest(), digest):
                        raise ValueError("Update download could not be verified.")
                    names=payload(data,channel,version)
                    native=bool(NATIVE_FILES.intersection(names))
                    if native and play_job is not None and play_job.is_alive():
                        raise ValueError("Let Play Setup finish, then check for updates again.")
                    install.apply(data, version)
                    self.page(f"Installed v{version}. " + ("Reopen Elysium from its launcher to restart the helper." if native else "Reload Elysium to use it."))
                    restart=native
                elif self.path == "/rollback":
                    chosen = None
                    if play_job is not None and play_job.is_alive():
                        raise ValueError("Let Play Setup finish before restoring the previous version.")
                    restored=install.rollback()
                    self.page("Restored the prior app files. Reopen Elysium from its launcher." if restored else "No previous version is available.")
                    restart=restored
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
        import play_setup
        if hasattr(play_setup,"flashpoint_ready"):play_setup.flashpoint_ready(install)
        # Socket readiness wakes us immediately for a request. No per-second idle wake.
        until = time.monotonic() + 12 * 60 * 60
        while not restart:
            remaining=until-time.monotonic()
            if remaining<=0 and not (play_job is not None and play_job.is_alive()):
                break
            server.timeout=max(1,remaining) if remaining>0 else 15
            server.handle_request()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", choices=PORTS, default="public")
    args = parser.parse_args()
    serve(Path(__file__).resolve().parent, args.channel)


if __name__ == "__main__":
    main()
