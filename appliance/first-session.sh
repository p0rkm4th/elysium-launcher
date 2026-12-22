#!/bin/bash
# Elysium appliance bootstrap. Runs as the desktop user, never root.
set -euo pipefail
[[ $(id -u) -ne 0 ]] || exit 1
mode=${1:-auto}
# Live USB remains a normal Mint desktop/installer. Preview is manual.
if [[ "$mode" == auto ]] && grep -qw 'boot=casper' /proc/cmdline; then exit 0; fi
config=${XDG_CONFIG_HOME:-"$HOME/.config"}/elysium-appliance
mkdir -p "$config"
exec 9>"$config/start.lock"
flock -n 9 || exit 0
if [[ "$mode" == auto && -f "$config/initialized" ]]; then exit 0; fi
seed=/opt/elysium-appliance/source
target="$HOME/Elysium-TV"
if [[ ! -e "$target" && -d "$HOME/Elysium-TV-Private" ]]; then target="$HOME/Elysium-TV-Private"; fi
if [[ ! -e "$target" ]]; then
    # A complete copied seed, never an existing directory. The native install
    # and update paths remain user-owned and retain their original location.
    python3 "$seed/install-public.py" --no-open --public-only
fi
[[ -f "$target/Elysium/Elysium.html" && -f "$target/desktop_tools.py" ]] || { echo "Elysium installation incomplete."; exit 1; }
(
 cd "$target"
 python3 - <<'PY'
from pathlib import Path
import desktop_tools, play_setup
from elysium_update import Install
r=Path.cwd()
channel="private" if (r/"Elysium/private26.js").is_file() else "public"
# Bind the built-in native game client and helper recovery routes, not
# arbitrary protocols. The app's own checks prevent overwriting other owners.
play_setup.linux_links(r,r/"Elysium")
desktop_tools.register_helper_protocol(r,channel)
desktop_tools.make_shortcut(r)
if not (r/".elysium-welcome.pending").is_file():
    desktop_tools.appliance_configure(r,channel,True)
PY
)
# First login deliberately opens the normal setup wizard, which explains
# extension permissions and optional account/Play setup. It runs once.
if [[ -f "$target/.elysium-welcome.pending" ]]; then
  python3 "$target/start_launcher.py"
  # Keep bootstrap retryable until the native welcome wizard is completed.
  exit 0
fi
touch "$config/initialized"
python3 "$target/desktop_tools.py" --appliance
