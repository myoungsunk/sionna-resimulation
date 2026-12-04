"""VERIFY-LOS-001 local judgment of E3 (tap rule for s) and E4 (two-path fit) from the Snowball extraction.
Plan: VERIFY_LOS_PLAN.md v1.1 section 5.  Output results/STAGEL_E3E4_JUDGMENT.json (x mode, never overwritten).

usage: python3 los_e3e4_judge.py            (run from research/FG_V1_20261128/code)

Inputs
  results/los_e3e4/N_LOS_E3E4.csv.gz   per packet and condition (clean, pnr35, pnr25): s at native30 / joint30 + k, s_native20,
                                       s_joint30, fit2 / fit1 s_LOS, rho_hat_m   (snowball_los_e3e4.py)
  results/corr_check/N_HFFD.csv.gz     h_s = h_FFD(truth) = LOS-only s, h_r = modelled range, per packet
  OBSERVATION_FEATURES.csv.gz          truth x, y (for the rho bin) and range_m
  SWEEP_FEATURES.csv.gz                200-station sweep (selection set: the 160 stations off the centre line)
Definitions
  e_s(candidate) = s(candidate) - h_s.  rho = horizontal distance truth pose - anchor (10, 0).  bins [0,1.5) [1.5,3) [3,6) [6,inf).
  late first path: range_m - h_r > 1 m (N) or e_r > 1 m (sweep).  Tables are given with and without these rows.
  Candidates   FP        s at the native30 tap (current)
               RULE      s at native30 - 1 tap if rho_hat >= 3 m, else at native30   (rho_hat from the measured range)
               native20  s at the 20 % crossing of the stronger port
               joint30   s at the 30 % crossing of the summed power
               (reported only: FP-1 everywhere; RULE_j = the same rule on the joint30 tap)
E3  selection on the sweep, off-centre stations: only FP and RULE can be formed from the feature table (ds_-1); native20 and
    joint30 need the raw sweep channel, so on the sweep they are not candidates.  RULE is selected if it lowers the rms in both
    far bins and raises neither near bin by more than 5 %; otherwise FP is kept and E3 ends.
    judgment on N1-N6, clean condition (plan): the selected rule against FP: rms down >= 15 % in [3,6) and in [6,inf), and up
    <= 5 % in [0,1.5) and [1.5,3).
E4  judgment on N1-N6, pnr25 condition (plan): fit2_j_s_los against the E3-selected rule computed from the same condition's
    columns: rms down >= 25 % in [6,inf) and up <= 5 % in every bin.
"""
import datetime, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
REPO = HERE.parents[2]
P1 = "research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8/"
F = {"e3e4": BASE / "results/los_e3e4/N_LOS_E3E4.csv.gz",
     "hffd": BASE / "results/corr_check/N_HFFD.csv.gz",
     "obs": REPO / (P1 + "lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"),
     "sweep": REPO / (P1 + "step3_sweep/dev_02/code/SWEEP_FEATURES.csv.gz")}
OUT = BASE / "results" / "STAGEL_E3E4_JUDGMENT.json"
BINS = [0.0, 1.5, 3.0, 6.0, np.inf]
LAB = ["0-1.5", "1.5-3", "3-6", "6+"]
NEAR, FAR = ["0-1.5", "1.5-3"], ["3-6", "6+"]
DZ, ANCHOR_XY = 2.2, (10.0, 0.0)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def rms_by_bin(e, rb):
    g = pd.Series(np.asarray(e, float) ** 2).groupby(np.asarray(rb), observed=True).mean()
    return {b: float(np.sqrt(g[b])) for b in LAB if b in g.index}


def rel(a, b):
    """relative change of rms a against rms b, per bin"""
    return {k: float(a[k] / b[k] - 1.0) for k in LAB if k in a and k in b}


def table(cands, rb, base):
    out = {}
    for name, e in cands.items():
        r = rms_by_bin(e, rb)
        out[name] = {"rms": r, "rel_vs_" + base: rel(r, rms_by_bin(cands[base], rb))}
    return out


def e3_pass(rl):
    return bool(all(rl[b] <= -0.15 for b in FAR) and all(rl[b] <= 0.05 for b in NEAR))


def e4_pass(rl):
    return bool(rl["6+"] <= -0.25 and all(v <= 0.05 for v in rl.values()))


