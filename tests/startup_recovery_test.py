import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import start_launcher as s
import elysium_update as u

class Startup(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.app=self.root/'Elysium';self.app.mkdir()
        (self.app/'Elysium.html').write_text('entry')
        (self.root/'elysium-version.txt').write_text('40')
        self.ins=u.Install(self.root,'public')
        (self.ins.state/'test-revision').write_text('18')
        for name in u.FILES['public']|u.NATIVE_FILES:
            p=self.root/name.split('/',1)[1] if name in u.NATIVE_FILES else self.app/name
            p.parent.mkdir(parents=True,exist_ok=True);p.write_text('fixture '+name)
        (self.app/'setup-profile.js').write_text('private profile')
        self.asset=self.app/'glance-palette.js'
        self.cache=self.ins.state/'startup-cache.zip'
    def test_offline_snapshot_and_restore_only_missing(self):
        with patch.object(u,'fetch',side_effect=AssertionError('startup must not access network')):
            self.assertEqual(s.startup_repair(self.ins),([],[]))
            self.assertTrue(self.cache.exists())
            cached=self.cache.read_bytes();mtime=self.cache.stat().st_mtime_ns
            self.assertEqual(s.startup_repair(self.ins),([],[]))
            self.assertEqual(self.cache.stat().st_mtime_ns,mtime)
            (self.app/'launcher.js').write_text('user change')
            self.asset.unlink()
            self.assertEqual(s.startup_repair(self.ins),(['glance-palette.js'],[]))
            self.assertEqual(self.asset.read_text(),'fixture glance-palette.js')
            self.assertEqual((self.app/'launcher.js').read_text(),'user change')
            self.assertEqual((self.app/'setup-profile.js').read_text(),'private profile')
            self.assertEqual(self.cache.read_bytes(),cached)
            with zipfile.ZipFile(self.cache) as z:self.assertNotIn('setup-profile.js',z.namelist())
    def test_wrong_build_and_pending_never_restore(self):
        s.startup_repair(self.ins);self.asset.unlink()
        (self.ins.state/'test-revision').write_text('19')
        restored,issues=s.startup_repair(self.ins)
        self.assertEqual(restored,[]);self.assertIn('glance-palette.js',issues);self.assertFalse(self.asset.exists())
        (self.ins.state/'test-revision').write_text('18')
        (self.ins.state/'pending').mkdir()
        restored,issues=s.startup_repair(self.ins)
        self.assertEqual(restored,[]);self.assertIn('Interrupted update',issues[0]);self.assertFalse(self.asset.exists())
    def test_bad_cache_and_existing_invalid_file_not_overwritten(self):
        s.startup_repair(self.ins);self.asset.unlink()
        with zipfile.ZipFile(self.cache) as z:data={n:z.read(n) for n in z.namelist()}
        data['glance-palette.js']=b'corrupt'
        with zipfile.ZipFile(self.cache,'w') as z:
            for n,raw in data.items():z.writestr(n,raw)
        self.assertIn('glance-palette.js',s.startup_repair(self.ins)[1])
        self.assertFalse(self.asset.exists())
        self.asset.touch()
        self.assertIn('glance-palette.js',s.startup_repair(self.ins)[1])
        self.assertEqual(self.asset.stat().st_size,0)
    def test_healthy_helper_reused_and_unknown_port_not_killed(self):
        with patch.object(s,'endpoint_ok',return_value=True),patch.object(s.subprocess,'Popen') as launch:
            self.assertTrue(s.ensure_helper(self.root/'elysium_update.py','public'));launch.assert_not_called()
        with patch.object(s,'endpoint_ok',return_value=False),patch.object(s,'port_occupied',return_value=True),patch.object(s.time,'sleep'),patch.object(s.subprocess,'Popen') as launch:
            self.assertFalse(s.ensure_helper(self.root/'elysium_update.py','public'));launch.assert_not_called()
    def test_offline_startup_still_opens_ordinary_local_entry(self):
        with patch.object(s,'ROOT',self.root),patch.object(sys,'argv',['start_launcher.py']),patch.object(s,'find_brave',return_value=['brave']),patch.object(s,'ensure_helper',return_value=False),patch.object(s,'register_helper_protocol'),patch.object(s.subprocess,'Popen') as launch:
            s.main()
        self.assertEqual(launch.call_args.args[0],['brave',(self.app/'Elysium.html').as_uri()])
        status=(self.app/'startup-status.js').read_text()
        self.assertIn('"state": "degraded"',status)
        self.assertIn('Local helper unavailable',status)
    def test_status_is_local_and_no_symlink_write(self):
        s.write_startup_status(self.app,'ready','healthy')
        js=(self.app/'startup-status.js').read_text()
        value=json.loads(js.split('=',1)[1].strip().rstrip(';'))
        self.assertEqual(value['state'],'ready')
        self.assertEqual(value['message'],'healthy')

if __name__=='__main__':unittest.main()
