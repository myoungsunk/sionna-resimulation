"""Exploratory tables behind VERIFY_LOS_PLAN.md (2026-12-04): how the s error of the 200-station sweep depends on distance,
lateral offset, yaw, and on the CIR tap at which s is read.  No filter, no fit of a model.  Output results/LOS_EXPLORE_SWEEP.json
(x mode, never overwritten).

usage: python3 los_explore_sweep.py            (run from research/FG_V1_20261128/code)

Input: SWEEP_FEATURES.csv.gz (200 stations x 36 yaws, RT, frozen V1 extractor).
  e_s      = s_fp - h_FFD(truth)   (README section 10: equal to 8e-7), so h_FFD is the LOS-only s
  ds_{+-k} = s at tap (fp + k) - s at the fp tap (frozen series_dump.taps: same port powers, tap 0.499 ns)
  e_r > 1 m rows (late first path, 7 rows) are left out of every table and counted in the output.
Tables:
  A  rms e_s and rms e_r by rho bin x |y|
  B  per station, least squares of e_s over yaw on [1, cos 2psi, sin 2psi]: variance share of the mean, of the 2psi
     harmonic and of the rest (and the rest after adding 1psi and 4psi terms); averaged over stations per rho bin x |y|
  C  rms of (e_s + ds_k), i.e. the error of s read k taps away from the first-path tap, by rho bin
"""
import datetime, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SWEEP = REPO / ("research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8/step3_sweep/dev_02/code/"
                "SWEEP_FEATURES.csv.gz")
OUT = HERE.parent / "results" / "LOS_EXPLORE_SWEEP.json"
BINS = [0.0, 1.5, 3.0, 6.0, np.inf]
LABELS = ["0-1.5", "1.5-3", "3-6", "6+"]
DZ = 2.2
OFFS = [-8, -4, -2, -1, 1, 2, 4, 8]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def rms(v):
    return float(np.sqrt(np.mean(np.square(np.asarray(v, float)))))


def main():
    d = pd.read_csv(SWEEP)
    d = d[d.valid]
    late = d.e_r > 1.0
    c = d[~late].copy()
    c["ay"] = c.y_eval.abs().round(2)
    c["rb"] = pd.cut(c.rho, BINS, right=False, labels=LABELS)
    c["elev"] = np.degrees(np.arctan2(DZ, c.rho))
    res = {"rows": int(len(d)), "late_rows_excluded": int(late.sum()),
           "late_by_station": {f"{x}_{y}": int(n) for (x, y), n in d[late].groupby(["x_eval", "y_eval"]).size().items()},
           "elevation_deg_by_bin": {b: [round(float(g.elev.min()), 1), round(float(g.elev.max()), 1)]
                                    for b, g in c.groupby("rb", observed=True)}}

    A = {}
    for (b, ay), g in c.groupby(["rb", "ay"], observed=True):
        A[f"{b}|{ay}"] = {"n_rows": int(len(g)), "n_stations": int(g[["x_eval", "y_eval"]].drop_duplicates().shape[0]),
                          "rms_e_s": rms(g.e_s), "rms_e_r": rms(g.e_r)}
    res["A_rms_by_rho_absy"] = A

    rows = []
    for (x, y), g in c.groupby(["x_eval", "y_eval"]):
        if len(g) < 30:
            continue
        p = np.radians(g.yaw_deg.to_numpy(float))
        e = g.e_s.to_numpy(float)
        X2 = np.c_[np.ones_like(p), np.cos(2 * p), np.sin(2 * p)]
        k2 = np.linalg.lstsq(X2, e, rcond=None)[0]
        X4 = np.c_[X2, np.cos(p), np.sin(p), np.cos(4 * p), np.sin(4 * p)]
        k4 = np.linalg.lstsq(X4, e, rcond=None)[0]
        rows.append(dict(rb=g.rb.iloc[0], ay=g.ay.iloc[0], tot=np.mean(e ** 2), mean2=k2[0] ** 2,
                         h2=(k2[1] ** 2 + k2[2] ** 2) / 2, res=np.mean((e - X2 @ k2) ** 2), res4=np.mean((e - X4 @ k4) ** 2)))
    s = pd.DataFrame(rows)
    B = {}
    for (b, ay), g in s.groupby(["rb", "ay"], observed=True):
        tot = g.tot.mean()
        B[f"{b}|{ay}"] = {"n_stations": int(len(g)), "mean_e2": float(tot), "share_mean": float(g.mean2.mean() / tot),
                          "share_2psi": float(g.h2.mean() / tot), "share_rest": float(g.res.mean() / tot),
                          "share_rest_after_1_2_4psi": float(g.res4.mean() / tot)}
    res["B_yaw_shares_by_rho_absy"] = B

    C = {}
    for b, g in c.groupby("rb", observed=True):
        C[b] = {"fp": rms(g.e_s), **{f"tap{o:+d}": rms(g.e_s + g[f"ds_{o:+d}"]) for o in OFFS}}
    res["C_rms_by_tap_offset"] = C

    res["manifest"] = {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "argv": sys.argv,
                       "numpy": np.__version__, "pandas": pd.__version__,
                       "sha256": {"los_explore_sweep.py": sha256(__file__), "SWEEP_FEATURES.csv.gz": sha256(SWEEP)}}
    with open(OUT, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: res[k] for k in ("rows", "late_rows_excluded", "C_rms_by_tap_offset")}, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
