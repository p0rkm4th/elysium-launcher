# Elysium on Windows

For the suggested Brave setup, use the one-liner in the [README](README.md). In Elysium, choose **Settings → Set up launcher** to create a desktop shortcut with the selected theme accent.

1. Extract the entire ZIP to a local drive. Move the extracted folder to its
   permanent location before configuring anything.
2. Double-click **Open-Elysium-Windows.cmd**, or open **Elysium/Elysium.html**
   directly in Brave or Chrome. No Python or administrator rights are needed
   for the browser launcher. F11 toggles full screen.
3. Optional: load **Elysium/Results** as an unpacked extension and enable
   **Allow access to file URLs** in the extension's Details. Keep your browser
   profile and the same local path to preserve browser-stored settings.
4. Enable Work in Elysium Settings if desired. Use the JSON tab export/import
   to move shortcuts and display preferences. Browser cookies, login state and
   viewing history are not copied.

## Optional Windows game-client shortcuts

Install the normal Windows version of each client separately and install Python
3 for Windows with the `py` launcher. In PowerShell, change into the nested
**Elysium** folder and configure the actual executable on your PC. Examples:

```powershell
py -3 .\windows_clients.py configure dolphin "C:\Games\Dolphin\Dolphin.exe"
py -3 .\windows_clients.py configure flashpoint "C:\Games\Flashpoint\Launcher\Flashpoint.exe"
py -3 .\windows_clients.py list
```

The IDs are `ps5` (chiaki-ng), `steam` (Steam Link), `moon` (Moonlight),
`retro` (RetroArch), `dolphin`, `ps2` (PCSX2), `psp` (PPSSPP) and
`flashpoint`. The file path depends on how and where you installed each client.
For Flashpoint, select the actual launcher executable, not a shortcut file.
Elysium does not install or download clients or games. The browser may prompt
before opening an external app. This helper registers only Elysium's own URL
schemes for your Windows account. A link can only select a fixed configured
client; arguments from web pages are never forwarded.

Use `py -3 .\windows_clients.py remove dolphin` to remove that shortcut.
Remove configured shortcuts before moving or replacing the folder that owns the
protocol links. A different handler is never silently replaced.

## Verification scope

The launcher and Windows-style browser flow have automated Chromium checks;
the Windows registry helper is covered by local tests with a simulated registry.
The Windows executable dispatch has not been verified on a physical Windows PC.
