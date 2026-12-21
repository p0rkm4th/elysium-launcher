import importlib.util
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("client",Path(__file__).resolve().parents[1]/"Elysium/windows_clients.py")
client=importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)

class Handle:
    def __init__(self, r,k):self.r=r;self.k=k
    def __enter__(self):return self
    def __exit__(self,*_):pass

class FakeRegistry:
    HKEY_CURRENT_USER=1;HKEY_CLASSES_ROOT=2;REG_SZ=1;KEY_SET_VALUE=2
    def __init__(self):self.tree={}
    def OpenKey(self,r,k,*_):
        if (r,k) not in self.tree:raise FileNotFoundError(k)
        return Handle(r,k)
    def CreateKey(self,r,k):
        for i,x in enumerate(k.split("\\"),1):
            self.tree.setdefault((r,"\\".join(k.split("\\")[:i])),{})
        return self.OpenKey(r,k)
    def QueryValueEx(self,h,n):
        try:return self.tree[h.r,h.k][n],self.REG_SZ
        except KeyError as e:raise FileNotFoundError(n) from e
    def SetValueEx(self,h,n,_,kind,v):self.tree[h.r,h.k][n]=v
    def DeleteValue(self,h,n):del self.tree[h.r,h.k][n]
    def DeleteKey(self,r,k):
        if (r,k) not in self.tree:raise FileNotFoundError
        assert not any(key.startswith(k+"\\") for root,key in self.tree if root==r)
        del self.tree[r,k]

class ClientTests(TestCase):
    def test_fixed_targets_only(self):
        for k in client.CLIENTS:
            uri = "elysium-flashpoint://play" if k=="flashpoint" else "elysium://"+k
            self.assertEqual(client.route(uri),k)
            self.assertEqual(client.route(uri+"/"),k)
            self.assertIsNone(client.route(uri+"?a=1"))
            self.assertIsNone(client.route(uri+"/extra"))
        self.assertIsNone(client.route("https://example.org"))
    def test_local_paths(self):
        self.assertTrue(client.local_path(r"C:\Games Library\Dolphin.exe"))
        for p in [r"D:relative.exe",r"\\host\share\program.exe",r"C:\Users\..\other.exe",r'C:\Games\a.exe:stream']:
            self.assertFalse(client.local_path(p),p)
    def test_registration_dispatch_and_removal(self):
        reg=FakeRegistry(); exe=Path("/mock/Dolphin.exe")
        with patch.object(client,"command",return_value="known"),patch.object(client,"selected_exe",return_value=exe),patch.object(client.subprocess,"Popen") as launch:
            client.configure(reg,"dolphin","valid")
            client.configure(reg,"retro","valid")
            self.assertEqual(0,client.dispatch(reg,"elysium://dolphin"))
            launch.assert_called_once_with([str(exe)],cwd=exe.parent,shell=False)
            client.remove(reg,"dolphin")
            self.assertTrue(client.exists(reg,1,client.CLASSES+"elysium"))
            client.remove(reg,"retro")
            self.assertFalse(client.exists(reg,1,client.CLASSES+"elysium"))
    def test_does_not_take_over_existing(self):
        reg=FakeRegistry()
        reg.CreateKey(2,"elysium")
        with patch.object(client,"command",return_value="known"),self.assertRaisesRegex(ValueError,"different handler"):
            client.register(reg,"elysium")
        self.assertFalse(client.exists(reg,1,client.CLASSES+"elysium"))

if __name__=="__main__":main()
