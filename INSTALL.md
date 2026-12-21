# Public install from an existing ZIP

Extract the whole latest public source ZIP into a temporary folder. Open that folder, then:
- Windows PowerShell: `py -3 .\install-public.py` (or `python .\install-public.py`).
- Linux: `python3 install-public.py`.

The installer checks or installs Brave first. It keeps existing installs untouched
unless you pass `--upgrade` for a compatible public install. Use the command
shown in the [README](README.md) if you haven't downloaded the ZIP.

Open **Settings → Set up launcher** to create the Windows desktop icon or the
Linux `elysium` command. Use that launcher to start Brave and the settings
helper. The bare HTML file is useful offline, but it does not start the helper.
