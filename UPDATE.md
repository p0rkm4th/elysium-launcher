# Elysium Updates (Windows and Linux)

Use `Open-Elysium-Windows.cmd` on Windows or `open-elysium-linux.sh` on Linux, then select **Settings → Check for updates**. Python 3.9+ is required only for updates (on Windows, install Python with the Python Launcher, `py`/`pyw`). Opening the HTML directly still works, but does not start the updater. If the updater page stops responding after an hour, reopen Elysium using the launcher.

Check GitHub, then confirm the offered version. After installing, reload the existing Elysium tab. If an update includes Helper files, reload the existing unpacked extension from the browser’s extension manager. Do not remove or reinstall the extension to update it.

The local updater does not read or migrate browser storage. The same file path and browser profile preserve locally stored settings and history. Work configuration, private assets, local config files, and browser logins are not part of the update. Export tab settings before changing computers or browser profiles. **Restore previous version** restores only changed app files.

## Maintainers

Use numbered stable tags, such as `v35`. The updater installs only explicitly packaged release ZIPs from this repository, never raw main or third-party URLs. GitHub's release asset digest and edition metadata must both match. Example from this checkout for a real shared-file change:

```sh
python3 tools/package-update.py public 35 /tmp fit26.js
python3 tools/package-update.py private 35 /tmp fit26.js
```

Upload the resulting ZIPs as named assets to the same stable GitHub Release. Do not add a private asset unless all included changes work on the existing private layout; build it only from verified compatible files in this public checkout. Private-specific UI, Work defaults, wallpaper packs, changes requiring new files, and the updater itself still require a separately delivered local package. The updater has an exact list of existing files that it may modify.

Build each edition's ZIP cumulatively from its current bootstrap, not as a delta against only the previous tag, so a skipped version does not miss an update. Keep all required assets on the latest release, or use a fresh manual install for a new incompatible base. Verify the GitHub Release asset digest before announcing an update.
