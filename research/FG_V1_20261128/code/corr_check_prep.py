"""Correlation check, local prep: FFD observation h(truth) for every N1-N6 RT packet, so that the GitHub Actions run of
corr_check.py needs no FFD bundle (2 x 248 MB LFS banks). Output: results/corr_check/N_HFFD.csv.gz + N_HFFD.manifest.json
(never overwritten). Columns: route, pose_id, h_r, h_s (FFD at the evaluator truth pose, robot z from the spec)."""
import json, hashlib, datetime, os
import numpy as np, pandas as pd
from common import *
e = env(); m, sp = e["model"], e["spec"]
B = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"
fo = OUT + "/corr_check/N_HFFD.csv.gz"; assert not os.path.exists(fo)
o = pd.read_csv(B); rows = []
for rt, g in o.groupby("route"):
    g = g.sort_values("pose_id"); X = g[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy(); h, _ = m.batch(np.c_[X, np.zeros(len(X))], sp)
    rows.append(pd.DataFrame(dict(route=rt, pose_id=g.pose_id.to_numpy(), h_r=h[:, 0], h_s=h[:, 1])))
D = pd.concat(rows, ignore_index=True); D.to_csv(fo, index=False, float_format="%.12g", compression={"method": "gzip", "mtime": 0})
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
json.dump(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), rows=len(D), output=fo, output_sha256=sha(fo), input=B, input_sha256=sha(B),
               code_sha256=sha(__file__), native_banks_sha256={b: sha(str(FGV1 / "native" / b)) for b in ("LP_plus45_bank.npz", "LP_minus45_bank.npz")}),
          open(OUT + "/corr_check/N_HFFD.manifest.json", "x"), indent=1)
print(len(D), D.groupby("route").size().to_dict())
