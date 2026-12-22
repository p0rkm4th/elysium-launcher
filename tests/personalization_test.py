import json,os,sys,tempfile,time
from pathlib import Path
from unittest import TestCase,main
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from desktop_tools import backup_personalization,prepare_personalization_restore,schedule_uninstall
from elysium_update import Install

class Personalization(TestCase):
    def test_export_backup_remove_and_reinstall(self):
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{"HOME":t,"USERPROFILE":t}):
            home=Path(t);root=home/"Elysium-TV";app=root/"Elysium";app.mkdir(parents=True)
            (root/"elysium_update.py").touch();(app/"Elysium.html").touch()
            art=app/"wallpapers/compact/my.webp";art.parent.mkdir(parents=True);art.write_bytes(b"RIFFxxxxWEBPexample")
            download=home/"Downloads";download.mkdir()
            f=download/"Elysium-Personalization.json"
            record={"format":"elysium.personalization.v1","edition":"public","source":(app/"Elysium.html").as_uri(),"keys":{"elysium.surface.v1":"industrial","elysium.public.profile.v1":"{}"}}
            f.write_text(json.dumps(record))
            install=Install(root,"public")
            backup=backup_personalization(install,f.name)
            self.assertTrue((backup/"restore-ready.json").exists());self.assertFalse((backup/"restore-pending.json").exists())
            self.assertEqual((backup/"media/wallpapers/compact/my.webp").read_bytes(),art.read_bytes())
            outside=home/"Games/save";outside.parent.mkdir();outside.write_text("keep me")
            log=schedule_uninstall(install,backup)
            until=time.monotonic()+35
            while not log.exists() and time.monotonic()<until:time.sleep(.1)
            self.assertIn("Removed Elysium",log.read_text())
            self.assertFalse(root.exists());self.assertEqual(outside.read_text(),"keep me")
            app.mkdir(parents=True);(app/"Elysium.html").touch()
            self.assertIsNone(prepare_personalization_restore(Install(root,"private")))
            self.assertEqual(prepare_personalization_restore(Install(root,"public")),backup)
            self.assertIn("industrial",(app/"personalization-restore.js").read_text())
            self.assertTrue(art.exists())
            self.assertIsNone(prepare_personalization_restore(Install(root,"public")))
    def test_private_catalog_and_custom_art_restore_only_in_personal_edition(self):
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{"HOME":t,"USERPROFILE":t}):
            home=Path(t);root=home/"Elysium-TV";app=root/"Elysium";app.mkdir(parents=True)
            (root/"elysium_update.py").touch();(app/"Elysium.html").touch();(app/"private26.js").touch()
            custom=app/"wallpapers/compactPack/own.webp";custom.parent.mkdir(parents=True);custom.write_bytes(b"RIFFxxxxWEBPpersonal")
            (app/"catalog27.js").write_text('window.ElysiumCatalog27 = '+json.dumps({"rows":[{"id":"local-custom"}],"art":{"local-custom":{"path":"wallpapers/compactPack/own.webp"}}})+';')
            d=home/"Downloads";d.mkdir();f=d/"Elysium-Personalization.json"
            f.write_text(json.dumps({"format":"elysium.personalization.v1","edition":"private","source":(app/"Elysium.html").as_uri(),"keys":{"hauntTV":json.dumps({"theme":"local-custom","shortcuts":[{"name":"Personal service"}]})}}))
            backup=backup_personalization(Install(root,"private"),f.name)
            (backup/"restore-ready.json").rename(backup/"restore-pending.json")
            custom.unlink()
            (app/"catalog27.js").write_text('window.ElysiumCatalog27 = {"rows":[{"id":"new-base"}],"art":{}};')
            self.assertIsNone(prepare_personalization_restore(Install(root,"public")))
            self.assertEqual(prepare_personalization_restore(Install(root,"private")),backup)
            self.assertIn("local-custom",(app/"catalog27.js").read_text())
            self.assertIn("new-base",(app/"catalog27.js").read_text())
            self.assertEqual(custom.read_bytes(),b"RIFFxxxxWEBPpersonal")
            self.assertIn("Personal service",(app/"personalization-restore.js").read_text())
    def test_rejects_wrong_install_export(self):
        with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{"HOME":t,"USERPROFILE":t}):
            home=Path(t);root=home/"Elysium-TV";app=root/"Elysium";app.mkdir(parents=True)
            (root/"elysium_update.py").touch();(app/"Elysium.html").touch()
            d=home/"Downloads";d.mkdir();f=d/"Elysium-Personalization.json"
            f.write_text(json.dumps({"format":"elysium.personalization.v1","edition":"public","source":"file:///wrong/Elysium.html","keys":{}}))
            with self.assertRaises(ValueError):backup_personalization(Install(root,"public"),f.name)
            self.assertTrue(root.exists())
if __name__=="__main__":main()
