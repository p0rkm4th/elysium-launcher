from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop_tools as d
import play_setup

class Prerequisites(TestCase):
    def test_existing_brave_does_not_install_anything(self):
        with patch.object(d,"find_brave",return_value=["already-installed"]),patch.object(d.subprocess,"run") as run:
            self.assertEqual(d.ensure_brave(),["already-installed"])
            run.assert_not_called()
    def test_windows_bootstraps_winget_then_installs_only_brave(self):
        with patch.object(d.os,"name","nt"),patch.object(d,"find_brave",side_effect=[[],["Brave.exe"]]),patch.object(play_setup,"winget_path",return_value="winget.exe") as bootstrap,patch.object(d.subprocess,"run",return_value=SimpleNamespace(returncode=0)) as run:
            self.assertEqual(d.ensure_brave(),["Brave.exe"])
            bootstrap.assert_called_once()
            argv=run.call_args.args[0]
            self.assertEqual(argv[:6],["winget.exe","install","--id","Brave.Brave","--exact","--source"])
    def test_windows_aborted_winget_does_not_install_browser(self):
        with patch.object(d.os,"name","nt"),patch.object(d,"find_brave",return_value=[]),patch.object(play_setup,"winget_path",return_value=None),patch.object(d.subprocess,"run") as run:
            with self.assertRaisesRegex(ValueError,"WinGet"):d.ensure_brave()
            run.assert_not_called()
    def test_linux_bootstraps_flatpak_and_verifies_repository(self):
        trusted=SimpleNamespace(returncode=0,stdout="elysium-flathub https://dl.flathub.org/repo/\n")
        with patch.object(d.os,"name","posix"),patch.object(d.sys,"platform","linux"),patch.object(d,"find_brave",side_effect=[[],["flatpak","run","com.brave.Browser//stable"]]),patch.object(play_setup,"flatpak_path",return_value="/flatpak"),patch.object(d.subprocess,"run",return_value=trusted) as run:
            self.assertTrue(d.ensure_brave())
            self.assertIn("app/com.brave.Browser//stable",run.call_args_list[-1].args[0])
        with patch.object(d.os,"name","posix"),patch.object(d.sys,"platform","linux"),patch.object(d,"find_brave",return_value=[]),patch.object(play_setup,"flatpak_path",return_value="/flatpak"),patch.object(d.subprocess,"run",return_value=SimpleNamespace(returncode=0,stdout="elysium-flathub https://untrusted.invalid/repo")) as run:
            with self.assertRaisesRegex(ValueError,"verify"):d.ensure_brave()
            self.assertEqual(run.call_count,2)

if __name__=="__main__":main()
