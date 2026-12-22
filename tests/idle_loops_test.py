import tempfile,unittest,json,base64,io
from pathlib import Path
from unittest.mock import patch,MagicMock
from elysium_update import Install
import desktop_tools as d

GIF=base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
MP4=b"\x00\x00\x00\x18ftypisom"+b"\x00"*24

class IdleLoops(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        app=self.root/"Elysium";app.mkdir();(app/"Elysium.html").touch()
        self.install=Install(self.root,"public")
    def test_store_and_remove_formats(self):
        self.assertEqual(d.idle_loop_index(self.install),{})
        d.idle_loop_save(self.install,"zelda-master","gif",GIF)
        folder=self.install.app/"idle-loops"
        self.assertEqual((folder/"zelda-master.gif").read_bytes(),GIF)
        self.assertEqual(d.idle_loop_index(self.install),{"zelda-master":"gif"})
        self.assertIn('"zelda-master": "gif"',(folder/"index.js").read_text())
        d.idle_loop_save(self.install,"zelda-master","mp4",MP4)
        self.assertFalse((folder/"zelda-master.gif").exists())
        self.assertEqual(d.idle_loop_index(self.install),{"zelda-master":"mp4"})
        d.idle_loop_remove(self.install,"zelda-master")
        self.assertEqual(d.idle_loop_index(self.install),{})
        self.assertFalse((folder/"zelda-master.mp4").exists())
    def test_reject_invalid_media_paths_and_oversize(self):
        for scene,kind,data in [("../evil","gif",GIF),("zelda-master","gif",b"<html>"),("zelda-master","mp4",GIF),("zelda-master","gif",b"GIF89a\xff\xff\xff\xff"+b"\0"*20)]:
            with self.assertRaises(ValueError):d.idle_loop_save(self.install,scene,kind,data)
        self.assertFalse((self.install.app/"idle-loops").exists())
        with patch.object(d,"IDLE_LOOP_LIMIT",4):
            with self.assertRaises(ValueError):d.idle_loop_save(self.install,"zelda-master","gif",GIF)
    def test_download_explicit_curated_and_cache_only(self):
        with patch("urllib.request.build_opener") as opener:
            self.assertIn("Source terms",d.idle_loop_page(self.install,"nonce"))
            opener.assert_not_called()
            with self.assertRaises(ValueError):d.idle_loop_download(self.install,"castlevania-castle","gif")
            opener.assert_not_called()
            response=MagicMock();response.headers={"Content-Type":"image/gif","Content-Length":str(len(GIF))};response.read.return_value=GIF
            opener.return_value.open.return_value.__enter__.return_value=response
            d.idle_loop_download(self.install,"zelda-master","gif")
            req=opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url,"https://sweezy-wallpapers.com/wallpapers/legend-of-zelda-master-sword-forest-magic-animated-pc-wallpaper/downloads/gif_1k")
            opener.reset_mock()
            self.assertIn("already installed",d.idle_loop_download(self.install,"zelda-master","gif"))
            opener.assert_not_called()
    def test_import_local_and_catalog_parity(self):
        p=self.root/"owned.gif";p.write_bytes(GIF)
        d.idle_loop_import(self.install,"metroid-space",str(p))
        self.assertEqual(d.idle_loop_index(self.install),{"metroid-space":"gif"})
        with self.assertRaises(ValueError):d.idle_loop_import(self.install,"metroid-space","relative.gif")
        js=(Path(__file__).resolve().parents[1]/"Elysium/glance-palette.js").read_text(encoding="utf-8")
        catalog=json.loads(js.split("const sourced=",1)[1].split(";\n",1)[0])
        self.assertEqual(catalog,{k:list(v) for k,v in d.idle_loop_catalog().items()})
    def test_http_action_requires_local_nonce_and_personal_opt_in(self):
        import socket,threading,time,re,urllib.request,urllib.parse,urllib.error
        import elysium_update as u
        with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        origin=f"http://127.0.0.1:{port}"
        with patch.dict(u.PORTS,{"public":port}),patch.object(d,"prepare_personalization_restore",return_value=None),patch.object(d,"idle_loop_download",return_value="Saved fixture") as download:
            threading.Thread(target=u.serve,args=(self.root,"public"),daemon=True).start()
            for _ in range(50):
                try:
                    with urllib.request.urlopen(origin+"/idle-loops?scene=zelda-master",timeout=.5) as r:page=r.read().decode()
                    break
                except OSError:time.sleep(.02)
            else:self.fail("Idle library helper unavailable")
            self.assertIn("Franchise animation library",page)
            self.assertIn('value="zelda-master" selected',page)
            token=re.search(r'name="token" value="([^"]+)"',page)[1]
            def post(fields,site=origin):
                req=urllib.request.Request(origin+"/idle-download",data=urllib.parse.urlencode(fields).encode(),headers={"Origin":site})
                with urllib.request.urlopen(req,timeout=2) as r:return r.read().decode()
            fields={"token":token,"scene":"zelda-master","format":"gif"}
            self.assertIn("Confirm personal use",post(fields));download.assert_not_called()
            with self.assertRaises(urllib.error.HTTPError) as err:post({**fields,"personal":"yes"},"https://example.invalid")
            self.assertEqual(err.exception.code,403);download.assert_not_called()
            self.assertIn("Saved fixture",post({**fields,"personal":"yes"}))
            download.assert_called_once();self.assertEqual(download.call_args.args[1:],("zelda-master","gif"))
if __name__=="__main__":unittest.main()
