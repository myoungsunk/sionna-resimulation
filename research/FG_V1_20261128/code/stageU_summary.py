"""Stage U summary and preregistered judgment (SNOWBALL_HANDOFF_STAGEU.md §4). Reads results/stageU/<stage>/*.json
(or $STAGEU_OUT), writes results/STAGEU_SUMMARY_<STAGE>_<COND>.json (never overwritten).

usage: stageU_summary.py STAGE [--cond B0]
Route level = mean over seeds of log ANEES (and of the other metrics). delta = ln 1.15. "k/6" counts routes.
Version used for consistency: "floor" (P + sigma_alpha0^2 g g^T) for every arm; "raw" is reported next to it.
"""
import sys, os, json, glob, math
import numpy as np, pandas as pd
from common import OUT

stage = sys.argv[1]; kw = {sys.argv[i][2:]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1) if sys.argv[i].startswith("--")}; cond = kw.get("cond", "B0")
ROOT = os.environ.get("STAGEU_OUT", f"{OUT}/stageU"); tg = ("_" + kw["tag"]) if "tag" in kw else ""
fout = f"{OUT}/STAGEU_SUMMARY_{stage}_{cond}{tg}.json" if "STAGEU_OUT" not in os.environ else f"{ROOT}/SUMMARY_{stage}_{cond}.json"
if os.path.exists(fout): print("exists:", fout); sys.exit(0)
DELTA = math.log(1.15); rows = []
for f in sorted(glob.glob(f"{ROOT}/{stage}/{cond}_*_W*_x0+0_p05.json")):
    d = json.load(open(f))
    if d["W"] is not None: continue
    for v in ("raw", "floor"):
        m = d[v]; rows.append(dict(route=d["route"], seed=d["seed"], arm=d["arm"] + d["est"], v=v, la=m["log_anees"], cov=m["cover95"], nr=m["nees_rad"], nt=m["nees_tan"],
                                   nh=m["nees_head"], cov_h=m["cover95_head"], yaw=d["yaw_rmse_deg"], pos=d["pos_rmse"], rad=d["rad_rmse"], tan=d["tan_rmse"],
                                   nr_near=np.nanmean([m["by_bin"][k]["nees_rad"] for k in "01" if m["by_bin"][k]]), wall=d["wall_s"]))
D = pd.DataFrame(rows); G = D.groupby(["v", "arm", "route"]).mean(numeric_only=True); NS = D[D.v == "raw"].groupby(["arm", "route"]).size()
out = dict(stage=stage, cond=cond, delta=DELTA, n_runs=int(len(D) / 2), seeds_per_arm_route={f"{a}/{r}": int(n) for (a, r), n in NS.items()},
           route_means={v: {a: {r: {k: float(x) for k, x in G.loc[(v, a, r)].items()} for r in G.loc[(v, a)].index} for a in G.loc[v].index.get_level_values(0).unique()} for v in ("raw", "floor")})


def routes(a):
    return list(G.loc[("floor", a)].index) if ("floor", a) in G.index else []


def diff(a, b, col="la", v="floor"):
    rr = sorted(set(routes(a)) & set(routes(b))); return {r: float(G.loc[(v, a, r)][col] - G.loc[(v, b, r)][col]) for r in rr}


J = {}
if stage == "sgm2" and routes("U0F"):
    U = G.loc[("floor" if False else "raw", "U0F")]                   # S-GM v2 has no mean bias: raw covariance is the test
    ok = (np.exp(U.la) <= 3.9) & (U.nr <= 1.3) & (U.nt <= 1.3) & (U.nh <= 1.3)
    J["G1_implementation"] = dict(rule="U0F raw: ANEES <= 3.9 and radial, tangential, heading 1-dof NEES <= 1.3 in >= 5/6 routes; else STOP",
                                  per_route={r: dict(anees=float(np.exp(U.la[r])), nr=float(U.nr[r]), nt=float(U.nt[r]), nh=float(U.nh[r]), ok=bool(ok[r])) for r in U.index},
                                  n_ok=int(ok.sum()), passed=bool(ok.sum() >= 5))
    for a in ("U-krF", "U-nearF", "T1F", "U0E", "T1E"):
        if routes(a): J[f"{a}_minus_U0F_log_anees_raw"] = diff(a, "U0F", v="raw")
