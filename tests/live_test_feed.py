"""Opt-in network check run only on the published testing branch."""
from pathlib import Path
import hashlib
import json
import os
import re
import sys
from urllib.error import HTTPError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import elysium_update as u


def ci_pinned_test(edition):
    """A shared CI IP can exhaust the unauthenticated GitHub API quota.
    Verify the actual published manifest/assets at this job's immutable
    commit instead, not the checkout ZIP or a mock. This is CI-only.
    """
    sha=os.environ.get("GITHUB_SHA","")
    if os.environ.get("GITHUB_REF")!="refs/heads/v40-testing" or not re.fullmatch(r"[a-f0-9]{40}",sha):
        raise ValueError("No trusted testing-branch CI commit.")
    base="https://raw.githubusercontent.com/"+u.REPO+"/"+sha+"/test-updates/"
    manifest=json.loads(u.fetch(base+"manifest.json",64*1024))
    revision=manifest.get("revision")
    assert manifest.get("version")==40 and type(revision) is int and 1<=revision<=999999
    assert revision==int((Path(__file__).resolve().parents[1]/"elysium-test-build.txt").read_text())
    name=u.FULL_ASSETS[edition];record=manifest["files"][name]
    digest,size=record["sha256"],record["size"]
    assert re.fullmatch(r"[a-f0-9]{64}",digest) and type(size) is int and 0<size<=u.LIMIT
    return revision,(base+name,digest,size)


for edition in ("public","private"):
    try:revision,(url,digest,size)=u.latest_test(edition)
    except HTTPError as err:
        if err.code!=403 or not ("rate limit" in str(err.reason).lower() or err.headers.get("X-RateLimit-Remaining")=="0"):
            raise
        print("GitHub API rate limited this runner; verifying the published immutable CI commit instead.")
        revision,(url,digest,size)=ci_pinned_test(edition)
    data=u.fetch(url,size)
    assert len(data)==size and hashlib.sha256(data).hexdigest()==digest
    files=u.payload(data,edition,40)
    assert "launcher/elysium_update.py" in files and "Results/helper.js" in files
    print(edition,"live v40 build",revision,"verified",len(data),"bytes")
