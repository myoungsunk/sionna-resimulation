"""Gate: no-reflector RT run versus archived RT LoS (L4) on all 899 station poses."""
import json, sys
import numpy as np, pandas as pd
import p3lib as L
t = L.load_traces(sys.argv[1]); banks = L.load_banks()
cond = pd.read_csv(L.P3 / "runs/conditions.csv").query("geom=='none'").set_index("cond")
poses = pd.read_csv(L.P3.parent / "P0/runs/pose_levels/pose_levels_899.csv"); out = []
for i, c in enumerate(t["cond"]):
    if c not in cond.index: continue
    p = poses[(poses.x_m - cond.x[c]).abs().lt(1e-9) & (poses.y_m - cond.y[c]).abs().lt(1e-9)]
    h = L.path_channels(banks, t["jones"][i, :, :1], t["node"], t["tau"][i, :1], t["ang"][i, :, :1], p.psi_deg.to_numpy())[0]
    out.append(p.assign(s_P3=L.s_le(h)))
out = pd.concat(out); out["diff"] = out.s_P3 - out.s_L4
out[["station", "rf_dir", "x_m", "y_m", "psi_deg", "s_L4", "s_P3", "diff"]].to_csv(L.P3 / "runs/parity_899.csv", index=False)
r = dict(n_pose=len(out), n_position=len(cond), max_abs=float(out["diff"].abs().max()), rms=float((out["diff"]**2).mean()**.5), tol=1e-4)
r["status"] = "PASS" if len(out) == 899 and r["max_abs"] < 1e-4 else "FAIL"
(L.P3 / "runs/parity_899.json").write_text(json.dumps(r, indent=1)); print(r)
