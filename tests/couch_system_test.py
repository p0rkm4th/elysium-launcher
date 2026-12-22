import unittest
from unittest.mock import patch
from desktop_tools import CouchSleep,couch_volume,couch_suspend

class CouchSystemTest(unittest.TestCase):
    def test_timer(self):
        ticks=[100.]
        timer=CouchSleep(lambda:ticks[0])
        with self.assertRaises(ValueError):timer.arm(1)
        timer.arm(15)
        self.assertEqual(timer.remaining(),900)
        ticks[0]=999
        self.assertFalse(timer.expire(suspend=lambda:self.fail("Early suspend")))
        ticks[0]=1000
        self.assertTrue(timer.expire(suspend=lambda:"Sleep requested."))
        self.assertIsNone(timer.remaining())
        self.assertFalse(timer.expire(suspend=lambda:self.fail("Duplicate suspend")))
    def test_cancel_and_busy(self):
        ticks=[0.]
        timer=CouchSleep(lambda:ticks[0]);timer.arm(30);timer.cancel()
        ticks[0]=5000.
        self.assertFalse(timer.expire(suspend=lambda:self.fail("Cancelled")))
        timer.arm(15);ticks[0]=6000.
        self.assertFalse(timer.expire(True,suspend=lambda:self.fail("Install underway")))
        self.assertIn("Play Setup",timer.status)
    def test_error_visible(self):
        ticks=[0.]
        timer=CouchSleep(lambda:ticks[0]);timer.arm(15);ticks[0]=1000
        def failure():raise OSError("permission")
        self.assertFalse(timer.expire(suspend=failure));self.assertIn("permission",timer.status)
    @patch("desktop_tools.os.name","posix")
    @patch("desktop_tools.shutil.which",return_value="/usr/bin/wpctl")
    @patch("desktop_tools.subprocess.run")
    def test_relative_volume(self, run, which):
        self.assertEqual(couch_volume("up"),"Volume increased.")
        self.assertEqual(run.call_args.args[0],["/usr/bin/wpctl","set-volume","-l","1.0","@DEFAULT_AUDIO_SINK@","5%+"])
        with self.assertRaises(ValueError):couch_volume("rm -rf /")
        self.assertEqual(run.call_count,1)
    @patch("desktop_tools.os.name","posix")
    @patch("desktop_tools.shutil.which",return_value="/usr/bin/systemctl")
    @patch("desktop_tools.subprocess.run")
    def test_system_sleep_command(self,run,which):
        self.assertEqual(couch_suspend(),"Sleep requested.")
        self.assertEqual(run.call_args.args[0],["/usr/bin/systemctl","suspend"])

    def test_native_authenticated_routes(self):
        import re,socket,tempfile,sys,subprocess,time,urllib.request,urllib.error
        from pathlib import Path
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);(root/"Elysium").mkdir();(root/"Elysium"/"Elysium.html").write_text("fixture");(root/"elysium-version.txt").write_text("40")
            with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
            code=("import elysium_update as u,desktop_tools as d;from pathlib import Path;d.couch_volume=lambda action:'Mock volume '+action;d.couch_suspend=lambda:None;d.appliance_configure=lambda root,channel,enable:'Mock TV mode '+str(enable);u.PORTS['public']="+str(port)+";u.serve(Path("+repr(str(root))+"),'public')")
            proc=subprocess.Popen([sys.executable,"-c",code],cwd=Path(__file__).resolve().parents[1],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                origin=f"http://127.0.0.1:{port}";opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                for i in range(50):
                    try:
                        with opener.open(origin+"/couch",timeout=.5) as resp:page=resp.read().decode()
                        break
                    except OSError:time.sleep(.05)
                else:self.fail("No native couch page")
                token=re.search(r'name="token" value="([^"]+)"',page).group(1)
                self.assertIn("No sleep timer is active",page)
                def post(path,body,headers={"Origin":origin}):
                    with opener.open(urllib.request.Request(origin+path,data=body.encode(),headers=headers),timeout=3) as r:return r.read().decode()
                with self.assertRaises(urllib.error.HTTPError) as exc:post("/couch-sleep",f"token={token}&minutes=15",{})
                self.assertEqual(exc.exception.code,403)
                self.assertIn("Choose one",post("/couch-sleep",f"token={token}&minutes=999"))
                self.assertIn("Sleep scheduled in 15 minutes",post("/couch-sleep",f"token={token}&minutes=15"))
                self.assertIn("Sleep timer cancelled",post("/couch-cancel",f"token={token}"))
                self.assertIn("Mock volume up",post("/couch-up",f"token={token}"))
                with opener.open(origin+"/appliance",timeout=2) as r:self.assertIn("Elysium TV appliance mode",r.read().decode())
                self.assertIn("Mock TV mode True",post("/appliance-enable",f"token={token}"))
                self.assertIn("Mock TV mode False",post("/appliance-disable",f"token={token}"))
            finally:proc.terminate();proc.wait(timeout=5)

if __name__=="__main__":unittest.main()
