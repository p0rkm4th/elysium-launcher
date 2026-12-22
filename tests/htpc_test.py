import json,re,socket,subprocess,sys,tempfile,time,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop_tools as d
import elysium_update as u

class Dashboards(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name);self.root=self.home/"Elysium-TV";self.app=self.root/"Elysium"
        self.app.mkdir(parents=True);(self.app/"Elysium.html").write_text("test")
        self.install=u.Install(self.root,"public")
        patch.object(Path,"home",return_value=self.home).start();self.addCleanup(patch.stopall)
    def test_native_dashboard_theme_tokens(self):
        look=d.dashboard_look("102030-223344-405060-dbeeff-9cbad4;game-cyber-red;dashboard")
        self.assertIn("--look-base:#102030",d.dashboard_look_css(look))
        self.assertIn("max-width:64rem",d.dashboard_look_css(look))
        self.assertIn("monospace",d.dashboard_look_css(look))
        self.assertIsNone(d.dashboard_look("102030-223344-405060-dbeeff-9cbad4;</style>;dashboard"))
    def test_cpu_delta_and_sensor_selection(self):
        self.assertEqual(d._htpc_cpu_delta((100,50),(200,80)),70)
        self.assertIsNone(d._htpc_cpu_delta((100,50),(100,50)))
        self.assertIsNone(d._htpc_cpu_delta((100,50),(200,180)))
        r=self.root/"sys";a=r/"class/hwmon/hwmon0";a.mkdir(parents=True)
        (a/"name").write_text("k10temp")
        (a/"temp1_label").write_text("Tctl");(a/"temp1_input").write_text("99000")
        (a/"temp2_label").write_text("Tdie");(a/"temp2_input").write_text("55000")
        t=r/"class/thermal/thermal_zone0";t.mkdir(parents=True);(t/"type").write_text("acpitz");(t/"temp").write_text("110000")
        self.assertEqual(d._htpc_linux_temperature(r),55)
        (a/"temp2_label").unlink();self.assertIsNone(d._htpc_linux_temperature(r))
    def test_snapshot_no_network_and_unavailable(self):
        with patch.object(d,"_htpc_linux_temperature",return_value=None),patch.object(d.shutil,"which",return_value=None),patch("socket.socket") as network:
            report=d.htpc_snapshot(self.install)
        network.assert_not_called()
        self.assertIn("CPU load",report);self.assertIn("Install volume",report)
        self.assertEqual(report["CPU temperature"],"Unavailable")
        self.assertEqual(report["Audio output"],"Unavailable")
    def test_target_validation_and_read_only_clients(self):
        for address in ("8.8.8.8","127.0.0.1","http://192.168.1.2","192.168.1.2:22","host.example.com"):
            with self.assertRaises(ValueError):d.remote_play_values("moon","PC",address)
        with self.assertRaises(ValueError):d.remote_play_values("evil","PC","")
        with patch("socket.socket") as network,patch.object(d.shutil,"which",return_value=None):
            d.remote_play_save(self.install,"moon","<PC>","192.168.1.2")
            d.remote_play_save(self.install,"steam","Laptop","100.100.0.2")
            page=d.remote_play_page(self.install,"token")
            self.assertIn("&lt;PC&gt;",page);self.assertNotIn("<PC>",page)
            self.assertIn("Reachability not checked",page);self.assertIn("elysium://moon",page)
            self.assertEqual(len(d.remote_play_targets(self.install)),2)
            self.assertEqual(d.remote_play_targets(u.Install(self.root,"private")),[])
            d.remote_play_remove(self.install,0);self.assertEqual(len(d.remote_play_targets(self.install)),1)
        network.assert_not_called()
    def test_bound_and_symlink(self):
        for i in range(8):d.remote_play_save(self.install,"moon",str(i),"")
        with self.assertRaises(ValueError):d.remote_play_save(self.install,"moon","ninth","")
        p=d.remote_play_file(self.install);p.unlink();other=self.home/"outside";other.write_text("untouched")
        try:p.symlink_to(other)
        except OSError:self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):d.remote_play_save(self.install,"moon","x","")
        self.assertEqual(other.read_text(),"untouched")
    def test_real_http_local_and_origin_csrf(self):
        with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        code=("import elysium_update as u,desktop_tools as d;from pathlib import Path;"
              "Path.home=classmethod(lambda cls:Path("+repr(str(self.home))+"));"
              "d.htpc_snapshot=lambda install:{'CPU load':'fixture','CPU temperature':'Unavailable'};"
              "d.remote_play_ready=lambda install:{k:'Not checked' for k in d.REMOTE_PLAY_CLIENTS};"
              "u.PORTS['public']="+str(port)+";u.serve(Path("+repr(str(self.root))+"),'public')")
        proc=subprocess.Popen([sys.executable,"-c",code],cwd=Path(d.__file__).resolve().parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.addCleanup(lambda:(proc.terminate(),proc.wait(timeout=5)))
        origin=f"http://127.0.0.1:{port}";opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for i in range(60):
            try:
                with opener.open(origin+"/htpc",timeout=.5) as r:htpc=r.read().decode()
                break
            except OSError:time.sleep(.05)
        else:self.fail("Native dashboard unavailable.")
        self.assertIn("fixture",htpc);self.assertIn("Unavailable",htpc)
        with opener.open(origin+"/remote-play",timeout=2) as r:remote=r.read().decode()
        self.assertIn("No devices saved",remote)
        nonce=re.search(r'name="token" value="([^"]+)"',remote).group(1)
        for headers,data in (({},f"token={nonce}"),({"Origin":origin},"token=bad"),({"Origin":"https://example.org"},f"token={nonce}")):
            with self.assertRaises(urllib.error.HTTPError) as ex:opener.open(urllib.request.Request(origin+"/remote-play-save",data=data.encode(),headers=headers),timeout=2)
            self.assertEqual(ex.exception.code,403)
        self.assertEqual(d.remote_play_targets(self.install),[])
        data=f"token={nonce}&client=moon&label=PC&address=192.168.1.5"
        with opener.open(urllib.request.Request(origin+"/remote-play-save",data=data.encode(),headers={"Origin":origin}),timeout=2) as r:self.assertIn(b"No connection, scan, wake or pairing attempted",r.read())
        self.assertEqual(len(d.remote_play_targets(self.install)),1)
if __name__=="__main__":unittest.main()
