"""Summarize confirm_gate runs: paired log-ANEES differences (seed bootstrap 95% CI), recovery times.
usage: confirm_gate_summary.py h route   (h = sur | ffd).  For h=sur, a missing FG_ekfgate arm is taken from PRE1 (results/pre_sw).
"""
import sys, json, glob, os
import numpy as np
from common import *

h, route = sys.argv[1], sys.argv[2]; CG = os.environ.get("CG_DIR", "confirm_gate")
rows = {}
for f in sorted(glob.glob(f"{OUT}/{CG}/{h}_B0_{route}_s*.json")):
    d = json.load(open(f)); s = d["seed"]
    if "FG_ekfgate" not in d and h == "sur":
        p = json.load(open(f"{OUT}/pre_sw/B0_{route}_s{s}.json")); d["FG_ekfgate"] = dict(p["fg"], recovery_k=None, from_pre1=True)
    rows[s] = d
seeds = sorted(rows); ARMS = ("EKF_gate", "FG_ekfgate", "EKF_nogate", "FG_nogate")
la = {a: np.array([rows[s][a]["log_anees"] for s in seeds]) for a in ARMS if all(a in rows[s] for s in seeds)}
rng = np.random.default_rng(0)


def ci(d):
    b = rng.integers(0, len(d), (20000, len(d))); m = d[b].mean(1); return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def pair(a, b, keep):
    d = (la[a] - la[b])[keep]; return dict(mean=float(d.mean()), median=float(np.median(d)), ci95=ci(d), n=int(keep.sum()),
                                          within_delta=bool(abs(d.mean()) <= np.log(1.15)))


all_ = np.ones(len(seeds), bool); no14 = np.array([s != 14 for s in seeds])
P = (("FG_nogate", "EKF_nogate"), ("EKF_nogate", "EKF_gate"), ("FG_ekfgate", "EKF_gate"), ("FG_nogate", "FG_ekfgate"))
out = dict(h=h, route=route, seeds=seeds, delta=float(np.log(1.15)),
           pairs={f"{a}-{b}": dict(all=pair(a, b, all_), excl_s14=pair(a, b, no14)) for a, b in P if a in la and b in la},
           anees_median={a: float(np.median(np.exp(v))) for a, v in la.items()},
           anees_gt_10={a: [s for s, v in zip(seeds, np.exp(la[a])) if v > 10] for a in la},
           recovery_k={a: {str(s): rows[s][a].get("recovery_k") for s in seeds} for a in ARMS if a in la},
           x0_yaw_err_deg={str(s): rows[s]["x0_yaw_err_deg"] for s in seeds},
           rejected_frac={str(s): rows[s]["EKF_gate"]["rejected_frac"] for s in seeds})
sfx = "" if CG == "confirm_gate" else "_" + CG
with open(f"{OUT}/CONFIRM_GATE_{h}_{route}{sfx}.json", "x") as fh: json.dump(out, fh, indent=1)
for k, v in out["pairs"].items(): print(k, {q: (round(v[q]["mean"], 3), [round(c, 3) for c in v[q]["ci95"]]) for q in v})
print("ANEES>10:", out["anees_gt_10"])
