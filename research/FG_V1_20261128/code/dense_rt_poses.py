"""B2 dense-RT pose list (input for the Snowball RT run; RT itself is not run here).

From the N1-N6 truth (0.2 s, ~4 cm) pick 2 m arclength segments that stay in one horizontal-distance bin
(near rho<2.5 m, mid 2.5-6 m, far >=6 m; anchor (10, 0)), >=3 segments per bin, at most one per route per bin,
preferring segments with different yaw-rate content. Each segment is resampled at 0.005 m (401 poses):
x, y linear in arclength, yaw linear on the unwrapped yaw. z = 0.45 m (as N1-N6).
Output: dense_rt/DENSE_RT_POSES.csv (+ DENSE_RT_SEGMENTS.json). Columns follow OBSERVATION_FEATURES naming.
"""
import json, os
import numpy as np, pandas as pd
from common import *

B = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball"
AN = np.array([10., 0.]); SEG = 2.0; STEP = 0.005; Z = 0.45
BINS = (("near", 0., 2.5), ("mid", 2.5, 6.), ("far", 6., 99.)); PER_BIN = 4
OUTD = str(FGV1 / "dense_rt"); os.makedirs(OUTD, exist_ok=True)

t = pd.read_csv(B + "/TRUTH_N1_N6.csv.gz")
cands = []
for rt, g in t.groupby("route"):
    X = g[["x", "y"]].values; yaw = np.unwrap(g["yaw_rad"].values)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]
    rho = np.linalg.norm(X - AN, axis=1)
    i = 0
    while i < len(s):
        j = np.searchsorted(s, s[i] + SEG)
        if j >= len(s): break
        seg = slice(i, j + 1); r = rho[seg]
        for name, lo, hi in BINS:
            if r.min() >= lo and r.max() < hi and np.all(np.diff(s[seg]) > 1e-6):   # moving, no stop
                cands.append(dict(route=rt, bin=name, i0=int(i), i1=int(j), s0=float(s[i]), rho_min=float(r.min()), rho_max=float(r.max()),
                                  dyaw_deg=float(np.degrees(abs(yaw[j] - yaw[i])))))
        i = j   # non-overlapping
chosen = []
for name, _, _ in BINS:
    c = sorted([q for q in cands if q["bin"] == name], key=lambda q: q["dyaw_deg"])
    pick, used = [], set()
    for q in (c[:: max(1, len(c) // (2 * PER_BIN))] if c else []):   # spread over yaw-rate content
        if q["route"] not in used: pick.append(q); used.add(q["route"])
        if len(pick) == PER_BIN: break
    assert len(pick) >= 3, (name, len(pick), len(c))
    chosen += pick
rows = []
for k, q in enumerate(chosen):
    g = t[t.route == q["route"]].iloc[q["i0"]:q["i1"] + 1]
    X = g[["x", "y"]].values; yaw = np.unwrap(g["yaw_rad"].values); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]
    sd = np.arange(0, SEG + 1e-9, STEP)
    x = np.interp(sd, s, X[:, 0]); y = np.interp(sd, s, X[:, 1]); w = np.interp(sd, s, yaw)
    q.update(segment_id=k, n=len(sd))
    for m, (a, b, c_) in enumerate(zip(x, y, w)):
        rows.append(dict(segment_id=k, route=q["route"], bin=q["bin"], pose_id=m, s_m=float(sd[m]), x_eval=a, y_eval=b, z_eval=Z,
                         yaw_eval_rad=float((c_ + np.pi) % (2 * np.pi) - np.pi)))
pd.DataFrame(rows).to_csv(OUTD + "/DENSE_RT_POSES.csv", index=False)
json.dump(dict(note=__doc__, step_m=STEP, seg_m=SEG, z=Z, anchor=AN.tolist(), segments=chosen, n_poses=len(rows)),
          open(OUTD + "/DENSE_RT_SEGMENTS.json", "w"), indent=1)
print(len(chosen), "segments", len(rows), "poses"); print(pd.DataFrame(chosen)[["segment_id", "route", "bin", "rho_min", "rho_max", "dyaw_deg"]])
