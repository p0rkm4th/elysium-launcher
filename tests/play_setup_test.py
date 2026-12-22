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

    def test_missing_flatpak_is_installed_via_fixed_system_manager(self):
        if os.name=="nt":self.skipTest("Linux path semantics.")
        statuses=[]
        with patch.object(p.shutil, "which", side_effect=[None,"/usr/bin/flatpak"]), \
             patch.object(p.Path, "read_text", return_value='ID=garuda\nID_LIKE=arch'), \
             patch.object(p.Path, "is_file", return_value=True), \
             patch.object(p, "run", return_value=0) as run:
            assert p.flatpak_path(statuses.append)=="/usr/bin/flatpak"
        run.assert_called_once_with(["/usr/bin/pkexec","--disable-internal-agent","/usr/bin/pacman","-S","--needed","--noconfirm","flatpak"],timeout=600)
        self.assertIn("Continuing",statuses[-1])

    def test_declined_system_prompt_does_not_install_apps(self):
        if os.name=="nt":self.skipTest("Linux path semantics.")
        statuses=[]
        with patch.object(p.shutil,"which",return_value=None), \
             patch.object(p.Path,"read_text",return_value="ID=arch"), \
             patch.object(p.Path,"is_file",return_value=True), \
             patch.object(p,"run",return_value=126) as run:
            p.linux(Path("/fixture"),Path("/fixture"),statuses.append)
        self.assertEqual(run.call_count,1)
        self.assertIn("did not finish",statuses[-1])

    def test_winget_recovery_rechecks_and_uses_only_fixed_package_url(self):
        with patch.dict(os.environ,{},clear=True), \
             patch.object(p.shutil,"which",side_effect=[None,"winget.exe"]), \
             patch.object(p.Path,"is_file",return_value=True), \
             patch.object(p,"run",return_value=0) as run:
            self.assertEqual(p.winget_path(lambda _:None),"winget.exe")
        command=run.call_args_list[0].args[0]
        self.assertIn("-NoProfile",command)
        self.assertIn("https://aka.ms/getwinget",command[-1])
        self.assertIn("Get-AuthenticodeSignature",command[-1])
        self.assertIn("Microsoft Corporation",command[-1])
        self.assertEqual(run.call_args_list[1].args[0],["winget.exe","--version"])

    def test_windows_correct_local_exe(self):
        with tempfile.TemporaryDirectory() as tmp:
            program = Path(tmp)/"RetroArch"/"retroarch.exe"
            program.parent.mkdir()
            program.touch()
            with patch.dict(os.environ, {"ProgramFiles": tmp}, clear=True), patch.object(p.shutil, "which",return_value=None):
                self.assertEqual(p.windows_exe("Libretro.RetroArch",("retroarch.exe",),("RetroArch",)), program)

if __name__ == "__main__":
    main()
