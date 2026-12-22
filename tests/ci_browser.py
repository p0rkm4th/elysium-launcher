"""Public-only browser regression on the host OS; no real account, app installs or private fixtures."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
def run(script,*args,env):
    subprocess.run(["node",str(ROOT/"tests"/script),*map(str,args)],cwd=ROOT,env=env,check=True)

def main():
    with tempfile.TemporaryDirectory(prefix="elysium-ci-") as tmp:
        root=Path(tmp);public=root/"public";public.mkdir();home=root/"home";home.mkdir()
        shutil.copytree(ROOT/"Elysium",public/"Elysium")
        for src in ROOT.glob("*.py"):shutil.copy2(src,public/src.name)
        shutil.copy2(ROOT/"elysium-version.txt",public/"elysium-version.txt")
        (public/"Elysium/setup-profile.js").write_text("window.ElysiumSetup = null;\n")
        (public/".elysium-welcome.pending").touch()
        env=dict(os.environ,HOME=str(home),USERPROFILE=str(home),ELYSIUM_TEST_EDITIONS="public")
        # Use the real OS HTTP server and subprocess boundary, but do not
        # launch or install a live browser from a CI worker's account.
        server = """from pathlib import Path
import desktop_tools,elysium_update
desktop_tools.open_in_brave=lambda target:(Path.home()/'brave-proof').write_text(target)
desktop_tools.make_shortcut=lambda root,accent='b0e7f0':'Fixture launcher ready.'
desktop_tools.remote_lan_address=lambda raw='':'127.0.0.1'
elysium_update.serve(Path.cwd(),'public')
"""
        proc=subprocess.Popen([sys.executable,"-B","-c",server],cwd=public,env=env)
        try:
            for _ in range(40):
                try:
                    urllib.request.urlopen("http://127.0.0.1:17660/extensions",timeout=.5).close();break
                except OSError:time.sleep(.25)
            else:raise RuntimeError("CI native helper did not start.")
            run("settings40.cjs",root,env=env)
            run("controllers.cjs",root,env=env)
            run("couch-calibration.cjs",root,env=env)
            run("game-library-ui.cjs",root,env=env)
            run("channel-surfer.cjs",root,env=env)
            run("watch-catalog.cjs",root,env=env)
            run("icon-art.cjs",root,env=env)
            run("rom-search.cjs",root,env=env)
            run("htpc-ui.cjs",root,env=env)
            run("theme-workshop.cjs",root,env=env)
            run("media-roulette.cjs",root,env=env)
            run("adaptive-motion.cjs",env=env)
            run("adaptive-motion-browser.cjs",root,env=env)
            run("layouts.cjs",root,env=env)
            run("layout-controller.cjs",root,env=env)
            run("paged-controller.cjs",root,env=env)
            run("retro-textures.cjs",root,env=env)
            run("quick-looks.cjs",root,env=env)
            run("couch.cjs",root,env=env)
            run("companion.cjs",root,env=env)
            run("city-activity.cjs",root,env=env)
            run("idle-studio.cjs",root,env=env)
            run("resume.cjs",root,env=env)
            run("universal-continue-unit.cjs",env=env)
            run("activity-scenes.cjs",root,env=env)
            run("about.cjs",root,(ROOT/"elysium-version.txt").read_text().strip(),env=env)
            run("grid.cjs",public/"Elysium","public",env=env)
            run("welcome.cjs",public,env=env)
            run("profile.cjs",env=env)
            run("history.cjs",env=env)
            run("helper-reconnect.cjs",env=env)
            run("home-overlay.cjs",env=env)
            run("helper-worker.cjs",env=env)
        finally:
            if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
if __name__=="__main__":main()
