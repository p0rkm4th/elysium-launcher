import json
import base64
import os
from pathlib import Path
import sys
import tempfile
from unittest import TestCase,main,skipUnless
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from desktop_tools import engine_poster_file,_static_poster,_engine_output,engine_saved_choices,save_engine_poster,POSTER_NAME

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

    def test_saved_selection_when_cli_is_empty(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);project=root/"project";project.mkdir()
            img=project/"preview.png";img.write_bytes(b"\x89PNG\r\n\x1a\nexample")
            (project/"project.json").write_text(json.dumps({"type":"scene","file":"scene.pkg","preview":"preview.png"}))
            (root/"config.json").write_text(json.dumps({"alex":{"general":{"wallpaperconfig":{"selectedwallpapers":{"monitor0":{"file":str(project)}}}}},"other":{"general":{"wallpaperconfig":{"selectedwallpapers":{"monitor":{"file":str(root/"missing")}}}}}}))
            self.assertEqual(engine_saved_choices([root],"Alex"),[img.resolve()])
            self.assertEqual(engine_saved_choices([root],"not-alex"),[])
            with self.assertRaises(ValueError):_engine_output(b"")
            self.assertEqual(_engine_output(str(project).encode("utf-16")),project)
            self.assertEqual(_engine_output(str(project).encode("utf-8")),project)
            with self.assertRaises(ValueError):_engine_output(b"one\ntwo")
            save_engine_poster(root,project)
            self.assertEqual((root/POSTER_NAME).read_bytes(),img.read_bytes())

    @skipUnless(os.name=="nt","Windows GIF decoder")
    def test_gif_preview_is_converted_to_static_jpeg(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);gif=root/"preview.gif"
            gif.write_bytes(base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"))
            save_engine_poster(root,gif)
            self.assertTrue((root/POSTER_NAME).read_bytes().startswith(b"\xff\xd8\xff"))

if __name__=="__main__":
    main()
