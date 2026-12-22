# Elysium
A local, couch-friendly Windows and Linux launcher for Watch, Play and an optional Work tab.
No server, account, telemetry, or package install is needed to open the launcher.

## v40 testing (opt-in only)

The public stable release is still v40. Test builds retain that app version and have a separate numbered test revision. [Download the v40 testing ZIP](https://github.com/p0rkm4th/elysium-launcher/archive/refs/heads/v40-testing.zip). Extract it and run **Setup-Elysium-Windows.cmd** or `bash Setup-Elysium-Linux.sh`. This is the one-time opt-in; it also updates your existing install in place. Thereafter **Settings → Check for updates** reads the testing branch, verifies the package hash and edition, and installs newer test revisions without changing your profile. Both public and personal installations keep their own configuration. If both folders exist, setup targets Elysium-TV; use the Linux script with `--personal-folder` or Python `install-public.py --personal-folder` on Windows for the alternate folder.

Reload your existing Elysium Helper in Brave when prompted. Do not uninstall it: that may remove its history. First-time extension installation still requires Brave's own approval. Test builds are not stable releases and stable users never see them automatically.

## Quick install

**Already have a customized or private Elysium?** The commands below install a separate public copy. They do not import personal settings, Work nodes, private themes or artwork, or browser history. Keep opening your existing `Elysium.html` at its original path in the same browser profile. Use **Check for updates** in that install for compatible updates; export/import tabs only if you intend to move the tab layout to another install.

These commands download the current public build, verify Brave is available,
and then create `Elysium-TV` under your home folder. If Brave is missing,
setup installs the trusted WinGet package on Windows or stable Flathub
package on Linux. It attempts to bootstrap missing WinGet/Flatpak and the
installer prerequisites. Your OS may request approval. Existing browser profiles
and the default browser are not replaced. Rerunning setup updates compatible app files in place or repairs the same version. It backs up replaced files and preserves local profiles, custom artwork, history and private Work configuration. It never downgrades a newer install.

### Windows (recommended: double-click setup)

1. [Download the Elysium ZIP](https://github.com/p0rkm4th/elysium-launcher/archive/refs/heads/main.zip).
2. Right-click the ZIP and choose **Extract All**.
3. Open the extracted folder and double-click **Setup-Elysium-Windows.cmd**.
4. Approve prerequisite installation if Windows asks, then follow the welcome wizard in Brave. Choose **Quick start (recommended)** if you are unsure.

Already installed? Run the same setup to update or repair the existing installation without changing personal data. The Helper guide opens automatically; reload any existing extension instead of removing it.
The setup window stays open if an error needs your attention. No need to copy a
terminal command or install Python manually under normal supported conditions.
The optional browser Helper still requires Brave's own permission prompts.

### Windows (alternative: PowerShell)

```powershell
$ErrorActionPreference='Stop'; $p=(Get-Command python.exe -All -ErrorAction SilentlyContinue | Where-Object {$_.Source -notlike '*\WindowsApps\*'} | Select-Object -First 1).Source; if(!$p){$py=Get-Command py.exe -ErrorAction SilentlyContinue; if($py){$p=(& $py.Source -3 -c 'import sys; print(sys.executable)' 2>$null | Select-Object -Last 1)}}; if($p -and (Test-Path -LiteralPath $p)){& $p -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)';if($LASTEXITCODE -ne 0){$p=$null}}; if(!$p -or !(Test-Path -LiteralPath $p)){if(!(Get-Command winget.exe -ErrorAction SilentlyContinue)){try{Add-AppxPackage -RegisterByFamilyName -MainPackage Microsoft.DesktopAppInstaller_8wekyb3d8bbwe}catch{}; if(!(Get-Command winget.exe -ErrorAction SilentlyContinue)){$a=Join-Path $env:TEMP ('elysium-appinstaller-'+[guid]::NewGuid()+'.msixbundle');try{Invoke-WebRequest -UseBasicParsing 'https://aka.ms/getwinget' -OutFile $a;$sig=Get-AuthenticodeSignature -LiteralPath $a;if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '(^|,\s*)CN=Microsoft Corporation(,|$)'){throw 'App Installer signature verification failed'};Add-AppxPackage -Path $a}finally{Remove-Item -LiteralPath $a -Force -ErrorAction SilentlyContinue}}}; $w=Get-Command winget.exe -ErrorAction SilentlyContinue; if(!$w){throw 'Install App Installer from Microsoft Store, then retry'}; & $w.Source install --id Python.Python.3.13 --exact --source winget --scope user --accept-source-agreements; $p=Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe';if(!(Test-Path -LiteralPath $p)){throw 'Python installation did not complete'}}; $t=Join-Path $env:TEMP ('elysium-'+[guid]::NewGuid()); New-Item -ItemType Directory $t | Out-Null;try{$z=Join-Path $t 'elysium.zip';Invoke-WebRequest -UseBasicParsing 'https://github.com/p0rkm4th/elysium-launcher/archive/refs/heads/main.zip' -OutFile $z;Expand-Archive -LiteralPath $z -DestinationPath $t;& $p "$t\elysium-launcher-main\install-public.py";if($LASTEXITCODE -ne 0){throw 'Elysium setup stopped; see above'}}finally{Remove-Item -LiteralPath $t -Recurse -Force}
```

### Linux (download and run setup)

1. [Download the Elysium ZIP](https://github.com/p0rkm4th/elysium-launcher/archive/refs/heads/main.zip) and extract it.
2. Open the extracted folder in a terminal (usually right-click → Open Terminal Here).
3. Run `bash Setup-Elysium-Linux.sh` and choose **Quick start (recommended)** in Brave.

### Linux (alternative: Bash one-liner)

```bash
bash -c 'set -e; if ! command -v python3 >/dev/null || ! command -v curl >/dev/null || ! command -v unzip >/dev/null; then echo "Installing Python, curl and unzip (system approval may be required)"; elevate=(); if [ "$(id -u)" -ne 0 ]; then elevate=(sudo); fi; if command -v pacman >/dev/null; then "${elevate[@]}" pacman -S --needed python curl unzip; elif command -v apt-get >/dev/null; then "${elevate[@]}" apt-get install -y python3 curl unzip; elif command -v dnf >/dev/null; then "${elevate[@]}" dnf install -y python3 curl unzip; elif command -v zypper >/dev/null; then "${elevate[@]}" zypper install -y python3 curl unzip; else echo "Install Python 3.9+, curl and unzip with your package manager."; exit 1; fi; fi; t=$(mktemp -d); trap "rm -rf -- \"$t\"" EXIT; curl -fLsS --proto "=https" "https://github.com/p0rkm4th/elysium-launcher/archive/refs/heads/main.zip" -o "$t/elysium.zip"; unzip -q "$t/elysium.zip" -d "$t"; cd "$t/elysium-launcher-main"; python3 install-public.py "$@"' _
```

### Already on public v34?

Use **Settings → Check for updates** as usual to try the v35 theme-matched
favicon update. The v34 updater can only replace existing browser files.
To add the new desktop launcher, follow [the one-time v35 launcher upgrade](UPDATE.md#v35-launcher-upgrade).
It keeps the app path and profile untouched. Do not target a private install
with the public setup scripts.

### First-run setup

A fresh install opens **Welcome to Elysium** in Brave. Choose **Quick start (recommended)** to open the default launcher and create a shortcut without optional installs. Or customize setup: choose a base theme,
leave Work hidden or enable it, and add up to three shortcuts. The optional
Play step installs and links supported clients for you. The optional Helper
step is selected by default: the installer checks the included extension,
opens the Helper setup guide with a copyable Brave Extensions address and the exact folder to load. Brave requires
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
1. Choose **Settings → Browser extensions** (Personal: **System**), then **Copy Brave Extensions address**. Press Ctrl+L, paste, and Enter (leave fullscreen with F11 if needed). The local setup page checks the manifest files and can restore the missing legacy stylesheet. Brave blocks direct opening of its protected extension manager by external programs. Once Helper is installed, its toolbar popup also offers **Manage Elysium Helper** to directly open its extension details using the browser’s own API.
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

Play has a separate search bar for full-game ROMs and ROM hacks, with dedicated
Full game ROMs, ROM hacks, Homebrew and Emulator guides filters. The first two
combined/full-game searches cover the wider web, not only patch communities.
Results link to resource pages; Elysium does not fetch game files or alter Watch
history. Use downloads you are authorized to obtain.

**JoTo Party** opens its official free TV game lobby. Guests scan the on-screen
QR code and join from their phones. **Flashpoint** opens a launcher card.
Download and extract Linux Infinity from Flashpoint Archive, then register it
once from your installed Elysium folder:
`python3 setup-flashpoint.py /path/to/extracted/Flashpoint`.
For Windows, see [Windows setup](WINDOWS.md). Elysium does not bundle Flashpoint or download any games itself.

### App grid

Channel Surfer and Peacock coexist in the default Watch catalog. Peacock starts the second Tablet page; prior custom Peacock links and watch history are preserved. Custom Channel Surfer lineups are managed by the external service.

The default Tablet layout uses at most five columns and two rows on a TV.
Every page contains at most ten apps, in usage order. Larger catalogs have
left/right page arrows, Page Up/Down, touch swipes, and D-pad navigation across
row edges. A final partial page appends apps from the preceding page to fill ten slots, without cloning the underlying apps or usage/history entries. Narrow viewports use
a responsive arrangement; extremely short windows can still scroll within a
page. XMB, Dashboard and Workstation Dock retain their own uncapped layouts.
The grid responds to window size without polling.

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

**Theme → Texture** provides 82 original finishes across Core, Handheld, Player, Desktop heritage, Console heritage and Game interfaces. Dark Aero stays the default; textures remain independent of palette and wallpaper. **Layout** offers Tablet, Cross Media (XMB-inspired), Console Dashboard (Xbox-inspired), and Workstation Dock (Window Maker-inspired). **Quick look** optionally pairs a layout and texture together while retaining the wallpaper and color palette. See [the finish guide](TEXTURES.md).

### Franchise-inspired palettes

Search or filter the Theme picker for 287 franchise-inspired palettes spanning 24 groups (at least 10 each). [Browse optional wallpaper sources](THEME-SOURCES.md). The public release contains palettes, not third-party wallpaper files.

Personal editions can import the downloaded franchise collection under **Settings → System → About Elysium → Import franchise collection** with the current native helper. This is a local import, not a public release of third-party artwork.

### Controllers

Connect a USB or Bluetooth controller in your operating system, then press a
button while Elysium is focused. Standard gamepads use the directional pad or
left stick, primary button to select and secondary button to go back.
For a controller the browser exposes without standard mapping, open
**Settings → Controller setup** (Personal: **System**) and map six directions
and actions once. No vendor-specific driver is installed by Elysium.
Unrecognised hardware must first be supported by your OS and browser.

### Clean uninstall and restore

In **Settings → About Elysium**, choose **Export settings & uninstall**. Save
the exported JSON to Downloads, review the native removal page, then choose
**Back up & remove Elysium**. The launcher saves an edition-scoped local backup
under `~/.elysium-backups` before removing the standard Elysium folder.
Close the launcher and check the backup's uninstall-status.txt for confirmation.
Reinstalling the same edition at the original path automatically prepares
the saved settings and raster artwork. Personal backups are never imported into public installs. If a matching
personal backup is found, setup restores the private edition from your original
local `Elysium-Private-TV.zip` in Downloads and refreshes the shared code. If that source ZIP has changed or was not present during backup, setup asks you
to confirm it first. If you intentionally want a public copy instead, run
setup with `--public-only`. Brave, streaming sign-ins, game software, saves outside
the Elysium folder and shared game links are kept. The backup may contain
private service addresses; do not share it.

### Continue watching and playing

The optional Elysium Helper provides exact title links and a unified Resume
view and a single latest-session card across Watch and Play, with observed player position where
available. YouTube resumes using its supported timestamp link; other services
manage playback resume themselves. Open-web return links are not counted as
watched. Play shortcuts reopen the app or client; they do not claim to know
a game's save position. No additional browser permissions are requested and
tracking remains device-local and opt-in. In the local game library, optionally remember the exact last launched installed game. The latest-session card can then reopen it (the game or emulator handles saves). Forget it from Local game library. Native remembering is separate from browser history and disabled until selected.

### Couch keyboard and phone remote

With a controller connected, the keyboard icon appears in the dock. Use it
for Watch or Play search, or select a search field with a supported controller.
In Settings, choose **Phone remote** and **Start phone remote and display QR**.
Scan on a phone connected to the same trusted home LAN, then return the TV to
the Elysium tab. The remote navigates Elysium and manages its local queue. It can optionally control system audio only when explicitly enabled while pairing. It uses a random pairing
token expiring in ten minutes, and is off by default. It opens no firewall
or public port forwarding. Guest-network isolation or an OS firewall can
prevent pairing; no security setting is changed automatically. Stop the
remote in Settings whenever you like.

### Living city and personal Command Center

The optional living-city lights in the public edition show recent local
launcher opens only; they never imply remote services are healthy. The
personal edition's Work tab includes a read-only Haunt Command Center
using the existing local monitoring snapshot. It shows reported aggregate
request activity, service states and snapshot freshness. Optional collector
settings retain a local backup and expose only node fields already provided
by the existing fleet response; restart the existing collector normally to
pick up that patch. GPU and agent data are marked unreported unless the
snapshot actually supplies them. No private endpoint or personal inventory
is included in the public distribution.

### Couch controls, calibration and repair

Hold **Start/Menu** on a standard gamepad for about one second, or press
**Ctrl+Alt+E** in Elysium to open Quick Controls. A custom-mapped controller can
learn a spare button from Settings → TV & controller calibration (private:
System). The same panel lets you adjust the TV safe area, interface scale and
stick dead zone; save or reset the calibration without changing your artwork
or layout. Existing private standard-controller handling retains its original
stick threshold; custom mapped controllers use the adjustable threshold.
The public first-run wizard offers calibration when initially launching the
app. Existing installs can calibrate through Settings at any time.

Volume & sleep timer opens the local launcher helper. Adjust system volume,
mute, or explicitly start a 15/30/60/90/120-minute system sleep timer. The
timer continues while you use other browser tabs, is cancellable from the
same panel, and is cancelled if the helper restarts or Play Setup is running
when it expires. OS-level sleep must be supported and permitted; the helper
does not elevate privileges. Browser-only opening of the HTML does not start
the native helper.

Adaptive motion now reduces the visible city canvas quality only after
sustained slow render timings, and can recover to normal quality after a
healthy interval. Explicit low/full/still and system reduced-motion settings
remain respected; no new background animation loop is introduced.

**Settings → Repair Center** checks launcher and extension files, bundled
helper version, the last update state, and the current Play Setup session.
The one-click Repair missing files option restores only missing, allowed launcher and helper files from a hash-verified matching stable or numbered test build, or restores the known missing stylesheet.
It does not alter existing customizations or approve browser permissions.

### Sourced franchise idle animations

Idle Studio includes eighteen sourced franchise selections, in addition to
the existing original pixel scenes. Twelve are downloadable individually
from [Sweezy Wallpapers](https://sweezy-wallpapers.com/) for personal use
(GIF or efficient 1080p MP4). Six further creator/catalog links cover
Castlevania, Metroid, Skyrim, Silent Hill, Cult of the Lamb and a Ghibli artist
pack; download from the source and import an ordinary local GIF/MP4.
Choose an **Online franchise** idle scene, then **Install / manage sourced
animations**, and download or import only that selection. Playback is local
and requires no network once installed. No third-party media is included in
the app, update archives or personalization exports. Motion pauses or becomes
a still frame when hidden or reduced-motion is selected. Source artists retain
their rights; use these files only as permitted by their respective sources.

### Activity scenes and system audio

In **Settings → Activity scenes**, enable Movie Night, Game Night or Work Mode,
choose a theme, texture, layout and optional existing app, then save. Enabled
scene shortcuts appear in Couch Quick; run one to apply its choices. Work
Mode requires the optional Work tab. No scene is run automatically.

Optionally configure a separate local-only [Home Assistant lighting webhook](https://www.home-assistant.io/triggers/webhook/)
for each scene in Configure lighting. Use a private LAN IPv4 address, a unique
secret webhook ID, POST, and lighting-only actions. The native helper keeps
the webhook URL out of browser storage. A scoped local recovery link triggers
the configured lighting automation only when you run the scene. Allow the
Helper link in Brave if prompted; Test lighting confirms request acceptance,
not the physical lamp state. This does not directly pair Echo or Hue devices.

**Couch Controls** displays active system volume and playback output. Linux
uses PulseAudio/PipeWire and supports selecting the default sink where
available. Windows uses Core Audio volume/mute; choose output in native Sound
Settings. Optional phone audio requires a fresh pairing with audio enabled.

### Optional TV appliance mode and local gaming

**Settings → TV appliance mode** can start Elysium fullscreen in the current
Brave profile, or add user-only login startup and return shortcuts. No kiosk
lock, browser-profile replacement, default browser change or system-wide
installer is used. On Windows the return desktop shortcut uses Ctrl+Alt+Home.
On Linux, bind the provided return command to a custom keyboard shortcut in
your desktop settings. An existing window can be focused on supported X11 or
Windows sessions; otherwise the command opens it again. Disable the startup
entry from the same page.

In **Play → Local game library**, request a one-time local scan for installed
Steam titles and optionally ROMs already stored in one explicit local folder. Enable subfolders to detect supported console folders up to eight levels. Filename/system detection selects a matching installed RetroArch core or supported Dolphin, PCSX2 or PPSSPP client; ambiguous disc images and archives are skipped. Optional cover art uses a neighboring same-name PNG or exact filename and system lookup on the Libretro public thumbnail server (no game files sent).
Flashpoint appears as a linked library launcher, not a list of games that have
never been downloaded. The scan does not traverse your home directory or
contact your Steam account.

**Settings → Wake gaming PC** lets you configure a target's unicast MAC and
the broadcast address of a directly connected private IPv4 subnet. Enable its
optional Play shortcut. Each explicit Wake button sends one LAN magic packet;
there are no scans, automatic wakes, firewall changes, or Internet relays.
Confirm the gaming PC is ready and use the configured remote-play link to
connect. The target must support and enable Wake-on-LAN. Configuration is local,
edition-scoped, and can be explicitly forgotten.

### Phone companion dashboard

Start **Settings → Phone remote**, open the pairing URL or scan the QR code,
and keep both devices on your trusted local Wi-Fi. The dashboard has a
touch navigation pad, directional controls and a phone keyboard which fills
the focused Elysium search field without submitting it. It does not input
text into third-party sites or passwords.

Add up to 20 media titles or ordinary HTTP(S) share links to the local
companion queue without interrupting the TV. The queue remains on this
device after pairing ends. Its optional dock button appears when items exist;
select a title on the TV to open its link or search it. Remove entries in the
phone dashboard or the native Phone remote page. Pairing expires after ten
minutes and binds to one peer; it is not a remote desktop or cloud service.

### Theme workshop and optional dashboards

Open **Theme workshop** from Appearance or the theme picker to export a
visual-only JSON file. It contains a color palette, built-in theme reference,
texture, layout and supported motion preferences. An optional local still
wallpaper can be included only when you choose to share it; built-in
third-party wallpaper assets and Wallpaper Engine paths are not copied.
Import previews the palette and still image before applying, and carries a
portable palette across editions when a theme ID is unavailable. No app
shortcuts, account data, usage, history, node addresses or guest Wi-Fi data
are included. Invalid files, executable image formats and oversized images
are refused.

**Watch History → Roulette** picks a title only when you ask: Unfinished
requires observed incomplete playback, Queued uses the local phone companion
media queue, and Mix offers both with other recorded named titles. Draw again
or open the selected title deliberately. No autoplay or remote recommender is
started, and the history opt-in remains in place.

**Settings → HTPC dashboard** samples only this device when opened or
refreshed. CPU, temperature, RAM, install-volume storage, audio output and
network link are shown when the OS provides a supported reading. Unavailable
readings are labeled; it is not a homelab monitor or throughput test.

**Settings → Remote-play dashboard** (also linked from the Local game library)
detects supported local clients and lets users save up to eight private LAN
or Tailscale IPv4 targets by name. Device reminders and client links are
local. An explicit Check configured targets action uses exact locally
reported Tailscale peer matching, otherwise at most one bounded ICMP request
per distinct directly connected private LAN address; no port scanning,
network discovery, continuous polling, pairing, login or automatic launch.
A successful response is reachability evidence, not proof of streaming
readiness; a missing response is unverified. Both native dashboards inherit
the launcher's palette, texture family and layout density, with no animated
background or additional rendering loop.

**Layout controls:** XMB uses Left/Right to change visible categories and Up/Down to browse apps, restoring focus per category. On a widescreen Dashboard, Left from the first app column enters the category rail, Up/Down selects categories, and Right returns to the apps. In Workstation Dock, Right at a row edge enters the side dock, Left returns to the selected app, and Up/Down traverses the dock. Tablet paging remains unchanged. Native updates restart the local helper after releasing its socket; if a previous build left localhost offline, reopen the Elysium launcher once.

### Idle Studio (v40 test builds)

Open **Settings → Idle Studio · Screensavers & art**, choose a scene, and select
**Preview selected idle scene**. The selection is independent of your launcher theme.
The original theme-adaptive Underworld scene remains the default; the animated
franchise-inspired scenes use original pixel art, not game assets or downloaded GIFs.
Import your own PNG, JPEG, WebP or GIF (up to 2 MiB, 3840 × 2160) locally.
Framed art mode offers matte colors, frame materials, a software brightness control,
optional credit, and rotation or hold. It requests public-domain paintings from
the [Art Institute of Chicago API](https://api.artic.edu/docs/) while active and
shows an original landscape if offline. Science displays are illustrative,
calculated or reference data rather than live spacecraft or astronomical tracking.
Animations stop when the launcher is hidden or woken; reduced-motion/still mode
uses static frames. This does not control the physical TV's ambient light sensor.

### Helper reliability and Wallpaper Engine

Elysium's localhost settings helper and Brave's Elysium Helper extension are two
different processes. The native helper waits for requests without a fixed
12-hour shutdown; an inactive Manifest V3 extension worker is normal and wakes
when requested. Updates replace only changed files, so an unchanged extension
does not need reloading. If extension code did change, reload the existing
extension (do not remove it), ensure **Allow access to file URLs** is enabled,
and reload Elysium. Its device-local history is preserved.

On Windows, Wallpaper Engine's live CLI query can return no captured output.
The Wallpaper source setup page also offers saved monitor selections and a
local project or preview path. Saved monitor choices may lag behind a rotating
playlist. Select one explicitly; no wallpaper project or script is executed.
GIF previews are converted to a still image. This integration does not embed
Wallpaper Engine's live renderer.

### Streaming Home button and optional Watch services

In **Settings → Streaming Home overlay**, enable the feature in the Helper
and approve only the supported streaming-site access in Brave. It is off
by default and independent of history recording. Browse pages opened by
Elysium offer a small Home button that returns to the original launcher
without closing the service tab; title/player routes, fullscreen and large
playing media hide it. Normal browsing is not modified.

**Settings → Streaming search providers** includes the default Watch
catalog and 16 optional services with original branded tiles. Optional
apps begin disabled, and enabling an app adds it to the selected
“Our services” query. Search checkboxes are independent from tiles and a
zero-provider selection never opens an unrestricted search. Search results
are filtered against the selected domains; indexing, regions and
subscriptions determine actual title availability. Open web remains separate.

### Restart helpers without closing Elysium

In Settings, expand **Helper recovery**. **Restart local helper** opens
the operating system's per-user Elysium recovery link, starts the local
service if stopped, or restarts the verified service if already running.
Brave may ask for permission to open the link. The installed launcher
registers the edition-specific link during setup/update; it accepts only
a fixed recovery action and a random status ID. No command, file path,
or arbitrary parameter can be passed through the link. Active Play Setup
or a scheduled sleep timer postpones a restart. The current Elysium tab
is left open and displays the recovery outcome.

**Restart browser Helper** reloads the existing extension when reachable
and refreshes the current Elysium tab. If Brave has disabled the extension,
enable it in Browser extensions first; the website cannot override a
browser extension permission or installation decision.

### Startup recovery (v40 test build 19)

Open Elysium with the installed launcher. A healthy local helper is reused;
if a new helper fails to start, a bounded retry handles transient socket
startup problems without killing unrelated processes. If the helper still
cannot start, the normal launcher can open offline rather than failing to
open the TV interface (local services remain unavailable).

After a healthy file check, Elysium keeps one small local snapshot of
allowlisted app files for that exact edition and build. On a later launch it
can restore absent files from this snapshot, including missing bundled
helper scripts, without Internet access. It does not overwrite existing
files, repair corrupt files blindly, add software, change Brave permissions,
or copy personal settings into the snapshot. A missing or damaged launcher
bootstrap itself still needs the documented installer/repair path.

**Settings → Helper recovery** shows the last startup report when expanded.
Use Repair Center for unresolved missing/invalid files and the existing
browser extension controls if Brave has disabled or not loaded the Helper.
No continuous background supervisor, network check, or extra timer is
started for this startup check.
