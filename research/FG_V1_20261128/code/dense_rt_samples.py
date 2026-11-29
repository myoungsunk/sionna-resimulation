"""Convert dense_rt/DENSE_RT_POSES.csv into the N1-N6 RT case layout (one case per segment).

Writes dense_rt/rt_inputs/cases/D<kk>_aB_m0/SAMPLES.json with the fields the N1-N6 CIR extractor checks:
case, route, pose_id, sequence_index, global_pose_id, t, x, y, z, yaw (rad), plus segment metadata.
t = 0.2 * pose_id (placeholder, as in N1-N6; RT is static per pose). global_pose_id is unique across the dense run.
Also writes dense_rt/rt_inputs/ALL_SAMPLES.json (flat list) for runners that take one pose list.
"""
import json, os
import pandas as pd
from common import FGV1

D = FGV1 / "dense_rt"; P = pd.read_csv(D / "DENSE_RT_POSES.csv"); root = D / "rt_inputs" / "cases"
flat = []; g_id = 0
for sid, g in P.groupby("segment_id"):
    case = f"D{int(sid):02d}_aB_m0"; rows = []
    for i, r in enumerate(g.sort_values("pose_id").itertuples()):
        rows.append(dict(case=case, route=f"D{int(sid):02d}", pose_id=i, sequence_index=i, global_pose_id=g_id, t=round(0.2 * i, 9),
                         x=float(r.x_eval), y=float(r.y_eval), z=float(r.z_eval), yaw=float(r.yaw_eval_rad),
                         source_route=r.route, bin=r.bin, s_m=float(r.s_m)))
        g_id += 1
    os.makedirs(root / case, exist_ok=True); json.dump(rows, open(root / case / "SAMPLES.json", "w"), indent=0); flat += rows
json.dump(flat, open(D / "rt_inputs" / "ALL_SAMPLES.json", "w"), indent=0)
print(len(flat), "poses in", P.segment_id.nunique(), "cases ->", root)
