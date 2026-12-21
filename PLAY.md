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
| Flashpoint | [Official install](https://flashpointarchive.org/downloads); register the extracted player | [Official install](https://flashpointarchive.org/downloads); register the installed player |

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
