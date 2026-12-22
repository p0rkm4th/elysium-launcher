import io
import os
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop_tools as d
from elysium_update import Install,payload

class Desktop(TestCase):
    def test_icon_is_windows_ico_and_theme_changes_it(self):
        ice, warm=d.icon_bytes("b0e7f0"),d.icon_bytes("efcfa1")
        self.assertNotEqual(ice,warm)
        self.assertEqual(struct.unpack("<HHH",ice[:6]),(0,1,1))
        self.assertEqual(struct.unpack("<BBBBHHII",ice[6:22])[:2],(48,48))

    def test_linux_command_is_detached_and_does_not_overwrite(self):
        if os.name=="nt":self.skipTest("Linux shell command.")
        with tempfile.TemporaryDirectory() as t,patch.object(Path,"home",return_value=Path(t)):
            app=Path(t)/"a folder"
            d.linux_shortcut(app)
            file=Path(t)/".local/bin/elysium"
            original=file.read_text()
            self.assertIn("nohup ",original)
            self.assertIn("/start_launcher.py'",original)
            d.linux_shortcut(app)
            with self.assertRaises(ValueError): d.linux_shortcut(app/"different")
            self.assertEqual(file.read_text(),original)

    def test_windows_shortcut_accents_and_executable_path(self):
        with tempfile.TemporaryDirectory() as t,patch.object(d.shutil,"which",return_value="powershell.exe"),patch.object(
                subprocess,"CREATE_NO_WINDOW",0,create=True),patch.object(subprocess,"run",
                return_value=SimpleNamespace(returncode=0,stderr="")) as call:
            root=Path(t)
            d.windows_shortcut(root,"efcfa1")
            self.assertEqual((root/"Elysium-efcfa1.ico").read_bytes(),d.icon_bytes("efcfa1"))
            self.assertTrue(call.call_args.kwargs["env"]["ELYSIUM_LINK_SCRIPT"].endswith("start_launcher.py"))
            self.assertIn("DesktopDirectory",call.call_args.args[0][-1])

    def test_future_native_version_apply_and_rollback(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("update.json",json.dumps({"version":36,"channel":"public"}))
            z.writestr("launcher/start_launcher.py",b"new launcher")
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            app=root/"Elysium"
            app.mkdir()
            (app/"Elysium.html").touch()
            (app/"setup-profile.js").write_text("keep")
            (root/"start_launcher.py").write_text("old launcher")
            (root/"elysium-version.txt").write_text("35")
            ins=Install(root,"public")
            ins.apply(buf.getvalue(),36)
            self.assertEqual((root/"start_launcher.py").read_text(),"new launcher")
            self.assertEqual((app/"setup-profile.js").read_text(),"keep")
            self.assertTrue(ins.rollback())
            self.assertEqual((root/"start_launcher.py").read_text(),"old launcher")
            self.assertEqual(ins.version,35)

if __name__=="__main__":
    main()