if stage == "neval":
    if routes("U0F") and routes("T1F"):
        d = diff("U0F", "T1F"); J["M1_U0_vs_T1"] = dict(rule="U0F - T1F log ANEES (floor) <= -delta in >= 4/6 routes", per_route=d, n=int(sum(v <= -DELTA for v in d.values())),
                                                        passed=bool(sum(v <= -DELTA for v in d.values()) >= 4))
        d = {r: float(math.log(G.loc[("raw", "U0F", r)].yaw / G.loc[("raw", "T1F", r)].yaw)) for r in routes("U0F") if r in routes("T1F")}
        J["M2_yaw_accuracy"] = dict(rule="ln(yaw RMSE U0F / T1F) <= delta in >= 4/6 routes (U0 not materially less accurate)", per_route=d,
                                    n=int(sum(v <= DELTA for v in d.values())), passed=bool(sum(v <= DELTA for v in d.values()) >= 4))
    for cand in ("U0F", "U1F", "U1AF", "U1A+krigF"):                                 # S1 / S2 / A / M1 for every candidate structure
        if not routes(cand): continue
        U = G.loc[("floor", cand)]; c = cand[:-1]
        J[f"S1_stop_kappa_r_{c}"] = dict(rule=f"STOP if {cand} radial NEES > 1.3 in >= 4/6 routes (range model wrong)",
                                         per_route={r: float(U.nr[r]) for r in U.index}, near_bins={r: float(U.nr_near[r]) for r in U.index},
                                         fired=bool((U.nr > 1.3).sum() >= 4))
        J[f"A_absolute_{c}"] = dict(rule=f"{cand} floor: ANEES <= 3.9, coverage >= 0.90, heading NEES <= 1.3",
                                    per_route={r: dict(anees=float(np.exp(U.la[r])), cov=float(U["cov"][r]), nh=float(U.nh[r]),
                                                       ok=bool(np.exp(U.la[r]) <= 3.9 and U["cov"][r] >= .9 and U.nh[r] <= 1.3)) for r in U.index})
        if routes("U+krigF"):
            d = diff(cand, "U+krigF"); J[f"S2_stop_dense_sweep_{c}"] = dict(rule=f"STOP if {cand} - U+krigF log ANEES (floor) > delta in >= 4/6 routes",
                                                                             per_route=d, fired=bool(sum(v > DELTA for v in d.values()) >= 4))
        if cand != "U0F" and routes("T1F"):
            d = diff(cand, "T1F"); J[f"M1_{c}_vs_T1"] = dict(rule=f"{cand} - T1F log ANEES (floor) <= -delta in >= 4/6", per_route=d, passed=bool(sum(v <= -DELTA for v in d.values()) >= 4))
            d = {r: float(math.log(G.loc[("raw", cand, r)].yaw / G.loc[("raw", "T1F", r)].yaw)) for r in routes(cand) if r in routes("T1F")}
            J[f"M2_{c}_yaw_accuracy"] = dict(rule=f"ln(yaw RMSE {cand} / T1F) <= delta in >= 4/6", per_route=d, passed=bool(sum(v <= DELTA for v in d.values()) >= 4))
        if cand != "U0F" and routes("U0F"):
            J[f"{c}_minus_U0F_log_anees"] = diff(cand, "U0F")
            J[f"{c}_over_U0F_pos_rmse"] = {r: float(G.loc[("raw", cand, r)].pos / G.loc[("raw", "U0F", r)].pos) for r in routes(cand) if r in routes("U0F")}
    for a in ("U-krF", "U-nearF", "U-regF", "U+dpsiF"):
        if routes(a) and routes("U0F"):
            d = diff(a, "U0F"); J[f"ablation_{a}"] = dict(rule=f"{a} - U0F log ANEES (floor); > delta in >= 4/6 routes: the removed part is needed; < -delta: harmful",
                                                         per_route=d, needed=bool(sum(v > DELTA for v in d.values()) >= 4), harmful=bool(sum(v < -DELTA for v in d.values()) >= 4))
    for a in ("U0", "T1", "U1", "U1A", "U1A+krig"):
        if routes(a + "F") and routes(a + "E"): J[f"{a}_EKF_minus_FG_log_anees"] = diff(a + "E", a + "F")
    # regression: T1F through fgu must reproduce the stage 4-5 T1F (P2) runs
    reg = []
    for f in sorted(glob.glob(f"{ROOT}/{stage}/{cond}_*_T1F_Wnone_x0+0_p05.json")):
        d = json.load(open(f)); g = f"{OUT}/stage45/neval/ffd_{cond}_{d['route']}_s{d['seed']}_T1F_none_x0+0_p05.json"
        if os.path.exists(g):
            e = json.load(open(g)); reg.append(abs(math.exp(d["raw"]["log_anees"]) - e["anees"]) / e["anees"])
    J["R0_regression_T1F"] = dict(rule="relative |ANEES(fgu T1F) - ANEES(stage45 T1F)| < 1e-9 for every pair", n=len(reg), max_rel=float(max(reg)) if reg else None,
                                  passed=bool(reg and max(reg) < 1e-9))
out["judgment"] = J
with open(fout, "x") as fh: json.dump(out, fh, indent=1)
print(json.dumps(J, indent=1)[:6000])
