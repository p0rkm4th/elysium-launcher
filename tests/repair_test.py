import hashlib,io,json,re,subprocess,sys,tempfile,time,unittest,urllib.request,urllib.error,zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop_tools as d
import elysium_update as u

class Repair(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.app=self.root/"Elysium";self.folder=self.app/"Results";self.folder.mkdir(parents=True)
        (self.app/"Elysium.html").write_text("fixture")
        (self.root/"elysium-version.txt").write_text("40")
        self.manifest={"manifest_version":3,"version":"4.3","content_scripts":[{"js":["results.js","helper.js"],"css":["start.css"]}]}
        (self.folder/"manifest.json").write_text(json.dumps(self.manifest))
        for name in d.REPAIR_EXTENSION_FILES-{"start.css","helper.js"}:(self.folder/name).write_text("existing "+name)
        (self.app/"personal-settings.json").write_text("DO NOT CHANGE")
    def archive(self,channel,version=40):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            z.writestr("update.json",json.dumps({"version":version,"channel":channel}))
            z.writestr("Results/helper.js","restored helper")
            z.writestr("Results/history.css","this existing file must remain unchanged")
        return b.getvalue()
    def test_report_read_only_and_outdated(self):
        for channel in ("private","public"):
            install=u.Install(self.root,channel)
            with patch.object(d,"find_brave",return_value=[]),patch.object(u,"latest") as online:
                checks={x["name"]:x for x in d.repair_report(install,["Flashpoint setup stopped: fixture"],False)}
            online.assert_not_called()
            self.assertEqual(checks["Installation"]["status"],"attention")
            self.assertEqual(checks["Helper version"]["status"],"attention")
            self.assertEqual(checks["Play setup"]["status"],"attention")
            self.assertEqual(checks["Helper files"]["actions"],["stylesheet","release"])
            self.assertFalse((self.folder/"helper.js").exists())
            self.assertEqual((self.app/"personal-settings.json").read_text(),"DO NOT CHANGE")
    def test_verified_release_can_restore_only_missing(self):
        for channel in ("public","private"):
            install=u.Install(self.root,channel)
            data=self.archive(channel)
            with patch.object(u,"latest",return_value=(40,("fixture",hashlib.sha256(data).hexdigest(),len(data)))),patch.object(u,"fetch",return_value=data):
                self.assertIn("Restored helper.js",d.restore_missing_release_extension(install))
            self.assertEqual((self.folder/"helper.js").read_text(),"restored helper")
            self.assertEqual((self.folder/"results.js").read_text(),"existing results.js")
            self.assertEqual((self.folder/"history.css").read_text(),"existing history.css")
            self.assertEqual((self.app/"personal-settings.json").read_text(),"DO NOT CHANGE")
            self.assertFalse((self.folder/"start.css").exists())
            (self.folder/"helper.js").unlink()
    def test_digest_wrong_version_and_wrong_edition_no_write(self):
        install=u.Install(self.root,"private")
        for data,version,digest in ((self.archive("private"),41,None),(self.archive("public"),40,None),(self.archive("private"),40,"0"*64)):
            with patch.object(u,"latest",return_value=(version,("fixture",digest or hashlib.sha256(data).hexdigest(),len(data)))),patch.object(u,"fetch",return_value=data):
                with self.assertRaises(ValueError):d.restore_missing_release_extension(install)
            self.assertFalse((self.folder/"helper.js").exists())
    def test_one_click_repairs_exact_testing_revision(self):
        install=u.Install(self.root,"private")
        (install.state/"test-revision").write_text("12")
        data=self.archive("private")
        asset=("fixture",hashlib.sha256(data).hexdigest(),len(data))
        with patch.object(u,"latest_test",return_value=(12,asset)),patch.object(u,"latest") as stable,patch.object(u,"fetch",return_value=data):
            self.assertIn("Results/helper.js",d.repair_all_missing(install))
            stable.assert_not_called()
        self.assertEqual((self.folder/"helper.js").read_text(),"restored helper")
        self.assertEqual((self.folder/"history.css").read_text(),"existing history.css")
        self.assertEqual((self.folder/"start.css").read_bytes(),u.EXTENSION_START_CSS)
        self.assertEqual((self.app/"personal-settings.json").read_text(),"DO NOT CHANGE")
        (self.folder/"helper.js").unlink()
        with patch.object(u,"latest_test",return_value=(13,asset)),patch.object(u,"fetch") as download:
            with self.assertRaisesRegex(ValueError,"exact installed build"):d.repair_all_missing(install)
            download.assert_not_called()
        self.assertFalse((self.folder/"helper.js").exists())
    def test_symlink_refused(self):
        install=u.Install(self.root,"private")
        outside=self.root/"outside";outside.write_text("unchanged")
        try:(self.folder/"helper.js").symlink_to(outside)
        except OSError:self.skipTest("Symlinks unavailable")
        with patch.object(u,"latest") as online:
            with self.assertRaises(ValueError):d.restore_missing_release_extension(install)
        online.assert_not_called()
        self.assertEqual(outside.read_text(),"unchanged")
    def test_native_endpoint_csrf_and_stylesheet(self):
        # Real loopback subprocess, dynamically allocated port, no network use.
        import socket
        with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        code="import elysium_update as u,desktop_tools as d;from pathlib import Path;d.find_brave=lambda:[];u.PORTS['private']="+str(port)+";u.serve(Path("+repr(str(self.root))+"),'private')"
        proc=subprocess.Popen([sys.executable,"-c",code],cwd=Path(__file__).resolve().parents[1],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.addCleanup(lambda:(proc.terminate(),proc.wait(timeout=5)))
        origin=f"http://127.0.0.1:{port}"
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for i in range(60):
            try:
                with opener.open(origin+"/repair",timeout=.5) as r:page=r.read().decode()
                break
            except OSError:time.sleep(.05)
        else:self.fail("Repair endpoint not available")
        self.assertIn("Elysium Repair Center",page)
        token=re.search(r'name="token" value="([^"]+)"',page).group(1)
        self.assertFalse((self.folder/"start.css").exists())
        for headers,data in (({},f"token={token}"),({"Origin":origin},"token=bad"),({"Origin":"https://example.org"},f"token={token}")):
            with self.assertRaises(urllib.error.HTTPError) as exc:opener.open(urllib.request.Request(origin+"/repair-stylesheet",data=data.encode(),headers=headers),timeout=2)
            self.assertEqual(exc.exception.code,403)
        self.assertFalse((self.folder/"start.css").exists())
        with opener.open(urllib.request.Request(origin+"/repair-stylesheet",data=f"token={token}".encode(),headers={"Origin":origin}),timeout=2) as r:page=r.read().decode()
        self.assertIn("Stylesheet checked",page)
        self.assertEqual((self.folder/"start.css").read_bytes(),u.EXTENSION_START_CSS)
        self.assertEqual((self.app/"personal-settings.json").read_text(),"DO NOT CHANGE")
if __name__=="__main__":unittest.main()
