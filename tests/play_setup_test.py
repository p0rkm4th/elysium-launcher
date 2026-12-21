import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import play_setup as p


class PlaySetup(TestCase):
    def test_linux_plans_only_fixed_stable_refs(self):
        ret = SimpleNamespace(returncode=0, stdout="elysium-flathub https://dl.flathub.org/repo/\n")
        with patch.object(p.shutil, "which", return_value="/flatpak"), patch.object(p, "run",
                side_effect=lambda argv, **_: int("info" in argv)) as run, patch.object(p.subprocess,"run",return_value=ret), patch.object(p,"linux_links") as link:
            p.linux(Path("/fixture"), Path("/fixture/Elysium"), lambda s: None)
        installs = [c.args[0] for c in run.call_args_list if "install" in c.args[0]]
        self.assertEqual(set(c[-1] for c in installs), {f"app/{c[1]}//stable" for c in p.CLIENTS.values()})
        self.assertTrue(all("--user" in c and "elysium-flathub" in c for c in installs))
        link.assert_called_once()

    def test_linux_does_not_install_from_wrong_remote(self):
        ret = SimpleNamespace(returncode=0, stdout="elysium-flathub https://wrong.example/\n")
        with patch.object(p.shutil, "which", return_value="/flatpak"), patch.object(p,"run",return_value=0) as run, patch.object(p.subprocess,"run",return_value=ret), patch.object(p,"linux_links") as link:
            p.linux(Path("/fixture"), Path("/fixture/Elysium"), lambda s: None)
        self.assertEqual(run.call_count, 1)
        link.assert_not_called()

    def test_windows_correct_local_exe(self):
        with tempfile.TemporaryDirectory() as tmp:
            program = Path(tmp)/"RetroArch"/"retroarch.exe"
            program.parent.mkdir()
            program.touch()
            with patch.dict(os.environ, {"ProgramFiles": tmp}, clear=True), patch.object(p.shutil, "which",return_value=None):
                self.assertEqual(p.windows_exe("Libretro.RetroArch",("retroarch.exe",),("RetroArch",)), program)

if __name__ == "__main__":
    main()
