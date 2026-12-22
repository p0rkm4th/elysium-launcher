import os
import urllib.parse
import hashlib,io,json,re,socket,subprocess,sys,tempfile,time,unittest,urllib.error,urllib.request,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import elysium_update as u

class TestChannelHTTP(unittest.TestCase):
    def test_actual_http_check_apply_and_restart(self):
        for channel in ('public','private'):
            with self.subTest(channel=channel),tempfile.TemporaryDirectory() as d:
                root=Path(d)/"Elysium-TV";app=root/"Elysium";app.mkdir(parents=True)
                (root/"elysium-version.txt").write_text("40")
                (app/"Elysium.html").write_text("private layout" if channel=="private" else "public layout")
                (app/"fit26.js").write_text("original")
                (root/"desktop_tools.py").write_text("original native")
                (app/"setup-profile.js").write_text("user preferences")
                install=u.Install(root,channel);u.atomic(install.state/"test-revision",b"1")
                io_zip=io.BytesIO()
                with zipfile.ZipFile(io_zip,"w") as z:
                    z.writestr("update.json",json.dumps({"version":40,"channel":channel}))
                    z.writestr("fit26.js","test revision two")
                    z.writestr("launcher/desktop_tools.py","test native")
                data=io_zip.getvalue();file=Path(d)/"package.zip";file.write_bytes(data)
                poster=Path(d)/"wallpaper.png";poster.write_bytes(b"\x89PNG\r\n\x1a\nfixture")
                with socket.socket() as sk:sk.bind(("127.0.0.1",0));port=sk.getsockname()[1]
                code=("from pathlib import Path;import elysium_update as u,desktop_tools as d;"
                      f"u.PORTS[{channel!r}]={port};u.latest=lambda c:(40,None);u.latest_test=lambda c:(2,('https://example.invalid/package',{hashlib.sha256(data).hexdigest()!r},{len(data)}));"
                      f"u.fetch=lambda url,limit:Path({str(file)!r}).read_bytes();"
                      f"d.engine_saved_choices=lambda:[Path({str(poster)!r})];d.wol_marker=lambda i:None;assert u.serve(Path({str(root)!r}),{channel!r}) is True")
                proc=subprocess.Popen([sys.executable,"-B","-c",code],cwd=Path(u.__file__).parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                try:
                    origin=f"http://127.0.0.1:{port}";opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                    for _ in range(60):
                        try:
                            with opener.open(origin,timeout=.5) as res:page=res.read().decode()
                            break
                        except OSError:time.sleep(.1)
                    else:self.fail("Native update server did not start.")
                    self.assertIn("v40 · Testing build 1",page)
                    with opener.open(origin+"/status",timeout=3) as res: status=json.loads(res.read())
                    self.assertEqual(status["service"],"elysium-helper")
                    self.assertEqual(status["channel"],channel)
                    self.assertEqual(status["install"],hashlib.sha256(os.path.normcase(str(root.resolve())).encode()).hexdigest())
                    with opener.open(origin+"/library",timeout=3) as res:library=res.read().decode()
                    self.assertIn("Elysium Game Library",library)
                    self.assertIn("Find local games",library)
                    self.assertIn("Return to Elysium",library)
                    self.assertIn("Private edition" if channel=="private" else "Public edition",library)
                    token=re.search(r'name="token" value="([A-Za-z0-9_-]+)"',page)[1]
                    def post(path,fields=None):
                        data=urllib.parse.urlencode({"token":token,**(fields or {})}).encode()
                        with opener.open(urllib.request.Request(origin+path,data=data,headers={"Origin":origin}),timeout=4) as res:return res.read().decode()
                    if os.name=="nt":
                        with opener.open(origin+"/wallpaper",timeout=3) as res: wallpaper=res.read().decode()
                        self.assertIn("Import saved selection",wallpaper)
                        self.assertIn("Still imported.",post("/wallpaper-saved",{"path":str(poster)}))
                        self.assertEqual((app/"wallpaper-engine-preview37.img").read_bytes(),poster.read_bytes())
                    self.assertIn("Install v40 testing build 2",post("/check"))
                    self.assertIn("Installed v40 testing build 2",post("/apply"))
                    proc.wait(timeout=5)
                    self.assertEqual(install.version,40);self.assertEqual(install.test_revision,2)
                    self.assertEqual((app/"setup-profile.js").read_text(),"user preferences")
                    self.assertEqual((app/"fit26.js").read_text(),"test revision two")
                    self.assertTrue(install.rollback());self.assertEqual(install.test_revision,1)
                finally:
                    if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
    def test_authenticated_restart_action_closes_service_for_relaunch(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);app=root/"Elysium";app.mkdir();(app/"Elysium.html").touch()
            (root/"elysium-version.txt").write_text("40")
            with socket.socket() as sk:sk.bind(("127.0.0.1",0));port=sk.getsockname()[1]
            code=("from pathlib import Path;import elysium_update as u,desktop_tools as d;"
                  f"u.PORTS['public']={port};d.wol_marker=lambda i:None;assert u.serve(Path({str(root)!r}),'public') is True")
            proc=subprocess.Popen([sys.executable,"-B","-c",code],cwd=Path(u.__file__).parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                origin=f"http://127.0.0.1:{port}";opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                for _ in range(60):
                    try:
                        with opener.open(origin+"/desktop",timeout=.5) as res:page=res.read().decode()
                        break
                    except OSError:time.sleep(.1)
                else:self.fail("Local helper did not start.")
                token=re.search(r'name="token" value="([A-Za-z0-9_-]+)"',page)[1]
                with self.assertRaises(urllib.error.HTTPError) as invalid:
                    opener.open(urllib.request.Request(origin+"/restart-helper",data=b"token=bad",headers={"Origin":origin}),timeout=3)
                self.assertEqual(invalid.exception.code,403)
                with opener.open(urllib.request.Request(origin+"/restart-helper",data=("token="+token).encode(),headers={"Origin":origin}),timeout=5) as res:
                    self.assertIn("Restarting local Elysium helper",res.read().decode())
                proc.wait(timeout=5);self.assertEqual(proc.returncode,0)
            finally:
                if proc.poll() is None:proc.terminate();proc.wait(timeout=5)

    def test_native_main_restarts_only_after_update(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"start_launcher.py").write_text("--retry-start")
            with patch.object(u,"__file__",str(root/"elysium_update.py")),patch.object(sys,"argv",["elysium_update.py","--channel","private"]),patch.object(u,"serve",return_value=True),patch.object(u.subprocess,"Popen") as launch:
                u.main()
                self.assertEqual(launch.call_args.args[0],[sys.executable,str(root.resolve()/"start_launcher.py"),"--no-open","--retry-start"])
            with patch.object(u,"__file__",str(root/"elysium_update.py")),patch.object(sys,"argv",["elysium_update.py"]),patch.object(u,"serve",return_value=False),patch.object(u.subprocess,"Popen") as launch:
                u.main()
                launch.assert_not_called()
if __name__=="__main__":unittest.main()
