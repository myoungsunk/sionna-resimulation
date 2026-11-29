"""Summaries for stages 4 (S-GM) and 5 (N1-N6 evaluation), preregistered rules (plan v2 §0.2 B1, §0.5, §0.11).

usage: stage45_summary.py STAGE H [--variant V] [--x0-offset DEG] [--p0 DEG] [--cond C]
Per route: Delta(route) = mean over seeds of [log ANEES(arm a) - log ANEES(arm b)] (paired by seed, cond, x0).
"Improved" (a better than b) on N: median_route Delta <= -delta, all six Delta < 0, no Delta > +delta; delta = ln 1.15.
Absolute (per arm): pooled ANEES <= 3.9 and coverage >= 0.90 (median over runs, and per-route medians reported).
Comparisons: T3-T1 (key), T1-T1p, T3-T1p, T1p-T0, and F-E for each arm. Missing runs are listed, never imputed.
Output: results/STAGE45_<STAGE>_<H>_<tag>.json (refuses to overwrite).
"""
import sys, glob, json, os
import numpy as np
from common import *

a = [x for x in sys.argv[1:] if not x.startswith("--")]; kw = {sys.argv[i][2:]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1) if sys.argv[i].startswith("--")}
stage, h = a[0], a[1]; variant = kw.get("variant", "base" if stage == "sgm" else "none"); off = float(kw.get("x0-offset", 0)); p0 = float(kw.get("p0", 5))
conds = [kw["cond"]] if "cond" in kw else ["B0", "L2_GYRO_ARW"]
D = np.log(1.15); ROUTES = ["N1", "N2", "N3", "N4", "N5", "N6"]; SEEDS = range(10, 30)
runs = {}
for f in glob.glob(f"{OUT}/stage45/{stage}/{h}_*_{variant}_x0{off:+g}_p0{p0:g}.json"):
    d = json.load(open(f))
    if d["cond"] in conds: runs[(d["cond"], d["route"], d["seed"], d["arm"] + d["est"])] = d
ARMS = sorted({k[3] for k in runs})


def delta(x, y):
    per = {}
    for rt in ROUTES:
        v = [runs[(c, rt, s, x)]["log_anees"] - runs[(c, rt, s, y)]["log_anees"] for c in conds for s in SEEDS if (c, rt, s, x) in runs and (c, rt, s, y) in runs]
        if v: per[rt] = dict(n=len(v), mean=float(np.mean(v)), seed_sd=float(np.std(v, ddof=1)) if len(v) > 1 else None)
    m = [per[r]["mean"] for r in per]
    if not m: return None
    return dict(per_route=per, n_routes=len(per), median=float(np.median(m)), all_negative=bool(all(v < 0 for v in m)), worst=float(max(m)),
                improved=bool(len(per) == 6 and np.median(m) <= -D and all(v < 0 for v in m) and max(m) <= D))


out = dict(stage=stage, h=h, variant=variant, x0_offset_deg=off, p0_deg=p0, conds=conds, delta=float(D), n_runs=len(runs), arms=ARMS, absolute={}, comparisons={})
for arm in ARMS:
    r = [v for k, v in runs.items() if k[3] == arm]
    out["absolute"][arm] = dict(n=len(r), anees_median=float(np.median([v["anees"] for v in r])), cover95_median=float(np.median([v["cover95"] for v in r])),
                                yaw_rmse_deg_median=float(np.median([v["yaw_rmse_deg"] for v in r])), pos_rmse_median=float(np.median([v["pos_rmse"] for v in r])),
                                anees_ok=bool(np.median([v["anees"] for v in r]) <= 3.9), cover_ok=bool(np.median([v["cover95"] for v in r]) >= 0.90),
                                route_anees_median={rt: float(np.median([v["anees"] for v in r if v["route"] == rt])) for rt in ROUTES if any(v["route"] == rt for v in r)},
                                anees_far_bin_median=float(np.median([v["anees_by_bin"]["2"] for v in r if v["anees_by_bin"]["2"] is not None])) if any(v["anees_by_bin"]["2"] is not None for v in r) else None,
                                recovery_k_median_recovered=float(np.median([v["recovery_k"] for v in r if v["recovery_k"] is not None])) if any(v["recovery_k"] is not None for v in r) else None,
                                never_recovered=int(sum(v["recovery_k"] is None for v in r)), wall_s_median=float(np.median([v["wall_s"] for v in r])))
for e in ("E", "F"):
    for x, y in (("T3", "T1"), ("T1", "T1p"), ("T3", "T1p"), ("T1p", "T0")):
        if x + e in ARMS and y + e in ARMS: out["comparisons"][f"{x}{e}-{y}{e}"] = delta(x + e, y + e)
for arm in ("T0", "T1p", "T1", "T3"):
    if arm + "F" in ARMS and arm + "E" in ARMS: out["comparisons"][f"{arm}F-{arm}E"] = delta(arm + "F", arm + "E")
exp = {(c, rt, s, arm) for c in conds for rt in ROUTES for s in SEEDS for arm in ARMS}; out["missing"] = sorted("|".join(map(str, k)) for k in exp - set(runs))
out["n_missing"] = len(out["missing"])
tag = f"{variant}_x0{off:+g}_p0{p0:g}" + ("" if len(conds) == 2 else "_" + conds[0])
fn = f"{OUT}/STAGE45_{stage}_{h}_{tag}.json"
with open(fn, "x") as fh: json.dump(out, fh, indent=1)
print(os.path.basename(fn), "runs", len(runs), "missing", out["n_missing"])
for k, v in out["absolute"].items(): print(" ", k, {q: (round(w, 3) if isinstance(w, float) else w) for q, w in v.items() if q not in ("route_anees_median",)})
for k, v in out["comparisons"].items():
    if v: print(" ", k, "median", round(v["median"], 3), "all<0", v["all_negative"], "worst", round(v["worst"], 3), "improved", v["improved"], "routes", v["n_routes"])
