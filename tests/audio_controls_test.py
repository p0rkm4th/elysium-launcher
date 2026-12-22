import json
import subprocess
import unittest
from unittest.mock import patch
import desktop_tools as a

PULSE=[{"index":1,"name":"alsa_output.hdmi","description":"TV & Speakers","mute":False,"volume":{"front-left":{"value_percent":"35%"},"front-right":{"value_percent":"45%"}}},
       {"index":2,"name":"alsa_output.analog","description":"Desk <script>","mute":True,"volume":{"mono":{"value_percent":"45%"}}}]
WIRE="""PipeWire 'pipewire-0'
Audio
 ├─ Devices:
 │      42. Sound Card
 ├─ Sinks:
 │  *   51. HDMI Output                    [vol: 0.40]
 │      72. USB Headset                    [vol: 0.45 MUTED]
 ├─ Sources:
 │  *   52. Microphone                     [vol: 0.80]
 └─ Streams:
"""
def pulse(rows=PULSE,default="alsa_output.hdmi"):
    return [json.dumps(rows),default]

class AudioTest(unittest.TestCase):
    def test_wire_only_playback_devices(self):
        with patch.object(a,"_audio_command",side_effect=[WIRE,"Volume: 0.40 [MUTED]"]):
            s=a._audio_wire_snapshot("wpctl")
        self.assertEqual(s["default"],"51")
        self.assertEqual(s["level"],40);self.assertTrue(s["muted"])
        self.assertEqual([x["id"] for x in s["devices"]],["51","72"])
        self.assertEqual(s["devices"][0]["name"],"HDMI Output")
    def test_pulse_volume_and_sanitized_render(self):
        with patch.object(a,"_audio_command",side_effect=pulse()):
            s=a._audio_pulse_snapshot("pactl")
        self.assertEqual(s["level"],40);self.assertEqual(s["default"],"1")
        page=a.audio_panel("secret<&",s)
        self.assertIn("TV &amp; Speakers",page);self.assertIn("Desk &lt;script&gt;",page)
        self.assertIn('action="/audio-action"',page)
        self.assertIn('value="secret&lt;&amp;"',page)
        self.assertNotIn("alsa_output.hdmi",page)
        self.assertIn('value="output"',page)
    def test_audio_selection_rejects_stale_or_command_inputs(self):
        with patch.object(a,"_audio_command",side_effect=pulse()):
            s=a._audio_pulse_snapshot("pactl")
        with patch.object(a,"_audio_backend",return_value=("pactl","/usr/bin/pactl",s)),patch.object(a,"_audio_command") as cmd:
            for target in ("2; rm","-1","9","1\n"):
                with self.assertRaises(ValueError):a.audio_action("output",target)
            cmd.assert_not_called()
        with patch.object(a,"_audio_backend",return_value=("pactl","/usr/bin/pactl",s)),patch.object(a,"_audio_command",side_effect=["",*pulse(default="alsa_output.analog")]) as cmd:
            self.assertIn("Default playback output",a.audio_action("output","2"))
            self.assertEqual(cmd.call_args_list[0].args,("/usr/bin/pactl","set-default-sink","alsa_output.analog"))
        with patch.object(a,"_audio_backend",return_value=("pactl","/usr/bin/pactl",s)),patch.object(a,"_audio_command",side_effect=["",*pulse()]):
            with self.assertRaisesRegex(ValueError,"could not be verified"):a.audio_action("output","2")
    def test_verify_volume_and_mute_on_windows(self):
        before={"level":40,"muted":False,"switchable":False}
        with patch.object(a,"_audio_backend",return_value=("windows",None,before)),patch.object(a,"_audio_windows",return_value=dict(before,level=45)) as win:
            self.assertEqual(a.audio_action("up"),"System volume: 45%.")
            win.assert_called_once_with("level",45)
        with patch.object(a,"_audio_backend",return_value=("windows",None,before)),patch.object(a,"_audio_windows",return_value=before):
            with self.assertRaisesRegex(ValueError,"could not be verified"):a.audio_action("mute")
        with patch.object(a,"_audio_backend",return_value=("windows",None,before)),patch.object(a,"_audio_windows",return_value=dict(before,muted=True)):
            self.assertEqual(a.audio_action("mute"),"Audio muted.")
    def test_phone_controls_opt_in_and_no_probes_on_render(self):
        with patch.object(a,"audio_snapshot") as probe:
            html=a.audio_panel(phone=True,path="/p/secret")
            self.assertIn("Refresh audio",html);self.assertNotIn("Volume +",html)
            probe.assert_not_called()
            s={"level":75,"muted":False,"backend":"Windows Core Audio","default":"id","devices":[{"id":"id","name":"HDMI"}],"switchable":False,"settings":True}
            html=a.audio_panel(phone=True,path="/p/secret",snapshot=s,message="Audio unmuted.")
            self.assertIn("audio-up",html);self.assertIn("audio-mute",html)
            self.assertIn('action="/p/secret/command"',html)
            self.assertNotIn('audio-settings',html);probe.assert_not_called()
    def test_unavailable_and_no_false_success(self):
        with patch.object(a,"audio_snapshot",side_effect=ValueError("No endpoint")):
            self.assertIn("Unavailable: No endpoint",a.audio_panel("nonce"))
        with self.assertRaises(ValueError):a.audio_action("exec")

    def test_paired_phone_audio_when_integrated(self):
        import desktop_tools as d
        import tempfile,time,urllib.request,urllib.error
        from pathlib import Path
        from urllib.parse import urlencode
        sample={"backend":"Fixture","level":42,"muted":False,"switchable":True,"settings":False,
                "default":"1","devices":[{"id":"1","name":"TV"},{"id":"2","name":"Headset"}]}
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with tempfile.TemporaryDirectory() as tmp,patch.object(d,"remote_lan_address",return_value="127.0.0.1"),patch.object(d,"audio_snapshot",return_value=sample) as snap,patch.object(d,"audio_action",return_value="Verified output.") as action:
            def post(session,kind,correct=True,**fields):
                headers={"Origin":"http://"+session.host} if correct else {}
                request=urllib.request.Request(session.url+"/command",
                    data=urlencode({"action":kind,**fields}).encode(),headers=headers)
                with opener.open(request,timeout=3) as response:return response.read().decode()
            off=d.PhoneRemote(Path(tmp),audio=False)
            try:
                with opener.open(off.url,timeout=3) as response:self.assertNotIn("Refresh audio",response.read().decode())
                with self.assertRaises(urllib.error.HTTPError):post(off,"audio-up")
                action.assert_not_called();snap.assert_not_called()
            finally:off.stop()
            session=d.PhoneRemote(Path(tmp),audio=True)
            try:
                with opener.open(session.url,timeout=3) as response:self.assertIn("Refresh audio",response.read().decode())
                with self.assertRaises(urllib.error.HTTPError) as err:post(session,"audio-up",correct=False)
                self.assertEqual(err.exception.code,403)
                self.assertIn("TV",post(session,"audio-refresh"))
                action.assert_not_called()
                count=snap.call_count
                session.last=0
                self.assertIn("Verified output.",post(session,"audio-output",target="2"))
                action.assert_called_once_with("output","2")
                self.assertEqual(snap.call_count,count+1)
                session.last=0
                post(session,"right")
                self.assertEqual(snap.call_count,count+1,"normal remote navigation must not issue audio commands")
                session.last=0
                action.side_effect=ValueError("Permission denied")
                with self.assertRaises(urllib.error.HTTPError):post(session,"audio-mute")
            finally:session.stop()

    def test_local_helper_audio_nonce_and_origin(self):
        import re,socket,tempfile,sys,time,urllib.request,urllib.error
        from pathlib import Path
        sample={"backend":"Fixture","level":42,"muted":False,"switchable":True,"settings":False,
                "default":"1","devices":[{"id":"1","name":"TV"},{"id":"2","name":"Headset"}]}
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            (root/"Elysium").mkdir();(root/"Elysium"/"Elysium.html").write_text("fixture")
            (root/"elysium-version.txt").write_text("40")
            with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
            code=("import elysium_update as u,desktop_tools as d;from pathlib import Path;"
                  "d.audio_snapshot=lambda:"+repr(sample)+";"
                  "d.audio_action=lambda action,target:'Verified audio '+action+' '+target;"
                  "u.PORTS['public']="+str(port)+";u.serve(Path("+repr(str(root))+"),'public')")
            proc=subprocess.Popen([sys.executable,"-c",code],cwd=Path(__file__).resolve().parents[1],
                                 stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                origin=f"http://127.0.0.1:{port}"
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                for i in range(50):
                    try:
                        with opener.open(origin+"/couch",timeout=.5) as resp:page=resp.read().decode()
                        break
                    except OSError:time.sleep(.05)
                else:self.fail("No native couch page")
                token=re.search(r'name="token" value="([^"]+)"',page).group(1)
                self.assertIn("Playback output",page);self.assertIn("42%",page)
                def post(body,headers):
                    req=urllib.request.Request(origin+"/audio-action",data=body.encode(),headers=headers)
                    with opener.open(req,timeout=3) as r:return r.read().decode()
                for headers,body in (({},f"token={token}&action=output&target=2"),
                                     ({"Origin":origin},"token=wrong&action=output&target=2")):
                    with self.assertRaises(urllib.error.HTTPError) as exc:post(body,headers)
                    self.assertEqual(exc.exception.code,403)
                self.assertIn("Verified audio output 2",post(f"token={token}&action=output&target=2",{"Origin":origin}))
            finally:proc.terminate();proc.wait(timeout=5)

if __name__=="__main__":unittest.main()
