"""Centreline stations: 32 positions, 1106 poses, from the archived traces."""
from io import BytesIO
from zipfile import ZipFile
import json
import numpy as np, pandas as pd
import p4lib as P, paths_core as C
R = P.P4 / "runs"; z = ZipFile(P.ZIP); B = "02_simulation/results/"
HF, HL = (np.load(BytesIO(z.read(B + f"H_{k}.npy")))[..., 0] for k in ("full", "LoS")); pw = pd.read_csv(BytesIO(z.read(B + "POWER.csv")))
pose = pw[["pose_id", "station_id", "attempt", "rf_dir", "x_m", "y_m", "yaw_deg"]].copy(); pose["s_L4"], pose["s_L5"] = P.L3.s_le(HL), P.L3.s_le(HF)
bk = P.bank(); paths, groups, chk = [], [], 0.0
for r in json.loads(z.read(B + "RUN_MANIFEST.json"))["receipts"]:
    t = P.load_trace(BytesIO(z.read(B + r["path"]))); q = pose[(pose.x_m == r["x_m"]) & (pose.y_m == r["y_m"])]
    p, g, sy, _ = C.position(bk, t, P.L3.PSI, q.yaw_deg.to_numpy(), phases=True)
    chk = max(chk, abs(sy["full"] - q.s_L5).max(), abs(sy["direct"] - q.s_L4).max())
    for k, v in sy.items(): pose.loc[q.index, "s_" + k] = v
    head = dict(task=r["task"], x_m=r["x_m"], y_m=r["y_m"], dx_m=r["x_m"] - P.RT_ANCHOR[0], r_m=float(np.hypot(r["x_m"] - P.RT_ANCHOR[0], r["y_m"])))
    paths += [head | a for a in p]; groups += [head | a for a in g]
old = pd.read_csv(P.P4.parent / "P0/runs/pose_levels/pose_levels_899.csv").merge(pose, left_on=["station", "rf_dir"], right_on=["attempt", "rf_dir"], suffixes=("_p0", ""))
pose["in899"] = pose.pose_id.isin(old.pose_id)
gate = dict(n_pose=len(pose), n_899=len(old), path_sum_vs_archive_s_max=float(chk), s_L4_vs_P0=float(abs(old.s_L4 - old.s_L4_p0).max()), s_L5_vs_P0=float(abs(old.s_L5 - old.s_L5_p0).max()),
            rms_L4_L5_899=float(np.sqrt(((old.s_L5 - old.s_L4)**2).mean())))
gate["status"] = "PASS" if len(old) == 899 and max(gate["s_L4_vs_P0"], gate["s_L5_vs_P0"]) < 1e-9 and chk < 1e-5 else "FAIL"
(R / "station_check.json").write_text(json.dumps(gate, indent=1)); print(gate)
for n, d in (("station_poses", pose), ("station_paths", pd.DataFrame(paths)), ("station_groups", pd.DataFrame(groups))): d.to_csv(R / f"{n}.csv", index=False, float_format="%.8g")
