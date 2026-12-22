import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
spec=importlib.util.spec_from_file_location("install_public",Path(__file__).resolve().parents[1]/"install-public.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Installer(TestCase):
    def test_fresh_setup_creates_missing_profile_and_reopens_existing(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);source=root/"source";app=source/"Elysium";results=app/"Results";results.mkdir(parents=True)
            for name in m.setup_repair.paths("public")- {m.setup_repair.VERSION_MARKER,m.setup_repair.TEST_MARKER}:
                path=source/name;path.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(m.ROOT/name,path)
            (source/"elysium-version.txt").write_text((m.ROOT/"elysium-version.txt").read_text())
            home=root/"home";home.mkdir()
            with patch.object(m,"ROOT",source),patch.object(Path,"home",return_value=home),patch.object(m,"ensure_brave"),patch.object(m.subprocess,"run"),patch.object(sys,"argv",["install-public.py","--no-open"]):
                m.main()
                dest=home/"Elysium-TV"
                self.assertTrue((dest/".elysium-welcome.pending").exists())
                self.assertEqual((dest/"Elysium/setup-profile.js").read_text(),"window.ElysiumSetup = null;\n")
                self.assertTrue((dest/"Elysium/Results/start.css").is_file())
                (dest/"Elysium/setup-profile.js").write_text("preserve")
                target=dest/"Elysium/Results/helper.js"
                target.write_text("corrupt")
                (dest/"Elysium/Results/history.css").unlink()
                m.main()
                self.assertEqual((dest/"Elysium/setup-profile.js").read_text(),"preserve")
                self.assertEqual(target.read_bytes(),(source/"Elysium/Results/helper.js").read_bytes())
                self.assertTrue((dest/"Elysium/Results/history.css").is_file())
                self.assertTrue(list(dest.glob(".elysium-launcher-backup-*")))
if __name__=="__main__":main()
