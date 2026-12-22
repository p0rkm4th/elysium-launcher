import json
from pathlib import Path
import tempfile
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from elysium_update import Install, extension_status, repair_extension_stylesheet, EXTENSION_START_CSS

class Extensions(unittest.TestCase):
    def test_repair_preserves_other_assets_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); app=root/"Elysium"; folder=app/"Results"; folder.mkdir(parents=True)
            (app/"Elysium.html").touch()
            (folder/"manifest.json").write_text(json.dumps({"content_scripts":[{"js":["results.js"],"css":["start.css"]}]}))
            (folder/"results.js").write_text("private")
            install=Install(root,"private")
            self.assertEqual(extension_status(install)[1],["start.css"])
            self.assertEqual(repair_extension_stylesheet(install)[1],[])
            self.assertEqual((folder/"start.css").read_bytes(),EXTENSION_START_CSS)
            self.assertEqual(EXTENSION_START_CSS,(Path(__file__).resolve().parents[1]/"Elysium/Results/start.css").read_bytes().replace(b"\r\n",b"\n"))
            (folder/"start.css").write_text("custom")
            repair_extension_stylesheet(install)
            self.assertEqual((folder/"start.css").read_text(),"custom")
            self.assertEqual((folder/"results.js").read_text(),"private")
            (folder/"results.js").unlink()
            self.assertEqual(repair_extension_stylesheet(install)[1],["results.js"])

    def test_rejects_external_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); folder=root/"Elysium/Results"; folder.mkdir(parents=True)
            (folder.parent/"Elysium.html").touch()
            (folder/"manifest.json").write_text(json.dumps({"content_scripts":[{"css":["../start.css"]}]}))
            with self.assertRaises(ValueError):
                repair_extension_stylesheet(Install(root,"private"))
            self.assertFalse((folder.parent/"start.css").exists())
if __name__=="__main__":unittest.main()
