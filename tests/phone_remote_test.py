import hashlib,json,sys,tempfile,time,urllib.request,urllib.error
from pathlib import Path
from unittest import TestCase,main
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop_tools as d
class Remote(TestCase):
    def test_qr_known_matrix_and_input_limit(self):
        url="http://192.168.1.5:12345/p/abcdefghijklmnopqrstuvwx"
        g=d.pairing_qr_matrix(url)
        self.assertEqual(len(g),33)
        # Independently matched against the MIT QR Code Generator v4-L mask 0.
        self.assertEqual(hashlib.sha256(bytes(int(x) for row in g for x in row)).hexdigest(),"914401515970e69409ebc6ae681501a1751cf9c08e3b736fdb67c40f53ff5c16")
        with self.assertRaises(ValueError):d.pairing_qr_matrix("x"*79)
    def test_reject_public_vpn_and_loopback_addresses(self):
        for ip in ("8.8.8.8","100.64.0.1","127.0.0.1","0.0.0.0","224.0.0.1"):
            with self.assertRaises(ValueError):d.remote_lan_address(ip)
        self.assertEqual(d.remote_lan_address("192.168.1.2"),"192.168.1.2")
    def test_real_http_pairing_actions_and_stop(self):
        with tempfile.TemporaryDirectory() as t,patch.object(d,"remote_lan_address",return_value="127.0.0.1"):
            session=d.PhoneRemote(Path(t))
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                with opener.open(session.url,timeout=3) as r:self.assertIn(b"Elysium remote",r.read())
                for url,body,headers,code in ((session.url+"bad",None,{},403),(session.url+"/command",b"action=select",{},403),(session.url+"/command",b"action=shell",{"Origin":"http://"+session.host},400)):
                    with self.assertRaises(urllib.error.HTTPError) as ex:opener.open(urllib.request.Request(url,data=body,headers=headers),timeout=3)
                    self.assertEqual(ex.exception.code,code)
                res=opener.open(urllib.request.Request(session.url+"/command",data=b"action=right",headers={"Origin":"http://"+session.host}),timeout=3)
                self.assertEqual(res.status,200);res.close()
                state=(Path(t)/"phone-remote-state.js").read_text()
                data=json.loads(state.split(" = ",1)[1].rstrip(";\n"))
                self.assertEqual(data["commands"][0]["action"],"right")
                # Server must not falsely acknowledge a throttled button.
                session.last=time.monotonic()+1
                req=urllib.request.Request(session.url+"/command",data=b"action=keyboard",headers={"Origin":"http://"+session.host})
                with self.assertRaises(urllib.error.HTTPError) as ex:opener.open(req,timeout=3)
                self.assertEqual(ex.exception.code,429)
                self.assertEqual(session.commands[-1]["action"],"right")
                session.last=0
                import elysium_update
                with patch.object(elysium_update,"atomic",side_effect=[PermissionError("transient sharing lock"),None]) as retry:
                    session.publish()
                    self.assertEqual(retry.call_count,2)
                with opener.open(req,timeout=3) as res:self.assertEqual(res.status,200)
                self.assertEqual(session.commands[-1]["action"],"keyboard")
                self.assertNotIn(session.token,state)
            finally:session.stop()
            state=(Path(t)/"phone-remote-state.js").read_text()
            self.assertIn('"active": false',state)
    def test_audio_requires_explicit_pairing_permission(self):
        state={"level":40,"muted":False,"default":"1","devices":[{"id":"1","name":"TV"}],"switchable":True,"settings":False}
        with tempfile.TemporaryDirectory() as t,patch.object(d,"remote_lan_address",return_value="127.0.0.1"),patch.object(d,"audio_snapshot",return_value=state),patch.object(d,"audio_action",return_value="System volume: 45%.") as action:
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for enabled in (False,True):
                session=d.PhoneRemote(Path(t),audio=enabled)
                try:
                    page=opener.open(session.url,timeout=3).read().decode()
                    self.assertEqual("Refresh audio" in page,enabled)
                    request=urllib.request.Request(session.url+"/command",data=b"action=audio-up",headers={"Origin":"http://"+session.host})
                    if not enabled:
                        with self.assertRaises(urllib.error.HTTPError) as err:opener.open(request,timeout=3)
                        self.assertEqual(err.exception.code,400)
                        action.assert_not_called()
                    else:
                        with opener.open(request,timeout=3) as r:self.assertIn("System volume: 45%",r.read().decode())
                        action.assert_called_once_with("up","")
                        self.assertFalse(session.commands)
                finally:session.stop()
    def test_companion_queue_persistence_and_validation(self):
        from urllib.parse import urlencode
        with tempfile.TemporaryDirectory() as t,patch.object(d,"remote_lan_address",return_value="127.0.0.1"):
            app=Path(t);session=d.PhoneRemote(app)
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def submit(session,fields):
                request=urllib.request.Request(session.url+"/command",data=urlencode(fields).encode(),headers={"Origin":"http://"+session.host})
                with opener.open(request,timeout=3) as response:return response.read().decode()
            try:
                with opener.open(session.url,timeout=3) as response:
                    page=response.read().decode()
                self.assertIn("Companion dashboard",page);self.assertIn("Swipe navigation pad",page)
                for fields in ({"action":"queue-add","title":"bad","url":"javascript:alert(1)"},{"action":"queue-add","title":"bad","url":"https://user:pass@example.com"},{"action":"text","text":"x"*181}):
                    with self.assertRaises(urllib.error.HTTPError) as ex:submit(session,fields)
                    self.assertEqual(ex.exception.code,400)
                self.assertIn("Test movie",submit(session,{"action":"queue-add","title":"Test movie","url":"https://example.com/watch"}))
                self.assertIn("Another title",submit(session,{"action":"queue-add","title":"Another title"}))
                item=session.queue[0]["id"]
                self.assertEqual(len(session.queue),2)
                submit(session,{"action":"text","text":"Watch title"})
                self.assertEqual(session.commands[-1]["text"],"Watch title")
                self.assertNotIn(session.token,(app/"phone-remote-state.js").read_text())
                self.assertNotIn("Test movie",submit(session,{"action":"queue-remove","item":item}))
            finally:session.stop()
            self.assertEqual([x["title"] for x in d.companion_saved_queue(app)],["Another title"])
            session2=d.PhoneRemote(app)
            try:self.assertEqual([x["title"] for x in session2.queue],["Another title"])
            finally:session2.stop()
            d.companion_remove_queue(app,None)
            self.assertEqual(d.companion_saved_queue(app),[])

if __name__=="__main__":main()
