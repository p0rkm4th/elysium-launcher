"""Smart library discovery, bounded local art and opt-in network fixture."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,Mock
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
source=Path(os.environ.get("ELYSIUM_SMART_TEST_SOURCE",str(ROOT/"elysium_update.py")))
spec=importlib.util.spec_from_file_location("smart_library_fixture",source)
u=importlib.util.module_from_spec(spec);spec.loader.exec_module(u)

def png(width=32,height=32):
    return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"+width.to_bytes(4,"big")+height.to_bytes(4,"big")+b"\x08\x02\x00\x00\x00"+b"\x00"*4

class SmartLibrary(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.games=self.root/"Games";self.games.mkdir()
        self.cores=self.root/"cores";self.cores.mkdir()
        for name in ("sameboy","snes9x","nestopia"):
            (self.cores/(name+"_libretro"+(".dll" if os.name=="nt" else ".so"))).touch()
        self.retro=(["retroarch"],[self.cores])

    def rom(self,name):
        path=self.games/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b"not a real game")
        return path

    @patch.object(u,"smart_library_native",return_value=None)
    def test_subfolder_opt_in_and_alternate_cores(self,_native):
        self.rom("Zelda (USA).gbc")
        self.rom("SNES/Chrono_Trigger.sfc")
        self.rom("NES/Megaman.nes")
        self.rom("unknown.iso")
        self.rom("Unknown/evil.exe")
        self.rom("archive.zip")
        rows=u.smart_library_scan(str(self.games),retro=self.retro)
        self.assertEqual([(g[1],g[4]) for g in rows],[("Zelda (USA)","gbc")])
        self.assertEqual(rows[0][5],"RetroArch · sameboy")
        all_rows=u.smart_library_scan(str(self.games),recursive=True,retro=self.retro)
        self.assertEqual([(g[1],g[4]) for g in all_rows],[("Chrono Trigger","snes"),("Megaman","nes"),("Zelda (USA)","gbc")])
        self.assertTrue(all(g[3] for g in all_rows))
        with patch.object(u,"smart_library_client",return_value=("RetroArch · sameboy",["retroarch","-L","fixture"])),patch.object(u.subprocess,"Popen") as run:
            u.smart_library_launch(rows[0]);self.assertEqual(run.call_args.args[0],["retroarch","-L","fixture",rows[0][2]])
            (self.games/"Zelda (USA).gbc").unlink()
            with self.assertRaises(ValueError):u.smart_library_launch(rows[0])

    def test_ambiguous_disc_and_native_clients(self):
        paths=[self.rom("PS2/Title.iso"),self.rom("PSP/Title.chd"),self.rom("Wii/Title.rvz"),self.rom("unknown.iso")]
        self.assertEqual([u.smart_library_system(p,self.games) for p in paths],["ps2","psp","wii",None])
        with patch.object(u,"smart_library_native",side_effect=lambda s:("PCSX2",["pcsx2","-batch","--"]) if s=="ps2" else None):
            rows=u.smart_library_scan(str(self.games),True,self.retro)
            self.assertEqual(next(g for g in rows if g[4]=="ps2")[5],"PCSX2")
            with patch.object(u.subprocess,"Popen") as run:u.smart_library_launch(next(g for g in rows if g[4]=="ps2"))
            self.assertEqual(run.call_args.args[0],["pcsx2","-batch","--",str(paths[0])])
        with self.assertRaises(ValueError):u.smart_library_scan("relative",True,self.retro)

    @unittest.skipIf(os.name=="nt","Unprivileged symbolic link fixture on Linux")
    def test_recursive_refuses_links_and_bounded_scan(self):
        external=self.root/"outside";external.mkdir();(external/"outside.gbc").touch()
        (self.games/"linked").symlink_to(external,target_is_directory=True)
        self.rom("A.gbc");self.rom("B.nes")
        with patch.object(u,"smart_library_native",return_value=None),patch.object(u,"GAME_LIMIT",1):
            self.assertEqual(len(u.smart_library_scan(str(self.games),True,self.retro)),1)
        with patch.object(u,"smart_library_native",return_value=None):
            self.assertNotIn("outside",[r[1] for r in u.smart_library_scan(str(self.games),True,self.retro)])

    def test_opt_in_cover_and_content_type_limit(self):
        file=self.rom("Game (USA).gbc")
        with patch.object(u,"smart_library_native",return_value=None):
            game=u.smart_library_scan(str(self.games),retro=self.retro)[0]
        with patch.object(u,"build_opener") as opener:
            self.assertIsNone(u.smart_library_cover(game));opener.assert_not_called()
            file.with_suffix(".png").write_bytes(png())
            self.assertTrue(u.smart_library_cover(game,online=True).startswith("data:image/png;base64,"));opener.assert_not_called()
            file.with_suffix(".png").unlink()
            response=Mock();response.headers={"Content-Type":"image/png"};response.read.return_value=png()
            opener.return_value.open.return_value.__enter__.return_value=response
            self.assertTrue(u.smart_library_cover(game,online=True).startswith("data:image/png;base64,"))
            request=opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url,"https://thumbnails.libretro.com/Nintendo%20-%20Game%20Boy%20Color/Named_Boxarts/Game%20%28USA%29.png")
            self.assertNotIn(str(self.games),request.full_url)
            response.headers={"Content-Type":"text/html"}
            self.assertIsNone(u.smart_library_cover(game,online=True))
        self.assertIsNone(u.smart_library_png(png(9000,9000)))
        self.assertIsNone(u.smart_library_png(b"not png"))
        self.assertIsNone(u.smart_library_png(png()+b"x"*(256*1024)))
        page=u.smart_library_page("nonce",{"opaque":game},True,str(self.games))
        self.assertIn("Include console subfolders",page)
        self.assertIn("Fetch cover art",page)
        self.assertIn('value="opaque"',page)
        self.assertNotIn(str(file),page)

    @unittest.skipIf(os.name=="nt","Loopback server fixture on Linux")
    def test_http_cover_requires_item_nonce_and_explicit_click(self):
        import desktop_tools,play_setup,re,socket,threading,time
        from urllib.request import Request,urlopen
        from urllib.parse import urlencode
        from urllib.error import HTTPError
        self.rom("Game.gbc")
        with patch.object(u,"smart_library_native",return_value=None):
            record=u.smart_library_scan(str(self.games),retro=self.retro)[0]
        (self.root/"Elysium.html").write_text("fixture")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        origin=f"http://127.0.0.1:{port}"
        with patch.dict(u.PORTS,{"public":port}),patch.object(desktop_tools,"prepare_personalization_restore",return_value=None),patch.object(play_setup,"flashpoint_ready",return_value=None),patch.object(u,"library_steam",return_value=[]),patch.object(u,"smart_library_scan",return_value=[record]) as scan,patch.object(u,"smart_library_cover",return_value=u.smart_library_png(png())) as cover,patch.object(u,"smart_library_launch") as launch:
            thread=threading.Thread(target=u.serve,args=(self.root,"public"),daemon=True)
            thread.start()
            for _ in range(50):
                try:
                    with urlopen(origin+"/library",timeout=1) as response:
                        self.assertIn("img-src data:",response.headers["Content-Security-Policy"])
                        raw=response.read().decode()
                    break
                except OSError:time.sleep(.02)
            else:self.fail("Native helper did not start")
            token=re.search(r'name="token" value="([^"]+)"',raw)[1]
            def post(route,fields,site=origin):
                return urlopen(Request(origin+route,data=urlencode(fields).encode(),headers={"Origin":site}),timeout=2).read().decode()
            self.assertEqual(scan.call_count,0);self.assertEqual(cover.call_count,0)
            result=post("/library-scan",{"token":token,"folder":str(self.games),"recursive":"1"})
            scan.assert_called_once_with(str(self.games),recursive=True)
            cover.assert_not_called()
            key=re.search(r'name="item" value="([^"]+)"',result)[1]
            with self.assertRaises(HTTPError) as err:post("/library-cover",{"token":"wrong","item":key})
            self.assertEqual(err.exception.code,403);cover.assert_not_called()
            post("/library-cover",{"token":token,"item":"not-the-item"})
            cover.assert_not_called()
            result=post("/library-cover",{"token":token,"item":key})
            self.assertIn("Cover found",result);self.assertIn("data:image/png;base64,",result)
            cover.assert_called_once_with(record,online=True)
            result=post("/library-launch",{"token":token,"item":key})
            self.assertIn("Launch requested",result);launch.assert_called_once_with(record)
            self.assertNotIn("Continue last local game",result)
            result=post("/library-launch",{"token":token,"item":key,"remember":"yes"})
            self.assertIn("Continue last local game",result)
            self.assertNotIn(str(record[2]),result)
            install=u.Install(self.root,"public")
            saved=u.smart_library_resume_record(install)
            self.assertNotIn(str(record[2]),(install.app/"last-local-game-state.js").read_text())
            with self.assertRaises(ValueError):u.smart_library_resume_protocol(self.root,"public","elysium-helper-public://game-resume/"+"0"*64)
            self.assertTrue(u.smart_library_resume_protocol(self.root,"public","elysium-helper-public://game-resume/"+saved["cap"]))
            result=post("/library-resume",{"token":token})
            self.assertIn("Launch requested",result);self.assertEqual(launch.call_count,4)
            self.assertNotIn("Continue last local game",post("/library-forget",{"token":token}))

if __name__=="__main__":unittest.main()
