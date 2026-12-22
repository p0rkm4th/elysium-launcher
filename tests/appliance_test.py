import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import desktop_tools as d

class ApplianceTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform.startswith("linux"),"XDG autostart test")
    def test_linux_owned_files_and_no_overwrites(self):
        with tempfile.TemporaryDirectory() as raw:
            home=Path(raw);root=home/"Elysium TV";root.mkdir()
            with patch.object(d.Path,"home",return_value=home):
                files=d.appliance_files(root,"public")
                d.appliance_configure(root,"public",True)
                for path,(data,mode) in files.items():
                    self.assertEqual(path.read_bytes(),data)
                    self.assertEqual(path.stat().st_mode&0o777,mode)
                d.appliance_configure(root,"public",True) # idempotent
                private=d.appliance_files(root,"private")
                self.assertTrue(set(files).isdisjoint(private))
                for path in private:self.assertFalse(path.exists())
                cmd=home/".local/bin/elysium-return"
                cmd.write_text("unrelated user customization")
                with self.assertRaises(ValueError):d.appliance_configure(root,"public",True)
                d.appliance_configure(root,"public",False)
                self.assertEqual(cmd.read_text(),"unrelated user customization")
                self.assertFalse((home/".config/autostart/elysium-tv.desktop").exists())

    @unittest.skipUnless(sys.platform.startswith("linux"),"XDG symlink test")
    def test_linux_symlink_refused(self):
        with tempfile.TemporaryDirectory() as raw:
            home=Path(raw);root=home/"Elysium";root.mkdir()
            with patch.object(d.Path,"home",return_value=home):
                target=home/"user-file";target.write_text("safe")
                cmd=home/".local/bin/elysium-return";cmd.parent.mkdir(parents=True);cmd.symlink_to(target)
                with self.assertRaises(ValueError):d.appliance_configure(root,"public",True)
                self.assertEqual(target.read_text(),"safe")
                self.assertFalse((home/".config/autostart/elysium-tv.desktop").exists())
                d.appliance_configure(root,"public",False)
                self.assertTrue(cmd.is_symlink())

    @patch("desktop_tools.shutil.which",return_value="powershell.exe")
    @patch("desktop_tools.subprocess.run")
    def test_windows_fixed_shortcuts(self,run,which):
        run.return_value.returncode=0
        d.appliance_windows_links(Path.home()/"Elysium-TV","private",True)
        args=run.call_args.args[0]
        self.assertEqual(args[:4],["powershell.exe","-NoProfile","-NonInteractive","-Command"])
        self.assertIn("GetFolderPath('Startup')",args[-1])
        self.assertIn("Elysium-Return",args[-1])
        self.assertIn("--appliance-return",args[-1])
        self.assertIn("CTRL+ALT+HOME",args[-1])
        self.assertEqual(run.call_args.kwargs["env"]["ELY_ENABLE"],"1")
        d.appliance_windows_links(Path.home()/"Elysium-TV","private",False)
        self.assertEqual(run.call_args.kwargs["env"]["ELY_ENABLE"],"0")

if __name__=="__main__":unittest.main()
