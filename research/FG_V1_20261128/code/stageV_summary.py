"""VERIFY-HC-001 (plan v2) judgments. Reads results/stageV/{sgm3,neval}/*.json (or $STAGEV_OUT); writes into results/
(or $STAGEV_OUT) with "x" mode (never overwritten).

usage: stageV_summary.py v0 | v1 | v23 | final
  v0   STAGEV_SUMMARY_V0.json   H5 (G1 per arm on the judged runs: range w white, own-model data, FG raw covariance; route level =
                                exp(mean log ANEES) and mean 1-dof NEES over seeds; ANEES <= 3.9 and radial/tangential/heading <= 1.3 in
                                >= 5/6 routes), the x0 = truth control, the original-model and cross runs (reported), the false-failure
                                rate of the failure definition on S-Ad own-model runs (floor; must be <= 5 %), FG timing per arm.
  v1   STAGEV_SUMMARY_V1.json   H3a, H3b, H6, swap check, baseline-relative recovery k;
       STAGEV_V3_CASES.json     V3 / V2 cases: per route the failing cell (S-E, FG, P0 5) with the smallest |Delta| (tie: the negative
                                one), at most one per route; controls = the same routes at Delta 0; extras = N3/N6 seeds 14/15 (natural x0).
  v23  STAGEV_SUMMARY_V23.json  V2 screen (H1 per case), V3 ladder (H2), sign flip, controls, H7 (mirror capture) on failing runs.
  final STAGEV_SUMMARY.json     H1-H7 verdicts collected.
failure (primary) = heading NEES (floor) > 10.83 for >= 50 consecutive packets (fgv.metrics "fail").
"""
import sys, os, json, glob, math
import numpy as np, pandas as pd
from common import OUT

ph = sys.argv[1]; ROOT = os.environ.get("STAGEV_OUT", f"{OUT}/stageV"); SUMD = ROOT if "STAGEV_OUT" in os.environ else OUT
ROUTES = ["N1", "N2", "N3", "N4", "N5", "N6"]; DELTA = math.log(1.15)
PE = os.environ.get("STAGEV_PRIMARY_EST", "F")       # primary estimator (plan: FG); EKF only for local pipeline tests


def load(stage):
    rows = []
    for f in glob.glob(f"{ROOT}/{stage}/*.json"):
        d = json.load(open(f)); d["_file"] = os.path.basename(f); rows.append(d)
    return rows


def flat(d):
    return dict(route=d["route"], seed=d["seed"], arm=d["arm"], est=d["est"], zmode=d["zmode"], B=d["B"], rep=d["rep"], x0t=d["x0_truth"], ha=d["head_abs_deg"],
                hf=d["head_from"], p0=d["p0_deg"], nmax=d["nmax"], rww=d["range_w_white"], darm=d.get("data_arm"), fail=d["floor"]["fail"], fail_raw=d["raw"]["fail"],
                ma50_fail=d["floor"]["nh_ma50_max"] > 3.841458820694124, k=d["recovery_k"], kc=d["recovery_k_c"], la=d["raw"]["log_anees"], la_f=d["floor"]["log_anees"],
                nr=d["raw"]["nees_rad"], nt=d["raw"]["nees_tan"], nh=d["raw"]["nees_head"], nh_f=d["floor"]["nees_head"], yaw=d["yaw_rmse_deg"], wall=d["wall_s"],
                yerr=d.get("yaw_err_deg_first400"), file=d["_file"])


