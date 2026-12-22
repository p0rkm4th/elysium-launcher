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
  if os.name=="nt":self.skipTest("Linux desktop integration uses xdg-mime.")
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);app=root/"app";app.mkdir()
   (app/"setup-flashpoint.py").write_bytes((Path(__file__).resolve().parents[1]/"Elysium/setup-flashpoint.py").read_bytes())
   bin=root/"bin";bin.mkdir();mime=bin/"xdg-mime";data=root/"data";data.mkdir()
   mime.write_text('#!/bin/sh\ncase "$1" in query) test ! -f "$XDG_DATA_HOME/current" || cat "$XDG_DATA_HOME/current";; default) printf "%s\\n" "$2" > "$XDG_DATA_HOME/current";; esac\n');mime.chmod(0o755)
   def extract(argv,**kwargs):
    target=Path(next(x[2:] for x in argv if x.startswith("-o")))
    (target/"start-flashpoint.sh").write_text("#!/bin/sh\nexit 0\n")
    return 0
   i=SimpleNamespace(app=app)
   with patch.dict(os.environ,{"HOME":str(root),"XDG_DATA_HOME":str(data),"PATH":str(bin)+os.pathsep+os.environ["PATH"]}),patch.object(p.platform,"machine",return_value="x86_64"),patch.object(p.shutil,"disk_usage",return_value=SimpleNamespace(free=8*1024**3)),patch.object(p,"flashpoint_extractor",return_value="/usr/bin/7z"),patch.object(p,"flashpoint_download",side_effect=lambda k,d,r:d.write_bytes(b"fixture")) as dl,patch.object(p,"run",side_effect=extract):
    log=[];p.install_flashpoint(i,log.append)
    expected=root/"Games/Flashpoint Infinity/start-flashpoint.sh"
    self.assertEqual(p.registered_flashpoint(i)[1],expected)
    self.assertEqual((app/"flashpoint-linked.svg").read_bytes(),p.FLASHPOINT_FLAG)
    dl.assert_called_once()
    p.install_flashpoint(i,log.append)
    self.assertEqual(dl.call_count,1)
    self.assertIn(str(expected.parent),log[-1])
    expected.unlink()
    self.assertIsNone(p.flashpoint_ready(i))
    self.assertFalse((app/"flashpoint-linked.svg").exists())
 def test_preserves_existing_handler(self):
  with patch.object(p.platform,"machine",return_value="x86_64"),patch.object(p,"flashpoint_ready",return_value=(Path("/existing"),Path("/existing/start-flashpoint.sh"))),patch.object(p,"flashpoint_download") as get:
   messages=[];p.install_flashpoint(None,messages.append)
  get.assert_not_called();self.assertIn("existing launch link verified",messages[0])
 def test_find_existing_download_without_redownload(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);d=root/"Downloads/Flashpoint14";d.mkdir(parents=True);f=d/("Launcher/Flashpoint.exe" if os.name=="nt" else "start-flashpoint.sh");f.parent.mkdir(parents=True,exist_ok=True);f.touch()
   with patch.object(p.Path,"home",return_value=root),patch.object(p,"flashpoint_ready",return_value=None),patch.object(p,"link_flashpoint",return_value=(d,f)) as link,patch.object(p,"flashpoint_download") as get:
    self.assertEqual(p.link_existing_flashpoint(None,lambda _:None),(d,f))
   link.assert_called_once();get.assert_not_called()

if __name__=="__main__":main()
