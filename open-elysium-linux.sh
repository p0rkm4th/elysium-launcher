#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
nohup python3 "$here/start_launcher.py" </dev/null >/dev/null 2>&1 &
