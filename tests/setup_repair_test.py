from pathlib import Path
from unittest import TestCase,main
from unittest.mock import patch
import json,re,shutil,tempfile,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import setup_repair as r
from elysium_update import Install

class Repair(TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.source=self.base/"source";self.source.mkdir()
        real=Path(r.__file__).parent
        for name in r.paths("public")- {r.VERSION_MARKER,r.TEST_MARKER}:
            target=self.source/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(real/name,target)
        (self.source/"elysium-version.txt").write_text("40\n")
        p=self.source/"Elysium/glance-palette.js";p.write_text(re.sub(r"^const ELYSIUM_BUILD = [0-9]+;$","const ELYSIUM_BUILD = 40;",p.read_text(encoding="utf-8"),flags=re.M),encoding="utf-8")
        self.dest=self.base/"Elysium-TV";shutil.copytree(self.source,self.dest)
        (self.dest/"Elysium/setup-profile.js").write_text("user profile")
        (self.dest/"Elysium/custom-wallpaper.webp").write_bytes(b"private artwork")
        (self.dest/"Elysium/work.json").write_text("private configuration")
        self.app=self.dest/"Elysium"
        self.stop=patch.object(r,"stop_helper");self.stop.start();self.addCleanup(self.stop.stop)
    def test_upgrade_same_version_repair_and_downgrade_guard(self):
        (self.dest/"elysium-version.txt").write_text("39\n")
        (self.app/"glance-palette.js").write_text("const ELYSIUM_BUILD = 39;\n")
        (self.app/"launcher.css").write_text("broken")
        (self.app/"Results/helper.js").unlink()
        self.assertIn("Updated",r.repair(self.dest,self.source,"public"))
        self.assertEqual(Install(self.dest,"public").version,40)
        self.assertEqual((self.app/"Results/helper.js").read_bytes(),(self.source/"Elysium/Results/helper.js").read_bytes())
        (self.app/"Results/manifest.json").write_text("broken")
        self.assertIn("Repaired",r.repair(self.dest,self.source,"public"))
        self.assertEqual((self.app/"Results/manifest.json").read_bytes(),(self.source/"Elysium/Results/manifest.json").read_bytes())
        (self.dest/r.VERSION_MARKER).write_text("41")
        target=self.app/"launcher.css";target.write_text("newer")
        self.assertIn("newer",r.repair(self.dest,self.source,"public"))
        self.assertEqual(target.read_text(),"newer")
        self.assertEqual((self.app/"setup-profile.js").read_text(),"user profile")
        self.assertEqual((self.app/"custom-wallpaper.webp").read_bytes(),b"private artwork")
        self.assertEqual((self.app/"work.json").read_text(),"private configuration")
    def test_private_preserves_manifest_pairing_and_layout_test_opt_in(self):
        (self.app/"private26.js").write_text("private app")
        (self.app/"Elysium.html").write_text("private layout")
        (self.app/"Results/pair.js").write_text("personal pairing")
        manifest=json.loads((self.app/"Results/manifest.json").read_text())
        manifest["content_scripts"].append({"js":["pair.js"]})
        content=json.dumps(manifest);(self.app/"Results/manifest.json").write_text(content)
        (self.source/"elysium-test-build.txt").write_text("1")
        (self.app/"Results/history-view.js").unlink()
        self.assertEqual(r.edition(self.dest),"private")
        self.assertIn("Updated",r.repair(self.dest,self.source,"private"))
        self.assertEqual(Install(self.dest,"private").test_revision,1)
        self.assertEqual((self.app/"Results/manifest.json").read_text(),content)
        self.assertEqual((self.app/"Results/pair.js").read_text(),"personal pairing")
        self.assertEqual((self.app/"Elysium.html").read_text(),"private layout")
        self.assertEqual((self.app/"private26.js").read_text(),"private app")
        (self.source/"elysium-test-build.txt").unlink()
        self.assertIn("testing channel",r.repair(self.dest,self.source,"private"))
        (self.source/"elysium-version.txt").write_text("41")
        p=self.source/"Elysium/glance-palette.js";p.write_text(p.read_text(encoding="utf-8").replace("const ELYSIUM_BUILD = 40;","const ELYSIUM_BUILD = 41;"),encoding="utf-8")
        self.assertIn("Updated",r.repair(self.dest,self.source,"private"))
        self.assertEqual(Install(self.dest,"private").version,41)
        self.assertIsNone(Install(self.dest,"private").test_revision)
        self.assertEqual((self.app/"Results/manifest.json").read_text(),content)
    def test_rollback_after_error_restores_missing_files_and_version(self):
        a=self.app/"launcher.js";a.write_text("old")
        b=self.app/"Results/history.css";b.unlink()
        original=r.atomic
        def fail(path,data):
            if path.resolve()==a.resolve() and data==(self.source/"Elysium/launcher.js").read_bytes():raise OSError("simulated failure")
            original(path,data)
        with patch.object(r,"atomic",fail):
            with self.assertRaises(OSError):r.repair(self.dest,self.source,"public")
        self.assertEqual(a.read_text(),"old")
        self.assertFalse(b.exists())
        self.assertFalse((self.dest/r.PENDING).exists())
        self.assertEqual((self.app/"setup-profile.js").read_text(),"user profile")
    def test_symlink_never_replaced(self):
        a=self.app/"launcher.js";a.unlink()
        other=self.base/"unrelated";other.write_text("safe")
        try:a.symlink_to(other)
        except OSError:self.skipTest("Symlink permission unavailable")
        with self.assertRaises(ValueError):r.repair(self.dest,self.source,"public")
        self.assertEqual(other.read_text(),"safe")

if __name__=="__main__":main()
