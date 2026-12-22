import json
from pathlib import Path
import sys
import tempfile
from unittest import TestCase,main
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from desktop_tools import engine_poster_file,_static_poster

class Poster(TestCase):
    def test_scene_to_raster_only(self):
        with tempfile.TemporaryDirectory() as t:
            project=Path(t)/"project.json";img=project.with_name("still.png")
            img.write_bytes(b"\x89PNG\r\n\x1a\nexample")
            project.write_text(json.dumps({"type":"web","file":"index.html","preview":"still.png"}))
            self.assertEqual(engine_poster_file(project),img.resolve())
            self.assertTrue(_static_poster(img).startswith(b"\x89PNG"))
            project.write_text(json.dumps({"type":"web","file":"index.html","preview":"../outside.png"}))
            with self.assertRaises(ValueError): engine_poster_file(project)
            img.write_bytes(b"\x89PNG\r\n\x1a\nacTLanimation")
            with self.assertRaises(ValueError): _static_poster(img)
    def test_executable_is_not_end_result(self):
        with tempfile.TemporaryDirectory() as t:
            file=Path(t)/"game.exe";file.write_text("data")
            with self.assertRaises(ValueError): engine_poster_file(file)

if __name__=="__main__":
    main()
