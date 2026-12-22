from pathlib import Path
from unittest import TestCase,main
import sys,tempfile,importlib.util
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop_tools as d
def load(path):
    spec=importlib.util.spec_from_file_location(path.stem,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
class Telemetry(TestCase):
    def test_optional_patch_is_local_validated_and_idempotent(self):
        with tempfile.TemporaryDirectory() as t:
            app=Path(t)/"Elysium";app.mkdir();(app/"private26.js").touch()
            monitor=app/"monitor_core.py";monitor.write_text("import time,re\n"+d.OLD_FLEET)
            snap=app/"snapshot_io.py";snap.write_text("import re\nfrom contextlib import contextmanager\ndef normalize(data):\n    out={'Herd':data['Herd']}\n    known={}\n    if True:\n"+d.OLD_NORMAL+"\ndef lock():\n    yield\n")
            before=monitor.read_bytes()
            self.assertIn("Compatible",d.upgrade_private_telemetry(app))
            self.assertEqual(before,monitor.read_bytes())
            self.assertIn("Enhanced",d.upgrade_private_telemetry(app,True))
            self.assertIn("Already enhanced",d.upgrade_private_telemetry(app,True))
            self.assertEqual((app.parent/".elysium-private-telemetry-backup/monitor_core.py").read_bytes(),before)
            h=load(monitor).fleet_status({"fleet":{"requests_active":4},"nodes":[{"node_id":"Node A","status":"online","requests_active":2,"gpu_utilization_percent":42,"url":"https://secret.invalid","password":"secret"}]})
            out=load(snap).normalize({"Herd":h})
            self.assertEqual(out["telemetry"]["nodes"],[{"name":"Node A","status":"online","requests_active":2,"gpu_utilization_percent":42}])
            self.assertEqual(h["active"],4)
    def test_public_folder_cannot_run_patch(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):d.upgrade_private_telemetry(Path(t),True)
if __name__=="__main__":main()
