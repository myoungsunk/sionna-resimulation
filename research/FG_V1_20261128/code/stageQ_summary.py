"""Summary of stageQ runs. usage: stageQ_summary.py DIR [OUT.md]
Per route x arm (median over seeds): floor ANEES, heading NEES (nh), yaw RMSE, pos RMSE, coverage, failures (heading lock rule).
Comparison rules fixed before results (no-map arms vs G, the no-map geometry baseline):
  better integrity  = median floor ANEES closer to 1 (|log ANEES| smaller) in >= 4/6 routes
  better accuracy   = median yaw RMSE lower in >= 4/6 routes, with no route worse than 1.25x
"""
import sys, json, glob, collections, math
import numpy as np
D = sys.argv[1]; rows = [json.load(open(f)) for f in glob.glob(D + "/*.json")]
by = collections.defaultdict(list)
for r in rows: by[(r["arm"], r["route"])].append(r)
ARMS = [a for a in ["ref", "G", "Q", "Qx", "GQ", "GQx", "G+rg", "Qx+rg", "GQ+rg", "GQx+rg", "Qx+lf", "P", "GP", "QPG", "P+pd", "GP+pd", "QPG+pd"] if any(k[0] == a for k in by)]; RT = sorted({k[1] for k in by})
med = lambda a, rt, f: float(np.median([f(r) for r in by[(a, rt)]])) if by[(a, rt)] else float("nan")
F = dict(anees=lambda r: r["floor"]["anees"], nees_head=lambda r: r["floor"]["nees_head"], yaw=lambda r: r["yaw_rmse_deg"], pos=lambda r: r["pos_rmse"],
         cover95=lambda r: r["floor"]["cover95"])
L = []; P = L.append
for name, f in F.items():
    P(f"\n### median {name}\n\n| arm | " + " | ".join(RT) + " |"); P("|---|" + "---|" * len(RT))
    for a in ARMS: P(f"| {a} | " + " | ".join(f"{med(a, rt, f):.3f}" for rt in RT) + " |")
P("\n### failures (heading lock rule) / seeds\n\n| arm | " + " | ".join(RT) + " |"); P("|---|" + "---|" * len(RT))
for a in ARMS: P(f"| {a} | " + " | ".join(f"{sum(r['floor']['fail'] for r in by[(a, rt)])}/{len(by[(a, rt)])}" for rt in RT) + " |")
P("\n### verdict vs G (no-map geometry)\n\n| arm | integrity better (routes) | accuracy better (routes) | worst yaw ratio | verdict |\n|---|---|---|---|---|")
for a in [x for x in ARMS if x not in ("G",)]:
    ib = sum(abs(math.log(med(a, rt, F["anees"]))) < abs(math.log(med("G", rt, F["anees"]))) for rt in RT)
    yr = [med(a, rt, F["yaw"]) / med("G", rt, F["yaw"]) for rt in RT]; ab = sum(y < 1 for y in yr)
    P(f"| {a} | {ib}/{len(RT)} | {ab}/{len(RT)} | {max(yr):.2f} | {'integrity+' if ib >= 4 else '-'} {'accuracy+' if ab >= 4 and max(yr) <= 1.25 else '-'} |")
s = "\n".join(L); print(s)
if len(sys.argv) > 2: open(sys.argv[2], "w").write(f"# STAGE Q summary ({D})\n" + s + "\n")
