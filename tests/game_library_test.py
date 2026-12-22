"""Offline synthetic local game libraries. No Steam/RetroArch/Flashpoint launches."""
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import html
import re
import socket
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
source = Path(os.environ.get("ELYSIUM_LIBRARY_TEST_SOURCE", str(ROOT/"elysium_update.py")))
spec = importlib.util.spec_from_file_location("library_updater_test", source)
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)


class GameLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.steam = self.root/"Steam"
        self.apps = self.steam/"steamapps"
        (self.apps/"common").mkdir(parents=True)

    def manifest(self, apps, aid, name, install, flags=4, folder=True, internal=None):
        text = f'"AppState" {{ "appid" "{internal or aid}" "name" "{name}" "installdir" "{install}" "StateFlags" "{flags}" }}'
        (apps/f"appmanifest_{aid}.acf").write_text(text,encoding="utf8")
        if folder:
            (apps/"common"/install).mkdir(exist_ok=True)

    def test_installed_only_and_secondary_library(self):
        self.manifest(self.apps, 123, "A genuine title", "First")
        self.manifest(self.apps, 234, "Not installed", "Missing", folder=False)
        self.manifest(self.apps, 345, "Partial download", "Partial", flags=2)
        self.manifest(self.apps, 456, "Mismatched ID", "Other", internal=42)
        self.manifest(self.apps, 567, "Directory traversal", "../Other", folder=False)
        self.manifest(self.apps, 678, "Missing directory", "Absent", folder=False)
        self.manifest(self.apps, 789, "Hidden tool", "Other", flags=0)
        extra=self.root/"Another library"/"steamapps"
        (extra/"common").mkdir(parents=True)
        self.manifest(extra, 2345, "Second title", "Second")
        (self.apps/"libraryfolders.vdf").write_text(f'"libraryfolders" {{ "0" {{ "path" "{self.steam}" "apps" {{ "123" "111" }} }} "1" "{extra.parent}" }}')
        self.assertEqual(u.library_steam([self.steam]), [("steam", "A genuine title","123"),("steam", "Second title","2345")])
        if hasattr(os,"symlink") and os.name!="nt":
            (self.apps/"common"/"Absent").symlink_to(extra/"common"/"Second",target_is_directory=True)
            self.assertNotIn("678", [g[2] for g in u.library_steam([self.steam])])

    def test_bounded_parser_and_launch(self):
        self.manifest(self.apps, 123, "Title", "First")
        malformed=self.apps/"bad.vdf"
        malformed.write_text('"A" { "name" "one" "name" "two" }')
        self.assertEqual(u.library_vdf(malformed), {})
        malformed.write_text('"a" "v"'*100)
        self.assertEqual(u.library_vdf(malformed, 32), {})
        with patch.object(u, "library_steam", return_value=[("steam","Title","123")]), patch.object(u.shutil,"which",return_value="/usr/bin/xdg-open"), patch.object(u.subprocess,"Popen") as call:
            if os.name!="nt":
                u.library_launch(("steam","Title","123"), None)
                self.assertEqual(call.call_args.args[0], ["/usr/bin/xdg-open","steam://rungameid/123"])
            for bad in ("https://example.com","123 --flag","12999"):
                with self.assertRaises(ValueError):
                    u.library_launch(("steam","Title",bad), None)

    def test_ROM_explicit_nonrecursive_and_missing_core(self):
        folder=self.root/"ROMs"
        folder.mkdir()
        cores=self.root/"cores";cores.mkdir()
        suffix=".dll" if os.name=="nt" else ".so"
        core=cores/("gambatte_libretro"+suffix); core.write_bytes(b"fixture")
        for name in ("known.gbc","needs-core.nes","ignore.exe"):
            (folder/name).write_bytes(b"fixture")
        (folder/"deep").mkdir(); (folder/"deep"/"hidden.gbc").write_bytes(b"fixture")
        retro=(["retroarch"], [cores])
        records=u.library_roms(str(folder),retro)
        self.assertEqual([(r[1],r[3]) for r in records],[("known",True),("needs-core",False)])
        with patch.object(u,"library_retroarch",return_value=retro), patch.object(u.subprocess,"Popen") as call:
            u.library_rom_launch(records[0])
            self.assertEqual(call.call_args.args[0],["retroarch","-L",str(core),str(folder/"known.gbc")])
            with self.assertRaises(ValueError):
                u.library_rom_launch(records[1])
        if os.name!="nt":
            (folder/"link.gbc").symlink_to(folder/"known.gbc")
            self.assertEqual(len(u.library_roms(str(folder),retro)),2)
        with self.assertRaises(ValueError):
            u.library_roms("relative-path",retro)

    @unittest.skipIf(os.name=="nt", "Native server route fixture is run on Linux")
    def test_local_route_requires_explicit_scan_and_nonce(self):
        import desktop_tools
        import play_setup
        (self.root/"Elysium.html").write_text("fixture")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        origin=f"http://127.0.0.1:{port}"
        with patch.dict(u.PORTS, {"public":port}), patch.object(desktop_tools,"prepare_personalization_restore",return_value=None), patch.object(play_setup,"flashpoint_ready",return_value=None), patch.object(u,"library_steam",return_value=[("steam","Fixture installed","123")]) as scan, patch.object(u,"library_launch") as launch:
            thread=threading.Thread(target=u.serve,args=(self.root,"public"),daemon=True)
            thread.start()
            for _ in range(50):
                try:
                    raw=urlopen(origin+"/library",timeout=1).read().decode()
                    break
                except OSError:
                    time.sleep(.02)
            else:
                self.fail("Local helper did not start")
            self.assertEqual(scan.call_count,0)
            token=re.search(r'name="token" value="([^"]+)"',raw)[1]
            def post(path, fields, site=origin):
                return urlopen(Request(origin+path, data=urlencode(fields).encode(),headers={"Origin":site}),timeout=2).read().decode()
            for fields, site in (({"token":"wrong"},origin),({"token":token},"http://example.invalid")):
                with self.assertRaises(HTTPError) as err:
                    post("/library-scan",fields,site)
                self.assertEqual(err.exception.code,403)
            self.assertEqual(scan.call_count,0)
            results=post("/library-scan",{"token":token})
            self.assertEqual(scan.call_count,1)
            self.assertIn("Fixture installed",results)
            key=re.search(r'name="item" value="([^"]+)"',results)[1]
            denied=post("/library-launch",{"token":token,"item":"123"})
            self.assertIn("no longer in this scan",denied)
            launch.assert_not_called()
            result=post("/library-launch",{"token":token,"item":key})
            self.assertIn("Launch requested",result)
            self.assertEqual(launch.call_args.args[0],("steam","Fixture installed","123"))

    def test_ui_escapes_and_labels(self):
        markup=u.library_page("token", {"abc":("steam","<script>alert(1)</script>","42"),
                    "flash":("flashpoint","Flashpoint Infinity","launcher"),
                    "rom":("rom","unknown","unused",False)},True,'"quoted"')
        self.assertIn("&lt;script&gt;",markup)
        self.assertIn("&quot;quoted&quot;",markup)
        self.assertIn("Open Flashpoint launcher",markup)
        self.assertIn("matching RetroArch core not found",markup)
        self.assertNotIn('<script>',markup)
        self.assertNotIn("unused",markup)

if __name__=="__main__":
    unittest.main()
