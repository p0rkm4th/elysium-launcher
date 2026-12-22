# Elysium Updates (Windows and Linux)

## v40 testing channel

[The testing branch](https://github.com/p0rkm4th/elysium-launcher/tree/v40-testing) stays at app version 40. Run setup from its extracted ZIP once to enroll an existing or new installation. Later select Check for updates to install numbered test builds. Test packages are fetched from an immutable GitHub branch commit and checked against its manifest SHA-256 and edition; they cannot enter the stable-release feed. A newer stable installer can leave testing during a normal in-place update.

Rerunning the matching setup repairs missing or damaged bundled app files, including the shared Helper, without moving the launcher or browser profile. Private-only layout, artwork, manifest and pairing files are never replaced by public setup. If a private-only file is damaged, use its original personal ZIP. Backups of replaced files stay in the existing install. Reload the existing Helper rather than removing it.


Use `Open-Elysium-Windows.cmd` on Windows or `open-elysium-linux.sh` on Linux, then select **Settings → Check for updates**. Python 3.9+ is required only for updates (on Windows, install Python with the Python Launcher, `py`/`pyw`). Opening the HTML directly still works, but does not start the updater. If the updater page stops responding after an hour, reopen Elysium using the launcher.

Check GitHub, then confirm the offered version. After installing, reload the existing Elysium tab. If an update includes Helper files, reload the existing unpacked extension from the browser’s extension manager. Do not remove or reinstall the extension to update it.

Starting in v37, **Settings → About Elysium** (under **System** in the personal edition) shows the installed app version, even while offline.

The local updater does not read or migrate browser storage. The same file path and browser profile preserve locally stored settings and history. Work configuration, private assets, local config files, and browser logins are not part of the update. Export tab settings before changing computers or browser profiles. **Restore previous version** restores only changed app files.

## Maintainers

Use numbered stable tags, such as `v38`. The updater installs only explicitly packaged release ZIPs from this repository, never raw main or third-party URLs. GitHub's release asset digest and edition metadata must both match. Set both `elysium-version.txt` and `ELYSIUM_BUILD` in `Elysium/glance-palette.js` to the release number before packaging. Include that script in every asset so the About version updates and rolls back with the UI. Example for a shared-file change:

```sh
python3 tools/package-update.py public 38 /tmp fit26.js glance-palette.js
python3 tools/package-update.py private 38 /tmp fit26.js glance-palette.js
```

Upload the resulting ZIPs as named assets to the same stable GitHub Release. Do not add a private asset unless all included changes work on the existing private layout; build it only from verified compatible files in this public checkout. Private-specific UI, Work defaults, wallpaper packs, changes requiring new files, and the updater itself still require a separately delivered local package. The updater has an exact list of existing files that it may modify.

Build each edition's ZIP cumulatively from its current bootstrap, not as a delta against only the previous tag, so a skipped version does not miss an update. Keep all required assets on the latest release, or use a fresh manual install for a new incompatible base. Verify the GitHub Release asset digest before announcing an update.

## v35 launcher upgrade

v35 ships a browser update asset that v34 can install and roll back without
overwriting Work or browser data. The native shortcut and Brave launcher are
new programs and aren't in v34's browser-file allowlist. Upgrade them once:

1. Extract the current public GitHub ZIP to a temporary folder.
2. Close Elysium. From the ZIP's extracted folder, run
   `python3 install-public.py --upgrade` (Linux) or
   `py -3 .\install-public.py --upgrade` (PowerShell; use `python` if you have
   Python but not the `py` launcher).
3. Use **Settings → Set up launcher**. The upgrade checks Brave before
   changing app files, keeps the existing path, and backs up replaced
   launcher files. Use the same Brave profile.

For a native smoke test, install public v34 in a disposable profile first,
change a theme, check for v35, install it, reload and look at the favicon.
Then restore the previous version and reload. Separately exercise the v35
Windows desktop shortcut or the Linux command using the native upgrade.

Starting with the v35 launcher, maintainers can additionally ship a
`elysium-public-full-update.zip` asset using
`python3 tools/package-update.py --native public 38 /tmp glance-palette.js launcher/start_launcher.py`.
The v35 updater prefers this asset when provided. Only explicitly listed,
already installed launcher modules can be updated, and they still need the
GitHub digest and edition check. Include browser changes in that cumulative
asset too. Leave the regular browser-only asset alongside it for v34 clients.
Relaunch from the shortcut after applying or rolling back a native update.
New files outside the predeclared list still require a newer installer.

### Installing the personal franchise collection
The v38 native updater adds a local pack import from Settings → System → About Elysium. Download Elysium-Franchise-10Plus.zip to the normal Downloads folder, then select Import franchise collection. This ZIP is not bundled with public GitHub releases. The public edition supplies searchable palette alternatives and optional wallpaper source links.
