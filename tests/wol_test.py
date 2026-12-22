import unittest,tempfile,sys,re,subprocess,time,urllib.request,urllib.error,socket
from pathlib import Path
from unittest.mock import patch, MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop_tools as d
import elysium_update as u

class WakeOnLan(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name);self.root=self.home/"Elysium-TV";self.app=self.root/"Elysium"
        self.app.mkdir(parents=True);(self.app/"Elysium.html").write_text("fixture")
        self.install=u.Install(self.root,"public")
        self.addCleanup(patch.stopall)
        patch.object(Path,"home",return_value=self.home).start()
        patch.object(d,"wol_interfaces",return_value=[("192.168.1.23",24),("10.0.1.20",16)]).start()
    def test_validation(self):
        for mac in ("00:00:00:00:00:00","ff:ff:ff:ff:ff:ff","01:22:33:44:55:66","bad","00:12:34:56:78:90;"):
            with self.assertRaises(ValueError):d.wol_values(mac,"192.168.1.255")
        for addr in ("255.255.255.255","127.0.0.1","8.8.8.8","100.64.0.1","169.254.255.255"):
            with self.assertRaises(ValueError):d.wol_values("00:12:34:56:78:90",addr)
        for addr in ("192.168.1.99","192.168.2.255","10.0.1.255","10.1.255.255"):
            with self.assertRaises(ValueError):d.wol_source(addr)
        self.assertEqual(d.wol_source("192.168.1.255"),"192.168.1.23")
        self.assertEqual(d.wol_source("10.0.255.255"),"10.0.1.20")
        with self.assertRaises(ValueError):d.wol_values("00:12:34:56:78:90","192.168.1.255","http://example.org")
    def test_save_never_sends_and_one_packet_after_explicit_request(self):
        with patch("socket.socket") as sock_type:
            sock=sock_type.return_value.__enter__.return_value
            sock.sendto.return_value=102
            d.wol_save(self.install,"00-12-34-56-78-90","192.168.1.255","moon",True)
            sock_type.assert_not_called()
            self.assertEqual((self.app/"wol-play-state.js").read_text(),"window.ElysiumWakePlay = true;\n")
            self.assertIn("One wake packet was sent",d.wol_send(self.install))
            sock_type.assert_called_once_with(socket.AF_INET,socket.SOCK_DGRAM)
            sock.bind.assert_called_once_with(("192.168.1.23",0))
            sock.setsockopt.assert_called_once_with(socket.SOL_SOCKET,socket.SO_BROADCAST,1)
            sock.sendto.assert_called_once_with(b"\xff"*6+bytes.fromhex("001234567890")*16,("192.168.1.255",9))
            self.assertEqual(d.wol_load(self.install)["client"],"moon")
            self.assertIn('href="elysium://moon"',d.wol_page(self.install,"nonce"))
            d.wol_forget(self.install);self.assertIsNone(d.wol_load(self.install))
            self.assertIn("false",(self.app/"wol-play-state.js").read_text())
    def test_no_send_if_subnet_changed_and_config_survives_app_reinstall(self):
        d.wol_save(self.install,"001234567890","192.168.1.255","steam")
        p=d.wol_config_file(self.install);self.assertEqual(p.parent.parent,self.home)
        self.assertNotIn(self.root,p.parents)
        with patch.object(d,"wol_interfaces",return_value=[("192.168.2.12",24)]),patch("socket.socket") as sock:
            with self.assertRaises(ValueError):d.wol_send(self.install)
            sock.assert_not_called()
        self.assertIsNone(d.wol_load(u.Install(self.root,"private")))
        self.assertEqual(d.wol_load(u.Install(self.root,"public"))["mac"],"00:12:34:56:78:90")
    def test_unsafe_config_file_not_followed(self):
        p=d.wol_config_file(self.install,True);other=self.home/"outside";other.write_text("unchanged")
        try:p.symlink_to(other)
        except OSError:self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):d.wol_save(self.install,"001234567890","192.168.1.255")
        with self.assertRaises(ValueError):d.wol_forget(self.install)
        self.assertEqual(other.read_text(),"unchanged")
    def test_native_page_authenticated_forms(self):
        # Real loopback only; wol_send mocked: no wake traffic sent.
        with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        code=("import elysium_update as u,desktop_tools as d;from pathlib import Path;"
              "d.wol_interfaces=lambda:[('192.168.1.23',24)];"
              "Path.home=classmethod(lambda cls:Path("+repr(str(self.home))+"));"
              "d.wol_send=lambda install:'MOCKED SEND';"
              "u.PORTS['public']="+str(port)+";u.serve(Path("+repr(str(self.root))+"),'public')")
        proc=subprocess.Popen([sys.executable,"-c",code],cwd=Path(d.__file__).resolve().parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.addCleanup(lambda:(proc.terminate(),proc.wait(timeout=5)))
        url=f"http://127.0.0.1:{port}";opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(60):
            try:
                with opener.open(url+"/wol",timeout=.5) as r:page=r.read().decode()
                break
            except OSError:time.sleep(.05)
        else:self.fail("Wake page unavailable")
        self.assertIn("Wake gaming PC",page);self.assertNotIn('action="/wol-send"',page)
        self.assertFalse(d.wol_config_file(self.install).exists())
        nonce=re.search(r'name="token" value="([^"]+)"',page).group(1)
        for headers,data in (({},f"token={nonce}"),({"Origin":url},"token=bad"),({"Origin":"https://example.org"},f"token={nonce}")):
            with self.assertRaises(urllib.error.HTTPError) as ex:opener.open(urllib.request.Request(url+"/wol-send",data=data.encode(),headers=headers),timeout=2)
            self.assertEqual(ex.exception.code,403)
        save=f"token={nonce}&mac=001234567890&broadcast=192.168.1.255&client=moon&show=yes"
        with opener.open(urllib.request.Request(url+"/wol-save",data=save.encode(),headers={"Origin":url}),timeout=2) as r:page=r.read().decode()
        self.assertIn("No packet was sent",page);self.assertIn('action="/wol-send"',page);self.assertIn("elysium://moon",page)
        self.assertNotIn("MOCKED SEND",page)
        with opener.open(urllib.request.Request(url+"/wol-send",data=f"token={nonce}".encode(),headers={"Origin":url}),timeout=2) as r:self.assertIn(b"MOCKED SEND",r.read())
if __name__=="__main__":unittest.main()
