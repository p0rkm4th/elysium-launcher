import json
from pathlib import Path
import struct
import sys
import tempfile
from unittest import TestCase, main
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from desktop_tools import _dns_records,_mdns_candidates,tailnet_candidates,seed_profile

def dns(s): return b"".join(bytes([len(p)])+p.encode() for p in s.split("."))+b"\x00"
def rr(owner,ty,contents):
    return dns(owner)+struct.pack("!HHIH",ty,1,120,len(contents))+contents
def packet(kind, instance, host, port):
    return struct.pack("!6H",0,0x8400,0,2,0,0)+rr(kind,12,dns(instance))+rr(instance,33,struct.pack("!HHH",0,0,port)+dns(host))

class Discovery(TestCase):
    def test_mdns_service_and_scope(self):
        self.assertEqual(_mdns_candidates(_dns_records(packet("_https._tcp.local","Dash._https._tcp.local","dash.local",8443)))[0]["url"],"https://dash.local:8443/")
        self.assertEqual(_mdns_candidates(_dns_records(packet("_http._tcp.local","Dash._http._tcp.local","outside.example",8080))),[])
        self.assertEqual(_dns_records(b"invalid"),[])
        # Verify standard DNS pointer termination does not hang on malformed data.
        invalid=struct.pack("!6H",0,0x8400,0,1,0,0)+b"\xc0\x0c"
        self.assertEqual(_dns_records(invalid),[])

    def test_tailnet_only_online_valid_dns(self):
        examples={"Peer":{"a":{"Online":True,"DNSName":"node.tailnet.ts.net.","HostName":"Node"},
                          "b":{"Online":False,"DNSName":"old.tailnet.ts.net."},
                          "c":{"Online":True,"DNSName":"unsafe.invalid"}}}
        self.assertEqual([r["url"] for r in tailnet_candidates(examples)],["https://node.tailnet.ts.net/"])

    def test_never_add_unselected_suggestion(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/".elysium-welcome.pending").touch();(root/"setup-profile.js").touch()
            rows=[dict(name="Selected",url="https://dash.local/",icon="@dns"),dict(name="Not selected",url="https://other.local/",icon="@dns")]
            seed_profile(root,root,{"found":["0"]},rows)
            s=(root/"setup-profile.js").read_text()
            self.assertIn("dash.local",s)
            self.assertNotIn("other.local",s)
            self.assertFalse((root/".elysium-welcome.pending").exists())

if __name__=="__main__":
    main()
