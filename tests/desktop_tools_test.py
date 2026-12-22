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

    def test_recovery_protocol_is_edition_scoped_and_rejects_other_actions(self):
        import start_launcher as launcher
        token="a"*32
        self.assertEqual(launcher.recovery_request("elysium-helper-public://recover/"+token,"public"),token)
        for invalid in ("elysium-helper-private://recover/"+token,"elysium-helper-public://recover/"+token+"?cmd=bad","elysium-helper-public://recover/../bad"):
            with self.assertRaises(ValueError):launcher.recovery_request(invalid,"public")
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/"start_launcher.py").touch()
            scheme,command=d.helper_protocol_command(p,"public",os.name=="nt")
            self.assertEqual(scheme,"elysium-helper-public")
            self.assertIn("--recover-uri",command)
            self.assertIn(str(p.resolve()/"start_launcher.py"),command)

    def test_recovery_protocol_registration_preserves_other_owner(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"Elysium A";root.mkdir();(root/"start_launcher.py").touch()
            if os.name=="nt":
                import winreg
                scheme=d.helper_protocol_scheme("private");key=r"Software\Classes"+chr(92)+scheme
                try:
                    self.assertTrue(d.register_helper_protocol(root,"private"))
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key+r"\shell\open\command") as k:
                        self.assertIn("--recover-uri",winreg.QueryValueEx(k,None)[0])
                    other=Path(t)/"Elysium B";other.mkdir();(other/"start_launcher.py").touch()
                    with self.assertRaises(ValueError):d.register_helper_protocol(other,"private")
                finally:d.remove_helper_protocol(root,"private")
                with self.assertRaises(FileNotFoundError):winreg.OpenKey(winreg.HKEY_CURRENT_USER,key)
            else:
                with patch.dict(os.environ,{"XDG_DATA_HOME":t}),patch.object(d.shutil,"which",return_value="/usr/bin/xdg-mime"),patch.object(d.subprocess,"check_output",return_value=""),patch.object(d.subprocess,"run"):
                    self.assertTrue(d.register_helper_protocol(root,"private"))
                    desktop=Path(t)/"applications/elysium-helper-private.desktop"
                    self.assertIn(" --recover-uri %u",desktop.read_text(encoding="utf-8"))
                    other=Path(t)/"Elysium B";other.mkdir();(other/"start_launcher.py").touch()
                    with self.assertRaises(ValueError):d.register_helper_protocol(other,"private")
                    d.remove_helper_protocol(other,"private");self.assertTrue(desktop.exists())
                    d.remove_helper_protocol(root,"private");self.assertFalse(desktop.exists())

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
