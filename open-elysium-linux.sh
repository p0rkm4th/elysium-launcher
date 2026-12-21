#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if command -v python3 >/dev/null 2>&1 && [ -f "$here/elysium_update.py" ]; then
  nohup python3 "$here/elysium_update.py" --channel public >/dev/null 2>&1 &
fi
if [ -f "$here/Elysium.html" ]; then
  exec xdg-open "$here/Elysium.html"
fi
exec xdg-open "$here/Elysium/Elysium.html"
