"""Summary of stageH runs. usage: stageH_summary.py DIR [OUT.md] [REF_VARIANT]  (REF default "base"; variants carry +jdrop / +kvar tags)
Variant = mode + dpsi (off | rot | all). Reference = base, dpsi off (= fgv S-E/U1A+krig, reproduced to 1e-14).
Per case (route, seed, Δ) and estimator: fail (heading NEES>10.83 lock >= 50) / lock / yaw RMSE.
Verdict per variant (rules fixed before results):
  fixed   = reference-failing cases that do not fail
  harmed  = reference-passing cases that fail
  Δ0 cost = Δ0 controls: median yaw RMSE ratio variant/reference (acceptable <= 1.25), median floor ANEES
"""
import sys, json, glob, collections
import numpy as np
D = sys.argv[1]; rows = [json.load(open(f)) for f in glob.glob(D + "/*.json")]
var = lambda r: (r["mode"] + ("" if r.get("dpsi", "off") == "off" else "/dpsi-" + r["dpsi"]) + ("" if r.get("jump", "keep") == "keep" else "+jdrop")
                 + ("" if r.get("rs", "geo") == "geo" else "+kvar"))
REF = sys.argv[3] if len(sys.argv) > 3 else "base"
key = lambda r: (r["est"], r["arm"], r["route"], r["seed"], "nat" if r["head_abs_deg"] is None else r["head_abs_deg"])
by = collections.defaultdict(dict)
for r in rows: by[key(r)][var(r)] = r
BASEV = ["base", "rot", "adapt", "rotadapt", "rot/dpsi-rot", "rotadapt/dpsi-rot", "base/dpsi-all", "rot/dpsi-all", "rotadapt/dpsi-all"]
V = [v + t for t in ["", "+jdrop", "+jdrop+kvar"] for v in BASEV if any(v + t in g for g in by.values())]
if len(sys.argv) > 4: V = [v for v in V if any(v.endswith(t) for t in sys.argv[4].split(","))] if sys.argv[4] != "all" else V
L = []; P = L.append
for est, arm in sorted({k[:2] for k in by}):
    ks = sorted([k for k in by if k[:2] == (est, arm)], key=lambda k: (k[2], k[3], str(k[4])))
    P(f"\n## est {est}, arm {arm}  (cell: fail/lock/yaw RMSE deg; rot_end = heading error after the rotation)\n")
    P("| route | seed | Δ | x0 err | " + " | ".join(V) + " | rot_end (off) | rot_end (dpsi) |"); P("|" + "---|" * (len(V) + 6))
    for k in ks:
        g = by[k]; c = []
        for v in V:
            r = g.get(v); c.append("-" if r is None else f"{'**F**' if r['floor']['fail'] else '.'}/{r['floor']['nh_lock1083_max']}/{r['yaw_rmse_deg']:.2f}")
        x0 = next(iter(g.values()))["x0_heading_err_deg"]
        tg = REF[len("base"):]; ro = g.get("rot" + tg, {}).get("heading_err_after_rotation_deg"); rd = g.get("rot/dpsi-rot" + tg, {}).get("heading_err_after_rotation_deg")
        P(f"| {k[2]} | {k[3]} | {k[4]} | {x0:+.1f} | " + " | ".join(c) + f" | {'' if ro is None else f'{ro:+.2f}'} | {'' if rd is None else f'{rd:+.2f}'} |")
    P(f"\n### verdict ({est}, {arm})\n\n| variant | ref fails | fixed | harmed | Δ0 yaw ratio (median) | Δ0 ANEES (median) | all-case yaw RMSE (median) |\n|---|---|---|---|---|---|---|")
    P(f"\nreference = {REF}")
    ref = [k for k in ks if REF in by[k]]
    for v in V:
        kk = [k for k in ref if v in by[k]]
        if not kk: continue
        bf = [k for k in kk if by[k][REF]["floor"]["fail"]]
        fx = sum(not by[k][v]["floor"]["fail"] for k in bf); hm = sum(by[k][v]["floor"]["fail"] for k in kk if not by[k][REF]["floor"]["fail"])
        z = [k for k in kk if k[4] == 0]
        yr = np.median([by[k][v]["yaw_rmse_deg"] / by[k][REF]["yaw_rmse_deg"] for k in z]) if z else float("nan")
        an = np.median([by[k][v]["floor"]["anees"] for k in z]) if z else float("nan")
        P(f"| {v} | {len(bf)} | {fx} | {hm} | {yr:.2f} | {an:.2f} | {np.median([by[k][v]['yaw_rmse_deg'] for k in kk]):.2f} |")
s = "\n".join(L); print(s)
if len(sys.argv) > 2: open(sys.argv[2], "w").write("# STAGE H summary\n" + s + "\n")