def main():
    res = {"plan": "VERIFY_LOS_PLAN.md v1.1 section 5"}

    # ---- E3 selection on the sweep, off-centre stations
    sw = pd.read_csv(F["sweep"])
    sw = sw[sw.valid].copy()
    sw["rb"] = pd.cut(sw.rho, BINS, right=False, labels=LAB).astype(str)
    sw["rho_hat"] = np.sqrt(np.maximum(sw.range_m ** 2 - DZ ** 2, 0.0))
    sw["late"] = sw.e_r > 1.0
    sel = sw[(sw.y_eval.abs() > 1e-9) & ~sw.late]
    cs = {"FP": sel.e_s.to_numpy(), "RULE": np.where(sel.rho_hat >= 3.0, sel.e_s + sel["ds_-1"], sel.e_s),
          "FP-1": (sel.e_s + sel["ds_-1"]).to_numpy()}
    t = table(cs, sel.rb, "FP")
    rl = t["RULE"]["rel_vs_FP"]
    selected = "RULE" if all(rl[b] < 0 for b in FAR) and all(rl[b] <= 0.05 for b in NEAR) else "FP"
    res["E3_selection_sweep_offcentre"] = {"n_rows": int(len(sel)), "n_stations": int(sel[["x_eval", "y_eval"]].drop_duplicates().shape[0]),
                                           "late_rows_excluded": int((sw.late & (sw.y_eval.abs() > 1e-9)).sum()),
                                           "candidates": t, "selected": selected,
                                           "note": "native20 and joint30 cannot be formed from the sweep feature table"}

    # ---- N1-N6
    d = pd.read_csv(F["e3e4"])
    h = pd.read_csv(F["hffd"])
    o = pd.read_csv(F["obs"])[["route", "pose_id", "x_eval", "y_eval", "range_m"]]
    d = d.merge(h, on=["route", "pose_id"], validate="many_to_one").merge(o, on=["route", "pose_id"], validate="many_to_one")
    assert len(d) == 19167 and d.h_s.notna().all()
    d["rho"] = np.hypot(d.x_eval - ANCHOR_XY[0], d.y_eval - ANCHOR_XY[1])
    d["rb"] = pd.cut(d.rho, BINS, right=False, labels=LAB).astype(str)
    d["late"] = (d.range_m - d.h_r) > 1.0
    res["N_rows_per_bin"] = {b: int(n) for b, n in d[d.cond == "clean"].rb.value_counts().items()}
    res["N_late_rows"] = {r: int(n) for r, n in d[(d.cond == "clean") & d.late].groupby("route").size().items()}

    def cands(g):
        far = g.rho_hat_m >= 3.0
        return {"FP": g["s_n+0"] - g.h_s, "RULE": np.where(far, g["s_n-1"], g["s_n+0"]) - g.h_s,
                "native20": g.s_native20 - g.h_s, "joint30": g.s_joint30 - g.h_s,
                "FP-1": g["s_n-1"] - g.h_s, "RULE_j": np.where(far, g["s_j-1"], g["s_j+0"]) - g.h_s,
                "fit2_j": g.fit2_j_s_los - g.h_s, "fit1_j": g.fit1_j_s_los - g.h_s, "fit2_n": g.fit2_n_s_los - g.h_s}

    res["N"] = {}
    for cond in ["clean", "pnr35", "pnr25"]:
        for tag, g in [("all_rows", d[d.cond == cond]), ("late_excluded", d[(d.cond == cond) & ~d.late])]:
            c = cands(g)
            entry = {"n": int(len(g)), "vs_FP": table(c, g.rb, "FP")}
            base = selected
            entry["fit_vs_" + base] = {k: rel(rms_by_bin(c[k], g.rb), rms_by_bin(c[base], g.rb)) for k in ["fit2_j", "fit1_j", "fit2_n"]}
            entry["nan_fit2_j"] = int(np.isnan(np.asarray(c["fit2_j"], float)).sum())
            res["N"][f"{cond}|{tag}"] = entry

    # per route, far bins (report only)
    pr = {}
    for cond in ["clean", "pnr25"]:
        for r, g in d[d.cond == cond].groupby("route"):
            c = cands(g)
            pr[f"{cond}|{r}"] = {"RULE_vs_FP": rel(rms_by_bin(c["RULE"], g.rb), rms_by_bin(c["FP"], g.rb)),
                                 "fit2_j_vs_" + selected: rel(rms_by_bin(c["fit2_j"], g.rb), rms_by_bin(c[selected], g.rb))}
    res["N_per_route"] = pr

    # ---- verdicts
    v = {}
    for tag in ["all_rows", "late_excluded"]:
        e3 = res["N"][f"clean|{tag}"]["vs_FP"]["RULE"]["rel_vs_FP"]
        e4 = res["N"][f"pnr25|{tag}"]["fit_vs_" + selected]["fit2_j"]
        v[tag] = {"E3_rule": selected, "E3_rel": e3, "L3_supported": bool(selected == "RULE" and e3_pass(e3)),
                  "E4_rel_vs_" + selected: e4, "L4_supported": e4_pass(e4)}
    res["verdict"] = v
    res["manifest"] = {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "argv": sys.argv, "numpy": np.__version__,
                       "pandas": pd.__version__, "sha256": {"los_e3e4_judge.py": sha256(__file__), **{k: sha256(p) for k, p in F.items()}}}
    with open(OUT, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"selected": selected, "verdict": v}, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
