import json,re,socket,subprocess,sys,tempfile,time,unittest,urllib.request,urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop_tools as d,elysium_update as u
class TargetStatus(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name);root=self.home/"Elysium-TV";app=root/"Elysium";app.mkdir(parents=True)
        (app/"Elysium.html").write_text("fixture");self.install=u.Install(root,"public")
        patch.object(Path,"home",return_value=self.home).start();self.addCleanup(patch.stopall)
    def test_tailscale_exact_match_does_not_disclose_other_peers(self):
        data={"BackendState":"Running","Peer":{"a":{"TailscaleIPs":["100.100.0.2"],"Online":True,"HostName":"secret"},"b":{"TailscaleIPs":["100.100.0.3"],"Online":False},"c":{"TailscaleIPs":["100.100.0.4"],"Online":True,"HostName":"other"}}}
        with patch.object(d.shutil,"which",return_value="tailscale"),patch.object(d,"_htpc_command",return_value=json.dumps(data)) as cmd:
            result=d._remote_play_tailscale_status({"100.100.0.2","100.100.0.3"})
        cmd.assert_called_once_with(["tailscale","status","--json"],3)
        self.assertEqual(set(result),{"100.100.0.2","100.100.0.3"});self.assertIn("reports online",result["100.100.0.2"]);self.assertIn("unverified",result["100.100.0.3"]);self.assertNotIn("secret",str(result))
    def test_ping_only_one_per_saved_eligible_IP(self):
        for client,label,ip in (("moon","pc","192.168.1.5"),("steam","same","192.168.1.5"),("steam","other","192.168.1.6"),("moon","tail","100.100.0.3"),("moon","remote","192.168.2.5"),("moon","broadcast","192.168.1.127"),("steam","cgnat","100.100.0.9"),("ps5","blank","")):d.remote_play_save(self.install,client,label,ip)
        with patch.object(d,"_remote_play_tailscale_status",return_value={"100.100.0.3":"Tailscale reports online"}) as tailscale,patch.object(d,"wol_interfaces",return_value=[("192.168.1.20",25)]),patch.object(d,"_remote_play_ping",return_value="ICMP response received") as ping:
            result=d.remote_play_check(self.install)
        self.assertEqual(set(x.args[0] for x in ping.call_args_list),{"192.168.1.5","192.168.1.6"});self.assertEqual(ping.call_count,2)
        self.assertIn("not probed",result["192.168.1.127"]);self.assertIn("not probed",result["100.100.0.9"]);self.assertIn("not probed",result["192.168.2.5"]);self.assertIn("online",result["100.100.0.3"])
        self.assertNotIn("",result);self.assertEqual(len(tailscale.call_args.args[0]),6)
    def test_local_subnet_broadcast_overlap_refused(self):
        self.assertFalse(d._remote_play_ping_allowed("192.168.1.127",[("192.168.1.2",16),("192.168.1.2",25)]))
        self.assertFalse(d._remote_play_ping_allowed("192.168.1.255",[("192.168.1.2",16)]))
        self.assertFalse(d._remote_play_ping_allowed("100.100.0.3",[("100.100.0.2",10)]))
        self.assertTrue(d._remote_play_ping_allowed("192.168.1.5",[("192.168.1.2",24)]))
    def test_windows_ping_unreachable_not_success_one_fixed_request(self):
        with patch.object(d.os,"name","nt"),patch.object(d.shutil,"which",return_value="ping.exe"),patch.object(subprocess,"CREATE_NO_WINDOW",0,create=True),patch.object(subprocess,"run",return_value=SimpleNamespace(returncode=0,stdout="Reply from 192.168.1.1: Destination host unreachable.")) as run:
            self.assertIn("No ICMP response verified",d._remote_play_ping("192.168.1.5"))
            run.assert_called_once();self.assertEqual(run.call_args.args[0],["ping.exe","-4","-n","1","-w","1000","192.168.1.5"])
        with patch.object(d.os,"name","nt"),patch.object(d.shutil,"which",return_value="ping.exe"),patch.object(subprocess,"CREATE_NO_WINDOW",0,create=True),patch.object(subprocess,"run",return_value=SimpleNamespace(returncode=0,stdout="Reply from 192.168.1.5: bytes=32 time<1ms TTL=64")):
            self.assertIn("response received",d._remote_play_ping("192.168.1.5"))
    def test_native_http_get_does_not_check_and_auth_post(self):
        d.remote_play_save(self.install,"moon","PC","192.168.1.5")
        with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        code=("import elysium_update as u,desktop_tools as d;from pathlib import Path;"
              "Path.home=classmethod(lambda cls:Path("+repr(str(self.home))+"));"
              "d.remote_play_ready=lambda install:{k:'Not checked' for k in d.REMOTE_PLAY_CLIENTS};"
              "d.remote_play_check=lambda install:{'192.168.1.5':'MOCK EXPLICIT RESPONSE'};"
              "u.PORTS['public']="+str(port)+";u.serve(Path("+repr(str(self.install.root))+"),'public')")
        proc=subprocess.Popen([sys.executable,"-c",code],cwd=Path(d.__file__).resolve().parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.addCleanup(lambda:(proc.terminate(),proc.wait(timeout=5)))
        origin=f"http://127.0.0.1:{port}";opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for i in range(60):
            try:
                with opener.open(origin+"/remote-play?look=102030-223344-405060-dbeeff-9cbad4%3Bgame-cyber-red%3Bdashboard",timeout=.5) as r:page=r.read().decode()
                break
            except OSError:time.sleep(.05)
        else:self.fail("Native target page unavailable")
        self.assertIn("--look-base:#102030",page);self.assertIn("Reachability not checked",page);self.assertIn("Check configured targets",page);self.assertNotIn("MOCK EXPLICIT RESPONSE",page)
        nonce=re.search(r'name="token" value="([^"]+)"',page).group(1)
        for headers,data in (({},f"token={nonce}"),({"Origin":origin},"token=bad"),({"Origin":"https://example.org"},f"token={nonce}")):
            with self.assertRaises(urllib.error.HTTPError) as ex:opener.open(urllib.request.Request(origin+"/remote-play-check",data=data.encode(),headers=headers),timeout=2)
            self.assertEqual(ex.exception.code,403)
        with opener.open(urllib.request.Request(origin+"/remote-play-check",data=f"token={nonce}".encode(),headers={"Origin":origin}),timeout=2) as r:
            body=r.read();self.assertIn(b"MOCK EXPLICIT RESPONSE",body);self.assertIn(b"--look-base:#102030",body)
        with opener.open(origin+"/remote-play",timeout=2) as r:self.assertNotIn(b"MOCK EXPLICIT RESPONSE",r.read())
if __name__=="__main__":unittest.main()
