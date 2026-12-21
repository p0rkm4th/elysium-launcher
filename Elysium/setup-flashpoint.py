#!/usr/bin/env python3
"""Register one local Flashpoint Infinity install for the Elysium launch button."""
import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess

SCHEME="x-scheme-handler/elysium-flashpoint"
DESKTOP="elysium-flashpoint.desktop"

def setup(folder):
    folder=folder.expanduser().resolve(strict=True)
    start=folder/"start-flashpoint.sh"
    if not start.is_file() or not os.access(start,os.X_OK):
        raise ValueError("Select the extracted Flashpoint Infinity folder containing executable start-flashpoint.sh.")
    if not shutil.which("xdg-mime"):
        raise ValueError("xdg-mime is not available in this Linux session.")
    before=subprocess.run(["xdg-mime","query","default",SCHEME],capture_output=True,text=True,check=True).stdout.strip()
    if before and before!=DESKTOP:
        raise ValueError("A different handler already owns the Elysium Flashpoint link; no changes made.")
    home=Path.home()
    root=Path(os.environ.get("XDG_DATA_HOME",home/".local/share")).expanduser().resolve()
    helper=root/"elysium-flashpoint"/"launch"
    desktop=root/"applications"/DESKTOP
    if any(c in str(helper) for c in '\n\r"\\$`%'):
        raise ValueError("This home path cannot be represented safely in a Desktop Entry.")
    if '\n' in str(folder) or '\r' in str(folder):
        raise ValueError("Use an installation folder name without newlines.")
    if helper.is_symlink() or desktop.is_symlink():
        raise ValueError("An existing handler path is a symbolic link; no changes made.")
    for file in (helper,desktop):
        if file.exists() and "Managed by Elysium Flashpoint setup" not in file.read_text():
            raise ValueError(f"An unrelated file already exists: {file}")
    helper.parent.mkdir(parents=True,exist_ok=True)
    desktop.parent.mkdir(parents=True,exist_ok=True)
    helper.write_text("#!/bin/sh\n# Managed by Elysium Flashpoint setup\n"
        + '[ "$#" -eq 1 ] && { [ "$1" = "elysium-flashpoint://play" ] || [ "$1" = "elysium-flashpoint://play/" ]; } || exit 2\n'
        + "cd "+shlex.quote(str(folder))+" || exit 1\n"
        + "exec ./start-flashpoint.sh\n")
    helper.chmod(0o755)
    desktop.write_text(f'[Desktop Entry]\n# Managed by Elysium Flashpoint setup\nType=Application\nName=Elysium Flashpoint\nExec="{helper}" %u\nNoDisplay=true\nTerminal=false\nMimeType={SCHEME};\n')
    subprocess.run(["xdg-mime","default",DESKTOP,SCHEME],check=True)
    reply=subprocess.run(["xdg-mime","query","default",SCHEME],capture_output=True,text=True,check=True).stdout.strip()
    if reply!=DESKTOP:
        raise ValueError("The desktop did not confirm the handler as default.")
    print("Flashpoint registered. Open the Flashpoint tile in Elysium and select Launch Flashpoint.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    try: setup(p.parse_args().folder)
    except (OSError,ValueError,subprocess.CalledProcessError) as e:p.exit(1,f"Setup stopped: {e}\n")
