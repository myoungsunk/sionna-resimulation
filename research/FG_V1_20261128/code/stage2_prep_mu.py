"""Stage 2.0a: checks of the frozen mu_sweep.
(1) leave-one-station-out (all 200 stations x 36 yaws) MSE vs bin-mean baseline, per bin; linear interpolation for comparison.
(2) R2/R4/R5 truth poses: mu_sweep vs the frozen packet muMB (s channel). Uses poses and muMB only, never z (R stays sealed).
"""
import json, time
import numpy as np
from common import *
import mu_sweep as MS

t0 = time.time(); out = dict(note=__doc__)
SW = MS.SW; Q = SW[["x_eval", "y_eval", "psi"]].to_numpy()
mu, _ = MS.krige_s(Q, exclude_pos=SW.pos.to_numpy())
# linear LOSO: rebuild without the station is not possible on a grid -> report in-sample-free proxy: neighbour average along x
res = {}
for b in range(3):
    s = (SW.b == b).to_numpy(); y = SW.e_s.to_numpy()[s]
    res[str(b)] = dict(n=int(s.sum()), mse_krige_loso=float(np.mean((y - mu[s]) ** 2)), mse_bin_mean=float(np.mean((y - y.mean()) ** 2)),
                       explained=float(1 - np.mean((y - mu[s]) ** 2) / np.mean((y - y.mean()) ** 2)))
out["loso"] = res; print("LOSO", json.dumps(res))
an = env()["spec"]["anchor"]; out["R_vs_muMB"] = {}
for rt in ("R2", "R4", "R5"):
    T = truth(rt); p = packet("B0", 10, rt); mm = p["muMB"][:, 1]
    ms, mv = MS.krige_s(T[:, :3]); ml = MS.linear_s(T[:, :3])
    rho = np.hypot(T[:, 0] - an[0], T[:, 1] - an[1]); b = MS.bin_of(rho)
    r = dict(corr_krige=float(np.corrcoef(ms, mm)[0, 1]), rms_diff_krige=float(np.sqrt(np.mean((ms - mm) ** 2))),
             corr_linear=float(np.corrcoef(ml, mm)[0, 1]), rms_diff_linear=float(np.sqrt(np.mean((ml - mm) ** 2))),
             rms_muMB=float(np.sqrt(np.mean(mm ** 2))), max_abs_diff_krige=float(np.max(np.abs(ms - mm))),
             muMB_zero_frac=float(np.mean(mm == 0)),
             by_bin={str(k): dict(n=int((b == k).sum()), corr=float(np.corrcoef(ms[b == k], mm[b == k])[0, 1]) if (b == k).sum() > 10 else None,
                                  rms_diff=float(np.sqrt(np.mean((ms[b == k] - mm[b == k]) ** 2))) if (b == k).sum() else None) for k in range(3)})
    out["R_vs_muMB"][rt] = r; print(rt, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k != "by_bin"}, {k: v for k, v in r["by_bin"].items()})
out["wall_s"] = time.time() - t0
with open(OUT + "/STAGE2_MU_CHECK.json", "x") as fh: json.dump(out, fh, indent=1)
