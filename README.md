# Elysium
A local, couch-friendly Windows and Linux launcher for Watch, Play and an optional Work tab.
No server, account, telemetry, or package install is needed to open the launcher.

## Quick install

**Already have a customized or private Elysium?** The commands below install a separate public copy. They do not import personal settings, Work nodes, private themes or artwork, or browser history. Keep opening your existing `Elysium.html` at its original path in the same browser profile. Use **Check for updates** in that install for compatible updates; export/import tabs only if you intend to move the tab layout to another install.

These commands download the current public GitHub build. No ZIP to download
first. They create `Elysium-TV` under your home folder, start the launcher,
and will not overwrite an existing install. Use the in-app updater instead
for subsequent compatible releases.

### Windows (PowerShell)

```powershell
$ErrorActionPreference='Stop'; $d=Join-Path $HOME 'Elysium-TV'; if(Test-Path -LiteralPath $d){throw "Already exists: $d"}; $t=Join-Path $HOME ('.elysium-'+[guid]::NewGuid()); New-Item -ItemType Directory -Path $t | Out-Null; try { $z=Join-Path $t 'elysium.zip'; Invoke-WebRequest -UseBasicParsing 'https://github.com/p0rkm4th/elysium-launcher/archive/refs/heads/main.zip' -OutFile $z; Expand-Archive -LiteralPath $z -DestinationPath $t; $s=Join-Path $t 'elysium-launcher-main'; if(!(Test-Path -LiteralPath "$s/Elysium/Elysium.html" -PathType Leaf)){throw 'Invalid Elysium ZIP'}; [IO.Directory]::Move($s,$d); Start-Process -FilePath "$d/Open-Elysium-Windows.cmd" } finally { Remove-Item -LiteralPath $t -Recurse -Force }
```

### Linux (Bash; requires curl, unzip and xdg-open)

```bash
bash -c 'set -e; d="$HOME/Elysium-TV"; [ ! -e "$d" ] && [ ! -L "$d" ] || { echo "Already exists: $d"; exit 1; }; t=$(mktemp -d "$HOME/.elysium-XXXXXX"); trap "rm -rf -- \"$t\"" EXIT; curl -fLsS --proto "=https" "https://github.com/p0rkm4th/elysium-launcher/archive/refs/heads/main.zip" -o "$t/elysium.zip"; unzip -tq "$t/elysium.zip"; unzip -q "$t/elysium.zip" -d "$t"; s="$t/elysium-launcher-main"; test -f "$s/Elysium/Elysium.html"; mv -nT -- "$s" "$d"; test ! -d "$s"; sh "$d/open-elysium-linux.sh"'
```

Alternatively, select **Code → Download ZIP**, extract the whole ZIP, then
open the included Windows or Linux launcher. No Python is required just to open
Elysium; the in-app updater and Play setup use Python 3. Use [Windows setup](WINDOWS.md)
or the [Play setup guide](PLAY.md) for local games. For guided setup, tab
imports, or an optional Work tab, use `python3 install.py` from the extracted
source, with `--work`, `--backup /path/to/tabs.json`, or `--target /path/to/Elysium`.

## Companion extension (optional)
1. Open `brave://extensions` or `chrome://extensions`.
2. Enable Developer mode, select **Load unpacked**, and select the **installed**
   `Elysium/Results` folder. In extension Details, **Allow access to file URLs**.
3. Refresh Elysium. Open the extension toolbar icon, enable History, open
   **Playback tracking**, and turn on the services you want. Reload an existing
   player tab once after changing permissions.

**Recently Watched** and **Most Watched** contain only named detected plays or
titles you explicitly marked watched; plain launches are under **Opened**.
Automatic capture is best-effort for regular browser YouTube, Netflix and the
Hulu/Prime Video pilots. Watch on a named title page for about a minute on
Netflix/Hulu/Prime and consult the per-service status. Prime needs player-provided
metadata; most short previews are intentionally skipped. Regular YouTube uses
a duration-sensitive threshold. The YouTube TV shortcut is unchanged, but the
TV interface does not provide reliable automatic capture. Other providers, apps
on other devices, and private player frames are not automatically tracked. Use
**Mark a title watched** with a direct title link as a fallback. History is stored
in this browser profile and is never sent to Elysium or bundled with an export.

Search uses Google and Yandex only when submitted. The optional extension
changes the layout on Elysium-tagged search pages; it does not alter normal
searches. Accounts, media access, and subscriptions stay with each provider.

## Save and restore
Use ⚙ **Settings → Export all tabs** for one JSON file or select a tab and
export it alone. Import from Settings or during setup; single-tab imports
replace only that tab. Keep the file private if it contains node addresses.
Backups include enabled Work state, shortcut names and sanitized addresses, and
supported display settings. They do not include browser history, account data,
credentials, guest Wi-Fi, or private wallpaper files. Work links are not a
network-discovery or remote execution feature.

This distribution deliberately omits private infrastructure, monitoring scripts,
provider artwork, franchise wallpapers, and personal backups. Watch and Play use
the same default apps and launch targets with lightweight local artwork.
The Underworld idle scene has its own original art and follows the selected palette.

## Local verification
```sh
node tests/profile.cjs
node tests/history.cjs
python3 tests/windows_clients_test.py
```
For layout and launcher checks, install Playwright in your test environment,
then run `node tests/browser.cjs /path/to/installed/Elysium`.
The browser test uses local fixtures, not a streaming login.

Play has a separate search bar for ROM-hack patches, homebrew releases, and
emulator documentation. It points to project and catalog pages; it does not
fetch game files or alter Watch history.

**JoTo Party** opens its official free TV game lobby. Guests scan the on-screen
QR code and join from their phones. **Flashpoint** opens a launcher card.
Download and extract Linux Infinity from Flashpoint Archive, then register it
once from your installed Elysium folder:
`python3 setup-flashpoint.py /path/to/extracted/Flashpoint`.
For Windows, see [Windows setup](WINDOWS.md). Elysium does not bundle Flashpoint or download any games itself.

### App grid

Equal-length rows are preferred when the tiles remain comfortably sized.
When the count does not divide evenly, rows differ by at most one tile and the
shorter rows are centered. The tile grid responds to window size without polling;
an unusually short window or large catalog can scroll vertically.

To verify with Playwright installed and a clean launcher at `/path/to/Elysium`:
`node tests/grid.cjs /path/to/Elysium`. Optionally set `ELYSIUM_TEST_BROWSER`
to a local Chromium executable.

Watch, Play and Work share the sizing algorithm and a clear-glass bevel and a centered, compact dock.
Watch and Play have pixel-matched tile bounds whenever their counts match.

### Staying current

Open Elysium using the included Windows or Linux launcher and choose **Settings → Check for updates**. The optional Python updater installs a compatible GitHub Release without moving your app or replacing your profile. See [Updates and rollback](UPDATE.md).

### Play setup

Use **Settings → Set up Play apps** to install and link the supported local
clients from WinGet or stable Flathub. See [Play setup](PLAY.md) for browser
tiles, Flashpoint, console pairing, and the optional nine-game Starter Arcade.
