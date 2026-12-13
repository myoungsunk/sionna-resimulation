"""Run every swap used in the README and write swap_results.csv.
usage: python -I run_swaps.py <recal code dir (published, d74370a)> <V3 variant code dir (band_m88_m95/build_variant.py)> <stage> [workers]
kappa_s: CURRENT 7.309 (published), PRIMARY from ../kappa_rule.json, V3 PRIMARY from ../band_m88_m95/v3_filter/kappa_rule.json."""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PUB, V3, STAGE = sys.argv[1:4]; NW = int(sys.argv[4]) if len(sys.argv) > 4 else 4
KC = 7.309
KP = json.loads((HERE.parent / "kappa_rule.json").read_text(encoding="utf-8"))["kappa_s"]["PRIMARY"]
KV = json.loads((HERE.parent / "band_m88_m95" / "v3_filter" / "kappa_rule.json").read_text(encoding="utf-8"))["kappa_s"]["PRIMARY"]
INF = 99.0
ZONES = [(0, 0.8), (0.8, 1.6), (1.6, 2.0), (2.0, INF), (0, INF)]
jobs = []   # (group, variant label, code, run, base, kb, alt, ka, lo, hi, parts, far_off)
for lo, hi in ZONES:
    jobs.append(("region", "PRIMARY", PUB, "B", "CURRENT", KC, "PRIMARY", KP, lo, hi, "obs,model,R", "0"))
    jobs.append(("region", "PRIMARY", PUB, "B", "PRIMARY", KP, "CURRENT", KC, lo, hi, "obs,model,R", "0"))
for lo, hi in ((2.0, INF), (0, INF)):
    for run in ("C2",):
        jobs.append(("region", "PRIMARY", PUB, run, "CURRENT", KC, "PRIMARY", KP, lo, hi, "obs,model,R", "0"))
        jobs.append(("region", "PRIMARY", PUB, run, "PRIMARY", KP, "CURRENT", KC, lo, hi, "obs,model,R", "0"))
    jobs.append(("region", "V3", V3, "B", "CURRENT", KC, "PRIMARY", KV, lo, hi, "obs,model,R", "0"))
    jobs.append(("region", "V3", V3, "B", "PRIMARY", KV, "CURRENT", KC, lo, hi, "obs,model,R", "0"))
    jobs.append(("region", "V3", V3, "C2", "CURRENT", KC, "PRIMARY", KV, lo, hi, "obs,model,R", "0"))
    jobs.append(("region", "V3", V3, "C2", "PRIMARY", KV, "CURRENT", KC, lo, hi, "obs,model,R", "0"))
for parts in ("obs", "R", "model", "model,R"):                       # which piece matters inside |dx| >= 2
    jobs.append(("far_parts", "PRIMARY", PUB, "B", "CURRENT", KC, "PRIMARY", KP, 2.0, INF, parts, "0"))
for parts in ("obs", "R", "model", "model,R", "obs,R"):              # whole drive, one piece at a time
    jobs.append(("whole_parts", "PRIMARY", PUB, "B", "CURRENT", KC, "PRIMARY", KP, 0, INF, parts, "0"))
    jobs.append(("whole_parts", "PRIMARY", PUB, "B", "PRIMARY", KP, "CURRENT", KC, 0, INF, parts, "0"))
jobs.append(("kappa_only", "PRIMARY", PUB, "B", "CURRENT", KP, "CURRENT", KP, 0, 0, "obs,model,R", "0"))
for run in ("B", "C2"):                                              # upstream s_far_off
    jobs.append(("far_off", "PRIMARY", PUB, run, "CURRENT", KC, "CURRENT", KC, 0, 0, "obs,model,R", "1"))
    jobs.append(("far_off", "PRIMARY", PUB, run, "PRIMARY", KP, "PRIMARY", KP, 0, 0, "obs,model,R", "1"))


def go(j):
    g, lab, code, run, b, kb, a, ka, lo, hi, parts, fo = j
    out = subprocess.run([sys.executable, "-I", str(HERE / "swap.py"), code, STAGE, run, b, str(kb), a, str(ka), "adx", str(lo), str(hi)],
                         env={"PARTS": parts, "FAR_OFF": fo, "PATH": "/usr/bin:/bin"}, capture_output=True, text=True, check=True).stdout
    kv = dict(re.findall(r"(\w+)=(\S+)", [l for l in out.splitlines() if l.startswith("RESULT")][0]))
    return dict(group=g, variant=lab, **kv)


with ThreadPoolExecutor(NW) as ex:
    rows = list(ex.map(go, jobs))
T = pd.DataFrame(rows)
T["hi"] = T["hi"].replace("99.0", "inf")
T.to_csv(HERE / "swap_results.csv", index=False)
pd.set_option("display.width", 250)
print(T.drop(columns=["far_off"]).to_string(index=False))