def write(name, obj):
    p = f"{SUMD}/{name}"
    if os.path.exists(p): print("exists:", p); sys.exit(0)
    with open(p, "x") as fh: json.dump(obj, fh, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("wrote", p)


def g1(D):
    G = D.groupby("route").agg(la=("la", "mean"), nr=("nr", "mean"), nt=("nt", "mean"), nh=("nh", "mean"), n=("la", "size"))
    per = {r: dict(anees=float(np.exp(x.la)), nr=float(x.nr), nt=float(x.nt), nh=float(x.nh), n=int(x.n),
                   ok=bool(np.exp(x.la) <= 3.9 and x.nr <= 1.3 and x.nt <= 1.3 and x.nh <= 1.3)) for r, x in G.iterrows()}
    return dict(per_route=per, n_ok=sum(v["ok"] for v in per.values()), passed=sum(v["ok"] for v in per.values()) >= 5)


if ph == "v0":
    D = pd.DataFrame([flat(d) for d in load("sgm3")]); out = dict(rule="G1: ANEES <= 3.9 and radial/tangential/heading NEES <= 1.3 (raw, FG) in >= 5/6 routes", primary_estimator=PE, arms={})
    own = D[D.darm == D.arm]
    for arm in ("S-Ad", "S-Ag-S", "S-Ag-L"):
        a = {}
        for est in ("F", "E"):
            J = own[(own.arm == arm) & (own.est == est) & own.rww & ~own.x0t]; C = own[(own.arm == arm) & (own.est == est) & own.rww & own.x0t]
            O = own[(own.arm == arm) & (own.est == est) & ~own.rww & ~own.x0t]; X = D[(D.arm == arm) & (D.est == est) & (D.darm != D.arm)]
            a[est] = dict(judged=g1(J) if len(J) else None, control=g1(C) if len(C) else None, original_model=g1(O) if len(O) else None,
                          cross=g1(X) if len(X) else None, wall_s_mean=float(J.wall.mean()) if len(J) else None)
        a["H5_passed"] = bool(a[PE]["judged"] and a[PE]["judged"]["passed"])
        if a[PE]["judged"] and not a["H5_passed"]:
            a["reading"] = "control passes, nominal fails -> initial transient" if (a[PE]["control"] or {}).get("passed") else "both fail -> implementation or the exact model"
        out["arms"][arm] = a
    S = own[(own.arm == "S-Ad") & own.rww & ~own.x0t]
    out["false_failure"] = {est: dict(n=int(len(S[S.est == est])), rate=float(S[S.est == est].fail.mean()) if len(S[S.est == est]) else None,
                                      rate_ma50_3p84=float(S[S.est == est].ma50_fail.mean()) if len(S[S.est == est]) else None) for est in ("F", "E")}
    ff = out["false_failure"][PE]["rate"]; out["failure_definition_calibrated"] = bool(ff is not None and ff <= 0.05)
    out["gate"] = dict(H5_any_exact_arm_passed=any(out["arms"][a]["H5_passed"] for a in out["arms"]), failure_definition_ok=out["failure_definition_calibrated"],
                       proceed_to_V1=out["failure_definition_calibrated"])
    write("STAGEV_SUMMARY_V0.json", out)

elif ph == "v1":
    D0 = pd.DataFrame([flat(d) for d in load("neval")]); D0 = D0[(D0.nmax == 400) & (D0.zmode == "orig")]; D = D0[D0.hf.isna()]
    GRID = set(np.round(np.arange(-15, 15.01, 2.5), 6)); V = D[(D.seed == 10) & D.ha.notna() & ~D.x0t & D.ha.round(6).isin(GRID)]; BL = D[(D.seed == 10) & D.x0t & (D.p0 == 5)]
    base = {(r.route, r.arm, r.est): r.kc for r in BL.itertuples()}
    cells = {}
    for r in V.itertuples(): cells[(r.route, r.ha, r.arm, r.p0, r.est)] = r
    out = dict(failure="heading NEES (floor) > 10.83 for >= 50 consecutive packets", table={})
    for (rt, ha, arm, p0, est), r in sorted(cells.items(), key=lambda kv: (kv[0][0], kv[0][2], kv[0][4], kv[0][3], kv[0][1])):
        out["table"].setdefault(f"{rt}|{arm}|{est}|P0{p0:g}", {})[f"{ha:+g}"] = dict(fail=bool(r.fail), k=int(r.kc), k_minus_base=(int(r.kc - base[(rt, arm, est)]) if (rt, arm, est) in base else None), yaw=float(r.yaw))
    def compare(a1, a2):
        per = {}
        for rt in ROUTES:
            cs = [(ha, cells.get((rt, ha, a1, 5.0, PE)), cells.get((rt, ha, a2, 5.0, PE))) for ha in sorted({k[1] for k in cells}) if abs(ha) >= 7.5]
            cs = [(ha, x, y) for ha, x, y in cs if x is not None and y is not None]
            if not cs: continue
            sd = [ha for ha, x, y in cs if x.fail != y.fail]; kr = [ha for ha, x, y in cs if max(x.kc + 1, y.kc + 1) / min(x.kc + 1, y.kc + 1) > 2]
            per[rt] = dict(n_cells=len(cs), status_differs_at=sd, k_ratio_gt2_at=kr, differs=bool(sd or len(kr) > len(cs) / 2),
                           fails=[int(sum(x.fail for _, x, _ in cs)), int(sum(y.fail for _, _, y in cs))],
                           median_k=[float(np.median([x.kc for _, x, _ in cs])), float(np.median([y.kc for _, _, y in cs]))])
        n = sum(v["differs"] for v in per.values())
        return dict(arms=[a1, a2], per_route=per, n_routes_differ=n, supported=(n >= 4) if per else None, undecided=not per)
    out["H3a"] = compare("S-white", "S-E"); out["H3b"] = compare("S-E", "S-Ad")
    fl = [(k, v) for k, v in cells.items() if k[3] == 5.0 and k[4] == PE and v.fail]
    h6 = [dict(route=k[0], ha=k[1], arm=k[2], fails_at_p0_15=bool(cells[(k[0], k[1], k[2], 15.0, PE)].fail) if (k[0], k[1], k[2], 15.0, PE) in cells else None) for k, v in fl]
    out["H6"] = dict(n_failing_cells_p0_5=len(fl), cells=h6, supported=bool(fl) and all(c["fails_at_p0_15"] is False for c in h6), undecided=not fl)
    SW = D0[D0.hf.notna() | ((D0.seed == 10) & D0.ha.isin([-13.6, -7.6]))]
    out["swap_check"] = [dict(route=r.route, seed=r.seed, head_from=None if pd.isna(r.hf) else int(r.hf), head_abs=None if pd.isna(r.ha) else float(r.ha), est=r.est, fail=bool(r.fail), k=int(r.kc)) for r in SW.itertuples() if r.arm == "S-E"]
    cases, ctrl = [], []
    for rt in ROUTES:
        f = sorted([k[1] for k, v in cells.items() if k[0] == rt and k[2] == "S-E" and k[3] == 5.0 and k[4] == PE and v.fail], key=lambda h: (abs(h), h))
        if f: cases.append(dict(route=rt, seed=10, args=f"--head-abs {f[0]:g}", head_abs=f[0])); ctrl.append(dict(route=rt, seed=10, args="--head-abs 0", head_abs=0.))
    extras = [dict(route=rt, seed=s, args="", head_abs=None) for rt in ("N3", "N6") for s in (14, 15)]
    write("STAGEV_SUMMARY_V1.json", out)
    write("STAGEV_V3_CASES.json", dict(rule="per route the failing cell (S-E, FG, P0 5) with the smallest |Delta| (tie: negative), at most one per route; "
                                      "controls = Delta 0 on the same routes; extras = N3/N6 seeds 14/15 (natural x0). Fixed before any V2/V3 run.",
                                      failing=cases, controls=ctrl, extras=extras, v3_run=bool(cases)))

elif ph == "v23":
    C = json.load(open(f"{SUMD}/STAGEV_V3_CASES.json")); MIR = json.load(open(OUT + "/STAGEV_MIRROR.json"))["routes"]
    D = pd.DataFrame([flat(d) for d in load("neval")]); D = D[(D.nmax == 400) & ~D.x0t & (D.p0 == 5) & D.hf.isna()]
    def sel(case, **kw):
        X = D[(D.route == case["route"]) & (D.seed == case["seed"])]
        X = X[X.ha.isna()] if case["head_abs"] is None else X[X.ha == case["head_abs"]]
        for k, v in kw.items(): X = X[X[k] == v]
        return X
    out = dict(V2={}, V3={}, H7={})
    for grp in ("failing", "controls", "extras"):
        for c in C[grp]:
            key = f"{grp}|{c['route']}|s{c['seed']}|{c['head_abs']}"
            out["V2"][key] = {z: {a: (bool(x.fail.iloc[0]) if len(x := sel(c, zmode=z, arm=a, est=PE)) else None) for a in ("S-white", "S-E", "S-Ad", "S-Ag-S", "S-Ag-L")}
                              for z in ("orig", "no_s", "no_r", "no_both")}
            lad = {}
            for B in (1, 5, 15, 50, 150):
                x = sel(c, zmode="perm", B=B, arm="S-E", est=PE); lad[B] = dict(n=int(len(x)), fails=int(x.fail.sum()))
            fl = sel(c, zmode="flip_s", arm="S-E", est=PE)
            out["V3"][key] = dict(ladder=lad, flip_fail=(bool(fl.fail.iloc[0]) if len(fl) else None),
                                  other_arms={a: {B: int(sel(c, zmode="perm", B=B, arm=a, est=PE).fail.sum()) for B in (1, 5, 15, 50, 150)} for a in ("S-white", "S-Ad")})
    # H1 per failing case (and extras), H2 pooled over the failing cases (S-E, FG)
    h1 = {}
    for key, v in out["V2"].items():
        if key.startswith("controls"): continue
        ns = v["no_s"]["S-E"]; lad = out["V3"][key]["ladder"]; r1 = lad[1]["fails"] / lad[1]["n"] if lad[1]["n"] else None
        h1[key] = ("observability (e_s removed still fails)" if ns else "magnitude (white errors of the same variance fail, B=1 rate > 0.5)" if (r1 is not None and r1 > .5)
                   else "supported (needs the e_s field)" if (ns is False and r1 is not None) else "undecided")
    out["H1"] = h1
    F = [k for k in out["V3"] if k.startswith("failing")]
    tot = {B: [sum(out["V3"][k]["ladder"][B]["fails"] for k in F), sum(out["V3"][k]["ladder"][B]["n"] for k in F)] for B in (1, 5, 15, 50, 150)}
    rate = {B: (f / n if n else None) for B, (f, n) in tot.items()}
    if not F: h2 = "undecided (no failing case from V1)"
    elif rate[150] is None or rate[150] < .10: h2 = "undecided (B=150 failure rate < 10 %: realization-specific)"
    else:
        Bs = (1, 5, 15, 50, 150); mono = all(tot[Bs[i + 1]][0] >= tot[Bs[i]][0] - 2 for i in range(len(Bs) - 1))
        h2 = "supported" if (rate[1] <= rate[150] / 2 and mono) else "not supported"
        if rate[1] > .5: h2 += "; magnitude row (B=1 rate > 0.5)"
    out["H2"] = dict(counts=tot, rates=rate, verdict=h2, controls_induced={k: out["V3"][k]["ladder"] for k in out["V3"] if k.startswith("controls")})
    # H7 on every failing FG run with a trace (V1 cells, V2/V3 originals, extras)
    allD = pd.DataFrame([flat(d) for d in load("neval")]); FR = allD[(allD.est == PE) & allD.fail & allD.yerr.notna()]
    def mirror_hit(y, th):
        if th is None: return False
        run = 0
        for v in np.abs(np.asarray(y) - th) <= 2.:
            run = run + 1 if v else 0
            if run >= 50: return True
        return False
    rows = []
    for r in FR.itertuples():
        m = MIR[r.route]; hits = {K: mirror_hit(r.yerr, m["K"][K]["theta_m_deg"]) for K in ("100", "200", "400")}
        rows.append(dict(file=r.file, route=r.route, arm=r.arm, zmode=r.zmode, hits=hits, straight=mirror_hit(r.yerr, m["straight_deg"]), mirror=any(hits.values())))
    out["H7"] = dict(n_failing_runs=len(rows), n_mirror=sum(x["mirror"] for x in rows), share=(sum(x["mirror"] for x in rows) / len(rows) if rows else None), runs=rows)
    write("STAGEV_SUMMARY_V23.json", out)

elif ph == "final":
    get = lambda n: json.load(open(f"{SUMD}/{n}")) if os.path.exists(f"{SUMD}/{n}") else None
    v0, v1, v23 = get("STAGEV_SUMMARY_V0.json"), get("STAGEV_SUMMARY_V1.json"), get("STAGEV_SUMMARY_V23.json")
    write("STAGEV_SUMMARY.json", dict(
        H1=v23 and v23["H1"], H2=v23 and v23["H2"]["verdict"], H3a=v1 and ("undecided" if v1["H3a"].get("undecided") else v1["H3a"]["supported"]), H3b=v1 and ("undecided" if v1["H3b"].get("undecided") else v1["H3b"]["supported"]),
        H5={a: v0["arms"][a]["H5_passed"] for a in v0["arms"]} if v0 else None, H6=v1 and ("undecided" if v1["H6"]["undecided"] else v1["H6"]["supported"]),
        H7=v23 and dict(share=v23["H7"]["share"], n=v23["H7"]["n_failing_runs"]), failure_definition_calibrated=v0 and v0["failure_definition_calibrated"],
        note="H4 is judged by stageV_v5.py (Actions)."))
