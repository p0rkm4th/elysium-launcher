from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
import hashlib,io,os,zipfile,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import play_setup as p

class FlashpointTests(TestCase):
 def test_reject_bad_digest(self):
  class Response(io.BytesIO):
   headers={"Content-Length":"8"}
  with tempfile.TemporaryDirectory() as t, patch.object(p,"build_opener",return_value=SimpleNamespace(open=lambda *a,**k:Response(b"not-real"))):
   with self.assertRaisesRegex(ValueError,"checksum"):
    p.flashpoint_download("linux",Path(t)/"fake",lambda _:None)
 def test_extract_checked_zip(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);archive=root/"archive.zip"
   with zipfile.ZipFile(archive,"w") as z:
    z.writestr("Flashpoint/Launcher/Flashpoint.exe",b"fixture")
   stage=root/"stage";stage.mkdir()
   p.flashpoint_zip_extract(archive,stage)
   self.assertEqual(p.flashpoint_entry(stage,"windows")[1].read_bytes(),b"fixture")
   with zipfile.ZipFile(archive,"w") as z:z.writestr("../bad",b"fixture")
   with self.assertRaises(ValueError):p.flashpoint_zip_extract(archive,stage)
   self.assertFalse((root/"bad").exists())
 def test_linux_install_and_link(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);app=root/"app";app.mkdir()
   (app/"setup-flashpoint.py").write_text('def setup(folder):\n    (folder/"linked").write_text("yes")\n')
   def extract(argv,**kwargs):
    target=Path(next(x[2:] for x in argv if x.startswith("-o")))
    (target/"start-flashpoint.sh").write_text("#!/bin/sh\n")
    return 0
   uninstall=SimpleNamespace(app=app)
   with patch.object(p.Path,"home",return_value=root),patch.object(p.platform,"machine",return_value="x86_64"),patch.object(p.shutil,"which",return_value="/usr/bin/xdg-mime"),patch.object(p.shutil,"disk_usage",return_value=SimpleNamespace(free=8*1024**3)),patch.object(p.subprocess,"check_output",return_value=""),patch.object(p,"flashpoint_extractor",return_value="/usr/bin/7z"),patch.object(p,"flashpoint_download",side_effect=lambda k,d,r:d.write_bytes(b"fixture")),patch.object(p,"run",side_effect=extract):
    log=[];p.install_flashpoint(uninstall,log.append)
   self.assertTrue((root/"Games/Flashpoint Infinity/linked").is_file())
   self.assertIn("installed and linked",log[-1])
 def test_preserves_existing_handler(self):
  with patch.object(p.platform,"machine",return_value="x86_64"),patch.object(p.shutil,"which",return_value="/usr/bin/xdg-mime"),patch.object(p.subprocess,"check_output",return_value="elysium-flashpoint.desktop"),patch.object(p,"flashpoint_download") as get:
   messages=[];p.install_flashpoint(None,messages.append)
  get.assert_not_called();self.assertIn("existing",messages[0])

if __name__=="__main__":main()
