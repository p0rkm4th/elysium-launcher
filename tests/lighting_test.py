import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
import desktop_tools as d
from elysium_update import Install

class LightingTest(unittest.TestCase):
    def setUp(self):
        self.root=Path(tempfile.mkdtemp())
        self.addCleanup(__import__('shutil').rmtree,self.root,ignore_errors=True)
        app=self.root/"Elysium";app.mkdir();(app/"Elysium.html").touch()
        self.install=Install(self.root,"public")
        self.secret="a"*32;self.url="http://192.168.1.15:8123/api/webhook/"+self.secret
    def test_restrict_local_webhook(self):
        self.assertEqual(d.lighting_url(self.url),self.url)
        for url in ["https://example.com/api/webhook/"+self.secret,"http://127.0.0.1/api/webhook/"+self.secret,self.url+"?bad=1","http://user:password@192.168.1.15/api/webhook/"+self.secret,"http://192.168.1.15/api/webhook/short","http://192.168.1.15/api/service"]:
            with self.assertRaises(ValueError):d.lighting_url(url)
    def test_config_no_network_and_scoped_capability(self):
        with patch("urllib.request.build_opener") as request:
            d.lighting_configure(self.install,"movie",self.url)
            request.assert_not_called()
            raw=d.lighting_read(self.install);cap=raw["movie"]["cap"]
            self.assertEqual(len(cap),64)
            script=(self.install.app/"lighting-scene-state.js").read_text()
            self.assertNotIn(self.secret,script);self.assertNotIn(self.url,script)
            self.assertNotIn(self.url,d.lighting_page(self.install,"nonce"))
            with self.assertRaises(ValueError):d.lighting_trigger(self.install,"movie","0"*64)
            request.assert_not_called()
            response=MagicMock();response.status=200
            request.return_value.open.return_value.__enter__.return_value=response
            self.assertIn("accepted",d.lighting_trigger(self.install,"movie",cap))
            req=request.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url,self.url);self.assertEqual(req.get_method(),"POST")
            self.assertEqual(req.data,b"{}")
            request.reset_mock()
            with self.assertRaises(ValueError):d.lighting_protocol_request(self.root,"public","elysium-helper-public://scene/movie/"+"0"*64)
            request.assert_not_called()
            self.assertTrue(d.lighting_protocol_request(self.root,"public","elysium-helper-public://scene/movie/"+cap))
            self.assertNotIn(self.secret,(self.install.app/"lighting-scene-status.js").read_text())
            d.lighting_configure(self.install,"movie")
            self.assertNotIn(cap,(self.install.app/"lighting-scene-state.js").read_text())
            with self.assertRaises(ValueError):d.lighting_trigger(self.install,"movie",cap)
if __name__=="__main__":unittest.main()
