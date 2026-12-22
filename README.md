# Elysium
A local, couch-friendly Windows and Linux launcher for Watch, Play and an optional Work tab.
No server, account, telemetry, or package install is needed to open the launcher.

## Quick install

**Already have a customized or private Elysium?** The commands below install a separate public copy. They do not import personal settings, Work nodes, private themes or artwork, or browser history. Keep opening your existing `Elysium.html` at its original path in the same browser profile. Use **Check for updates** in that install for compatible updates; export/import tabs only if you intend to move the tab layout to another install.

These commands download the current public build, verify Brave is available,
and then create `Elysium-TV` under your home folder. If Brave is missing,
setup installs the trusted WinGet package on Windows or the stable Flathub
package on Linux. If Linux has neither Brave nor Flatpak, setup stops before
writing the install. An existing browser or default browser choice is not
replaced. Setup needs Python 3.9+, and Linux needs curl and unzip.

### Windows (PowerShell)

```powershell
$ErrorActionPreference='Stop'; $p=(Get-Command python.exe -All -ErrorAction SilentlyContinue | Where-Object {$_.Source -notlike '*\WindowsApps\*'} | Select-Object -First 1).Source; if(!$p){$p=Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'; if(!(Test-Path -LiteralPath $p)){winget install --id Python.Python.3.13 --exact --source winget --scope user --accept-source-agreements}; if(!(Test-Path -LiteralPath $p)){throw 'Python installation did not complete'}}; $t=Join-Path $env:TEMP ('elysium-'+[guid]::NewGuid()); New-Item -ItemType Directory $t | Out-Null; try { $z=Join-Path $t 'elysium.zip'; Invoke-WebRequest -UseBasicParsing 'https://github.com/p0rkm4th/elysium-launcher/archive/refs/heads/main.zip' -OutFile $z; Expand-Archive -LiteralPath $z -DestinationPath $t; & $p "$t\elysium-launcher-main\install-public.py"; if($LASTEXITCODE -ne 0){throw 'Elysium setup stopped; see above'} } finally { Remove-Item -LiteralPath $t -Recurse -Force }
```

### Linux (Bash)

```bash
bash -c 'set -e; t=$(mktemp -d); trap "rm -rf -- \"$t\"" EXIT; curl -fLsS --proto "=https" "https://github.com/p0rkm4th/elysium-launcher/archive/refs/heads/main.zip" -o "$t/elysium.zip"; unzip -q "$t/elysium.zip" -d "$t"; cd "$t/elysium-launcher-main"; python3 install-public.py "$@"' _
```

### Already on public v34?

Use **Settings → Check for updates** as usual to try the v35 theme-matched
favicon update. The v34 updater can only replace existing browser files.
To add the new desktop launcher, follow [the one-time v35 launcher upgrade](UPDATE.md#v35-launcher-upgrade).
It keeps the app path and profile untouched. Do not target a private install
with the public setup scripts.

### First-run setup

A fresh install opens **Welcome to Elysium** in Brave. Choose a base theme,
leave Work hidden or enable it, and add up to three shortcuts. The optional
Play step installs and links supported clients for you. The optional Helper
step is selected by default: the installer checks the included extension,
opens Brave Extensions and shows the exact folder to load. Brave requires
you to approve Load unpacked and enable file access; tracking stays opt-in.
Skip either add-on and set it up later. No LAN probing or account credentials are needed.

**Settings → Set up Work tab** is a guided editor for homelab dashboards.
It offers generic icons for servers, NAS, VMs, containers, routing, monitoring,
local AI, media, and more. Enter your own dashboard URLs; the wizard shows
a review and adds only new addresses. Work setup and imported tabs stay local.

### Make a launcher

In Brave, open **Settings → Set up launcher**. On Windows, create or refresh
the **Elysium** desktop shortcut with the active theme's accent. On Linux,
create the `elysium` command in `~/.local/bin`. Both start the local helper
and open Brave in the background, keeping your existing Brave profile.
The browser favicon changes immediately when you choose a theme.
See [Brave's Linux installation guidance](https://brave.com/linux/) if you
prefer a native package over Flatpak.

## Companion extension (optional)
1. Choose **Settings → Browser extensions** (Personal: **System**), then **Open Brave Extensions**. The local setup page checks the manifest files and can restore the missing legacy stylesheet. Alternatively, type `brave://extensions` or `chrome://extensions` into your browser.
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

### Express discovery (during public setup)

Choose **Find nodes and advertised services** in the first-run wizard if
you want suggestions. It reads your existing Tailscale client inventory and
asks the LAN for standard DNS-SD HTTP/HTTPS advertisements. It's optional,
does not sweep ports or check logins, and only adds selected shortcuts.
An advertised dashboard may still need sign-in in Brave. Unadvertised
services can always be entered by URL.

Elysium does not ask for SSH passwords, log into discovered hosts, or install
their keys. Use your existing OpenSSH workflow for SSH keys on hosts you
administer; dashboards do not need SSH key access.

### Surface textures

**Theme → Texture** lets you use an original dark Aero, matte, industrial, or retro surface with any palette. See [the finish guide](TEXTURES.md).

### Franchise-inspired palettes

Search or filter the Theme picker for 287 franchise-inspired palettes spanning 24 groups (at least 10 each). [Browse optional wallpaper sources](THEME-SOURCES.md). The public release contains palettes, not third-party wallpaper files.

Personal editions can import the downloaded franchise collection under **Settings → System → About Elysium → Import franchise collection** with the current native helper. This is a local import, not a public release of third-party artwork.
