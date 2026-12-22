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
    def test_private_overlay_and_search_migrate_without_replacing_rules(self):
        from desktop_tools import extend_home_overlay_manifest,extend_private_watch_results
        with tempfile.TemporaryDirectory() as tmp:
            app=Path(tmp);folder=app/"Results";folder.mkdir()
            manifest={"manifest_version":3,"name":"Elysium Helper","version":"4.4","optional_host_permissions":["https://www.netflix.com/*"],"declarative_net_request":{"rule_resources":[{"id":"tv","path":"rules.json","enabled":True}]}}
            (folder/"manifest.json").write_text(json.dumps(manifest))
            (folder/"helper.js").write_text("// ElysiumHomeOverlayV1")
            self.assertTrue(extend_home_overlay_manifest(app))
            updated=json.loads((folder/"manifest.json").read_text())
            self.assertEqual(updated["declarative_net_request"],manifest["declarative_net_request"])
            self.assertIn("https://www.disneyplus.com/*",updated["optional_host_permissions"])
            self.assertIn("https://www.crunchyroll.com/*",updated["optional_host_permissions"])
            self.assertFalse(extend_home_overlay_manifest(app))
            (folder/"rom-search.js").write_text("// ElysiumSearchCatalogV1")
            old="""const providers=['netflix.com'];
if(household&&!providers.some(d=>host===d||host.endsWith('.'+d)))return null;
if(!household&&[...providers,'paramountplus.com'].includes(host))return null;
const names=['Netflix'];
if(branded)urls.unshift(chrome.runtime.getURL('logos/'+logos[idx]+'.png'));
// keep private logo/TV logic
"""
            (folder/"results.js").write_text(old)
            self.assertTrue(extend_private_watch_results(app))
            migrated=(folder/"results.js").read_text()
            self.assertIn("ElysiumWatchSearch.allows",migrated)
            self.assertIn("// keep private logo/TV logic",migrated)
            self.assertFalse(extend_private_watch_results(app))
    def test_private_rom_search_preserves_existing_scripts(self):
        from desktop_tools import extend_private_rom_search
        with tempfile.TemporaryDirectory() as tmp:
            app=Path(tmp);folder=app/"Results";folder.mkdir()
            (folder/"rom-search.js").write_text("// ElysiumRomSearchV2")
            results=folder/"results.js";play=app/"play27.js"
            results.write_text("const mode=valid?modes[key]:modes.hacks);\nif(!playMode||!playMode.sites.some(d=>host===d||host.endsWith('.'+d)))return null;\n// private artwork")
            play.write_text("scope.value=saved||'hacks';if(!core.modes[scope.value])scope.value='hacks';")
            self.assertTrue(extend_private_rom_search(app))
            self.assertIn("ElysiumRomSearch.allows",results.read_text())
            self.assertIn("// private artwork",results.read_text())
            self.assertIn("saved||'all'",play.read_text())
            self.assertFalse(extend_private_rom_search(app))
if __name__=="__main__":unittest.main()
