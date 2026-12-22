# Set up Play apps

Open Elysium using its desktop launcher, then go to **Settings → Set up Play apps**.
Choose **Install and link Play apps**. On the private launcher, look under **Settings → System**.
The setup page shows each result; use **Refresh setup status** while installs are running.
Python 3 is required for this helper. Windows also needs WinGet (Microsoft App Installer);
Linux needs Flatpak and a desktop session. There is no unattended installation at startup.

| Tile | Linux | Windows |
|---|---|---|
| PlayStation 5 | chiaki-ng | chiaki-ng |
| Steam Link | Steam Link | Existing Steam Link or Steam desktop for Remote Play |
| Moonlight | Moonlight | Moonlight |
| RetroArch | RetroArch | RetroArch |
| Dolphin | Dolphin | Dolphin |
| PCSX2 | PCSX2 | PCSX2 |
| PPSSPP | PPSSPP | PPSSPP |
| Xbox / JoTo Party | Existing browser shortcuts | Existing browser shortcuts |
| Flashpoint | Official Infinity portable archive, verified and linked | Official Infinity portable ZIP, verified and linked |

Linux installs stable Flathub packages for the current user and leaves preexisting
system-wide packages alone. Windows uses exact IDs in Microsoft's WinGet catalog,
does not override existing Elysium client bindings, and reports when it cannot
locate an executable. Windows may show an installer or UAC prompt. A package
can lag its upstream release. Use [Windows setup](WINDOWS.md) if a shortcut needs
a manual executable selection. On Linux run `python3 Elysium/setup-flashpoint.py /path/to/Flashpoint`
from an extracted launcher root to bind Flashpoint after installing it.

Account sign-ins and console or PC pairing happen in the clients. Elysium
neither stores service credentials nor changes your Work setup, browser profile,
emulator saves, game collections, or controller mappings.

## ROMs and homebrew

For a built-in third-party option, RetroArch’s **Online Updater → Content Downloader**
lists freely available content. See [Libretro’s guide](https://docs.libretro.com/guides/navigating/).
To use local dumps or licensed downloads you already have, [Import Content](https://docs.libretro.com/guides/import-content/).
Elysium doesn't ship a general ROM-site downloader, ROM sets, or BIOS files.

### Starter Arcade (one click)

On the same Play setup screen, choose **Get started: install 9 homebrew games**.
Elysium downloads a fixed catalog directly from the creators and verifies the
files. It places the ROMs, a RetroArch playlist, and source/license links in
`Games/Elysium Starter Arcade` in your home folder without replacing an existing
game folder. **Open Starter Arcade folder** shows its location.

| System | Games | Suggested RetroArch core |
|---|---|---|
| NES | [Codemaster](https://github.com/DanielVukelich/Codemaster-NES-homebrew) | FCEUmm |
| Game Boy Color | [uCity](https://github.com/AntonioND/ucity) | Gambatte |
| Game Boy Advance | [Solar Guard](https://github.com/Deft-Spade/Solar-Guard) | mGBA |
| Sega Genesis / Mega Drive | [Six MIT-licensed homebrews](https://github.com/monteslu/retro-homebrew-games), including Tank Battle, Space Shooter and Snake Arena | Genesis Plus GX |

In RetroArch, install the relevant cores if needed, then use **Load Content**
to open a game. To use the combined playlist, copy `Elysium Starter Arcade.lpl`
into your RetroArch Playlists directory. Elysium never alters an existing
RetroArch configuration or game library automatically.

### Missing package manager

Play Setup checks for Flatpak on Linux and WinGet on Windows. On supported Linux distributions it requests the normal system authentication to install Flatpak; it does not refresh or upgrade the whole system. On Windows it tries to register or install Microsoft’s signed App Installer package without forcing an elevation. If automatic setup can’t finish, install [Flatpak](https://flathub.org/en/setup) or [Microsoft App Installer](https://learn.microsoft.com/en-us/windows/package-manager/winget/) and retry.

### Flashpoint Infinity

Play Setup downloads and verifies the official Infinity archive (not the enormous Ultimate edition), extracts to a new user-owned Games/Flashpoint Infinity folder, and links the existing tile. Linux uses the bundled x86-64 runtime and a supported 7-Zip extractor. The installer never overwrites an existing folder or launch binding. Allow several GB of disk space; Windows portable download is about 1.7 GiB and Linux about 514 MiB. See [Flashpoint downloads](https://flashpointarchive.org/downloads) for current versions and game compatibility.

### Launching Flashpoint

When Play Setup verifies the installed executable and its local link, it shows the exact installation folder and a Launch Flashpoint button. Reload Elysium or return from the setup tab: the Flashpoint tile then launches the installed player directly. If the link is missing, use **Find / link installed Flashpoint** to register a recognized existing install without another download. A browser may ask to allow the local protocol the first time.
