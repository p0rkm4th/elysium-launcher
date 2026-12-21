"""Build a curated GitHub Release ZIP; never package a full private checkout."""
import argparse
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from elysium_update import ASSETS, FULL_ASSETS, NATIVE_FILES, BASE_VERSION, FILES, LIMIT, payload, regular

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("channel", choices=FILES)
parser.add_argument("version", type=int)
parser.add_argument("out", type=Path, help="An existing output directory")
parser.add_argument("--native",action="store_true",help="Build the distinct v35+ full update ZIP")
parser.add_argument("files", nargs="+", help="Explicit app-relative allowlisted paths; use only shared changes for private.")
args = parser.parse_args()
if args.version <= BASE_VERSION or set(args.files) - (FILES[args.channel] | (NATIVE_FILES if args.native else set())) or len(set(args.files)) != len(args.files):
    parser.error("Choose a newer version and unique allowlisted files.")
data = {}
for name in args.files:
    p = ROOT / name.split("/",1)[1] if name in NATIVE_FILES else ROOT / "Elysium" / name
    contents = regular(p).read_bytes()
    if re.search(rb"hckrslsh\.com|hades-core|hades-garuda|192\.168\.10\.|100\.67\.43\.43|scott\.greer", contents, re.I):
        parser.error(f"Private configuration found in {name}; not packaging.")
    data[name] = contents
build_file = data.get("glance-palette.js", b"")
build_version = (ROOT / "elysium-version.txt").read_text().strip()
build_marker = re.search(rb"^const ELYSIUM_BUILD = ([0-9]+);$", build_file, re.M)
if not build_marker or build_marker.group(1).decode() != str(args.version) or build_version != str(args.version):
    parser.error("Bundle glance-palette.js with the matching About and elysium-version.txt versions.")
out = args.out / (FULL_ASSETS if args.native else ASSETS)[args.channel]
with zipfile.ZipFile(out, "x", zipfile.ZIP_DEFLATED) as z:
    z.writestr("update.json", json.dumps({"version": args.version, "channel": args.channel}))
    for name, contents in data.items():
        z.writestr(name, contents)
payload(out.read_bytes(), args.channel, args.version)
print(out)
