"""Eight measured-trajectory traces (9482 positions): path tables, group distortion, s at the actual heading."""
import os
for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"): os.environ[v] = "1"
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
import p4lib as P, paths_core as C
R, T = P.P4 / "runs", P.P4 / "server_trace"
PSI24 = np.arange(24) * 15.0
POSE = pd.read_csv(T / "DYNAMIC_8RUNS_POSES.csv")


def chunk(ids):
    bk = P.bank(); paths, groups, poses = [], [], []
    for i in ids:
        r = POSE.iloc[i]; y = r.yaw_deg
        p, g, sy, _ = C.position(bk, P.load_trace(T / f"rt1/trace/position_{i:05}.npz"), PSI24, np.array([y, y - 1, y + 1]))
        paths += [dict(pos=i) | a for a in p]; groups += [dict(pos=i) | a for a in g]
        poses.append(dict(pos=i, a_L4=(sy["direct"][2] - sy["direct"][1]) / np.deg2rad(2), a_L5=(sy["full"][2] - sy["full"][1]) / np.deg2rad(2)) | {"s_" + k: v[0] for k, v in sy.items()})
    return paths, groups, poses


if __name__ == "__main__":
    t0 = time.time(); n = int(sys.argv[1]) if len(sys.argv) > 1 else len(POSE)
    ids = np.linspace(0, len(POSE) - 1, n).astype(int) if n < len(POSE) else np.arange(n)
    man = json.loads((T / "rt1/RUN_MANIFEST.json").read_text()); rec = man["receipts"]
    xy = np.array([[a["x_m"], a["y_m"]] for a in rec[:len(POSE)]]); assert abs(xy - POSE[["x_map_m", "y_map_m"]].to_numpy()).max() < 1e-9
    out = [[], [], []]
    with ProcessPoolExecutor(8) as ex:
        for res in ex.map(chunk, np.array_split(ids, max(8, len(ids) // 100))):
            for o, a in zip(out, res): o += a
    if n < len(POSE):
        d = pd.DataFrame(out[2]); print(json.dumps(man["anchors_xyz_m"]), round(time.time() - t0), "s"); print(d.describe().round(4).to_string()); sys.exit()
    A = man["anchors_xyz_m"]; print(A)
    for name, o in zip(("traj_paths", "traj_groups", "traj_poses"), out):
        d = pd.DataFrame(o)
        if name == "traj_poses": d = POSE.merge(d, left_index=True, right_on="pos")
        d.to_csv(R / f"{name}.csv.gz", index=False, float_format="%.7g")
    print("done", len(out[2]), round(time.time() - t0), "s")
