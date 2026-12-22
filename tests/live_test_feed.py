"""Opt-in network check run only on the published testing branch."""
from pathlib import Path
import hashlib
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import elysium_update as u
for edition in ("public","private"):
    revision,(url,digest,size)=u.latest_test(edition)
    data=u.fetch(url,size)
    assert len(data)==size and hashlib.sha256(data).hexdigest()==digest
    files=u.payload(data,edition,40)
    assert "launcher/elysium_update.py" in files and "Results/helper.js" in files
    print(edition,"live v40 build",revision,"verified",len(data),"bytes")
