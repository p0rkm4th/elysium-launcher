#!/usr/bin/env bash
set -e
here=$(cd -- "$(dirname -- "$0")" && pwd)
if [ ! -f "$here/install-public.py" ]; then
  echo "Extract all files from the Elysium ZIP before running Setup."
  exit 1
fi
echo "Welcome to Elysium. Setup checks Python and Brave, then opens your setup wizard."
if ! command -v python3 >/dev/null; then
  echo "Installing Python (system approval may be required)"
  elevate=()
  if [ "$(id -u)" -ne 0 ]; then elevate=(sudo); fi
  if command -v pacman >/dev/null; then "${elevate[@]}" pacman -S --needed python
  elif command -v apt-get >/dev/null; then "${elevate[@]}" apt-get install -y python3
  elif command -v dnf >/dev/null; then "${elevate[@]}" dnf install -y python3
  elif command -v zypper >/dev/null; then "${elevate[@]}" zypper install -y python3
  else echo "Install Python 3.9+ using your package manager, then retry."; exit 1
  fi
fi
exec python3 "$here/install-public.py" "$@"
