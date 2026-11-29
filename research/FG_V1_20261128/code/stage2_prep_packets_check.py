"""Check (or regenerate) the gitignored N partial packets against results/stage2/N_PACKETS_MANIFEST.json (SHA-256 of every file).
usage: stage2_prep_packets_check.py [--regenerate]
--regenerate: runs stage2_prep_packets.py logic into packets_n/ with the manifest written to a temporary name, then checks.
Exit 1 on any mismatch."""
import sys, json, hashlib, subprocess, os
from common import FGV1, OUT

M = json.load(open(OUT + "/stage2/N_PACKETS_MANIFEST.json"))
if "--regenerate" in sys.argv:
    src = open(os.path.join(os.path.dirname(__file__), "stage2_prep_packets.py")).read().replace('OUT + "/stage2/N_PACKETS_MANIFEST.json"', 'OUT + "/stage2/N_PACKETS_MANIFEST_regenerated.json"')
    exec(compile(src, "stage2_prep_packets_regen", "exec"), {"__name__": "__main__", "__file__": __file__})
bad = []
for rel, h in M["files"].items():
    p = FGV1 / rel
    if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != h: bad.append(rel)
print("N packets:", len(M["files"]) - len(bad), "ok,", len(bad), "mismatch"); sys.exit(1 if bad else 0)
