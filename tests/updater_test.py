import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import elysium_update as u


def archive(channel="private", version=35, files=None):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("update.json", json.dumps(dict(channel=channel, version=version)))
        for name, value in (files or {"fit26.js": "new"}).items():
            z.writestr(name, value)
    return b.getvalue()


class Updates(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.app = self.root / "Elysium"
        self.app.mkdir()
        for name, value in {"Elysium.html": "private setup", "fit26.js": "old",
                            "glance-palette.js": "old palette",
                            "work-profile.json": "private work config",
                            "snapshot.json": "private snapshot"}.items():
            (self.app / name).write_text(value)
        self.up = u.Install(self.root, "private")

    def test_update_then_restore_preserves_private_files(self):
        self.up.apply(archive(), 35)
        self.assertEqual(self.up.version, 35)
        self.assertEqual((self.app / "fit26.js").read_text(), "new")
        self.assertEqual((self.app / "Elysium.html").read_text(), "private setup")
        self.assertEqual((self.app / "work-profile.json").read_text(), "private work config")
        self.assertEqual((self.app / "snapshot.json").read_text(), "private snapshot")
        self.assertTrue(self.up.rollback())
        self.assertEqual(self.up.version, 34)
        self.assertEqual((self.app / "fit26.js").read_text(), "old")

    def test_identical_files_are_not_replaced_or_rolled_back(self):
        dst=self.app/"glance-palette.js";before=dst.stat().st_mtime_ns
        changed=self.up.apply(archive(files={"fit26.js":"new","glance-palette.js":"old palette"}),35)
        self.assertEqual(changed,{"fit26.js"})
        self.assertEqual(dst.stat().st_mtime_ns,before)
        self.assertTrue(self.up.rollback())
        self.assertEqual(dst.stat().st_mtime_ns,before)

    def test_wrong_edition_and_unlisted_paths_are_rejected(self):
        for payload in (archive("public"), archive(files={"Elysium.html": "new"}),
                        archive(files={"work-profile.json": "new"}), archive(files={"../anything": "new"})):
            with self.assertRaises(ValueError):
                self.up.apply(payload, 35)
        self.assertEqual(self.up.version, 34)
        self.assertEqual((self.app / "fit26.js").read_text(), "old")

    def test_interrupted_apply_is_rolled_back(self):
        original = u.atomic
        def fail_palette(path, data):
            if path.name == "glance-palette.js" and data == b"new palette":
                raise OSError("Fixture: file unavailable")
            original(path, data)
        with patch.object(u, "atomic", fail_palette):
            with self.assertRaises(OSError):
                self.up.apply(archive(files={"fit26.js": "new", "glance-palette.js": "new palette"}), 35)
        self.assertEqual(self.up.version, 34)
        self.assertEqual((self.app / "fit26.js").read_text(), "old")
        self.assertFalse((self.up.state / "pending").exists())

    def test_does_not_follow_file_links(self):
        dst = self.app / "fit26.js"
        other = self.root / "user-data"
        other.write_text("untouched")
        dst.unlink()
        dst.symlink_to(other)
        with self.assertRaises(ValueError):
            self.up.apply(archive(), 35)
        self.assertEqual(other.read_text(), "untouched")

    def test_test_channel_is_opt_in_and_same_version_rolls_back(self):
        (self.root/"elysium-version.txt").write_text("40")
        data=archive(version=40)
        with self.assertRaises(ValueError):self.up.apply(data,40,2)
        u.atomic(self.up.state/"test-revision",b"1")
        self.up.apply(data,40,2)
        self.assertEqual(self.up.version,40)
        self.assertEqual(self.up.test_revision,2)
        self.assertEqual((self.app/"fit26.js").read_text(),"new")
        with self.assertRaises(ValueError):self.up.apply(data,40,2)
        with self.assertRaises(ValueError):self.up.apply(archive(version=41),41)
        self.assertTrue(self.up.rollback())
        self.assertEqual(self.up.test_revision,1)
        self.assertEqual(self.up.version,40)
        self.assertEqual((self.app/"fit26.js").read_text(),"old")

    def test_full_stable_update_leaves_testing_and_rollback_restores_marker(self):
        (self.root/"elysium-version.txt").write_text("40")
        native=self.root/"elysium_update.py";native.write_text("beta native")
        u.atomic(self.up.state/"test-revision",b"20")
        data=archive(version=41,files={"fit26.js":"stable app","launcher/elysium_update.py":"stable native"})
        self.up.apply(data,41)
        self.assertEqual(self.up.version,41);self.assertIsNone(self.up.test_revision)
        self.assertEqual(native.read_text(),"stable native")
        self.assertEqual((self.app/"work-profile.json").read_text(),"private work config")
        self.assertTrue(self.up.rollback());self.assertEqual(self.up.version,40)
        self.assertEqual(self.up.test_revision,20);self.assertEqual(native.read_text(),"beta native")

    def test_testing_manifest_pinned_to_exact_commit(self):
        name=u.FULL_ASSETS["private"]
        sha="a"*40
        with patch.object(u,"fetch",side_effect=[json.dumps({"sha":sha}).encode(),json.dumps({"version":40,"revision":3,"files":{name:{"sha256":"b"*64,"size":123}}}).encode()]) as fetch:
            self.assertEqual(u.latest_test("private"),(3,("https://raw.githubusercontent.com/"+u.REPO+"/"+sha+"/test-updates/"+name,"b"*64,123)))
            self.assertIn(sha,fetch.call_args_list[1].args[0])

    def test_release_metadata(self):
        asset = dict(name=u.ASSETS["private"], state="uploaded", size=50,
                     browser_download_url=f'https://github.com/{u.REPO}/releases/download/v35/{u.ASSETS["private"]}',
                     digest="sha256:" + "a" * 64)
        with patch.object(u, "fetch", return_value=json.dumps({"tag_name": "v35", "assets": [asset]}).encode()):
            self.assertEqual(u.latest("private"), (35, (asset["browser_download_url"], "a"*64, 50)))
            self.assertEqual(u.latest("public"), (35, None))


if __name__ == "__main__":
    unittest.main()
