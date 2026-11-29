"""Stage 3 prep (decision D3): range mean mu_r and range variance R_rr for N1-N6 from the station sweep only.

mu_r(x, y, psi) = simple kriging of the sweep e_r (= range_m - h_FFD,r, verified to 2e-15) with the frozen dev_02
KRIGE_PARAMS e_r parameters (mu_sweep.krige_s(lab="e_r")).
R_rr(rho) = variance of the sweep leave-one-station-out residual e_r - mu_r,LOSO per horizontal-distance bin [0,3), [3,6), [6,inf) m.
Check on N1-N6 (diagnostic only, not used to fit): eps_r - mu_r(truth) variance / R_rr per route and bin.
Output: results/STAGE3_RANGE_MODEL.json. Never overwrites.
"""
import json, time
import numpy as np, pandas as pd
from common import *
import mu_sweep as MS

t0 = time.time(); SW = MS.SW; Q = SW[["x_eval", "y_eval", "psi"]].to_numpy()
mu_loso, _ = MS.krige_s(Q, exclude_pos=SW.pos.to_numpy(), lab="e_r"); res = SW.e_r.to_numpy() - mu_loso
RRR = [float(np.var(res[SW.b == k])) for k in range(3)]
base = [float(np.var(SW.e_r[SW.b == k])) for k in range(3)]
R = pd.read_csv(OUT + "/stage2/N_RESIDUALS.csv.gz"); mr, _ = MS.krige_s(R[["x", "y", "psi"]].to_numpy(), lab="e_r")
e = R.eps_r.to_numpy() - mr; b = R.bin.to_numpy(); rr = np.array(RRR)[b]
chk = {rt: dict(ratio=float(np.mean(e[R.route == rt] ** 2 / rr[R.route == rt])),
                ratio_raw=float(np.mean(R.eps_r[R.route == rt] ** 2 / rr[R.route == rt])),
                by_bin={str(k): float(np.mean(e[(R.route == rt) & (b == k)] ** 2 / RRR[k])) if ((R.route == rt) & (b == k)).any() else None for k in range(3)})
       for rt in sorted(R.route.unique())}
out = dict(note=__doc__, R_rr_by_bin=RRR, sigma_r_by_bin=list(np.sqrt(RRR)), sweep_var_before_mu=base, bins_m=[0, 3, 6, 10],
           N_check=chk, N_var_reduction_by_mu_r=float(1 - np.var(e) / np.var(R.eps_r)), wall_s=time.time() - t0)
with open(OUT + "/STAGE3_RANGE_MODEL.json", "x") as fh: json.dump(out, fh, indent=1)
print("sigma_r by bin", np.round(np.sqrt(RRR), 4), "sweep before mu", np.round(np.sqrt(base), 4))
for k, v in chk.items(): print(k, round(v["ratio"], 2), "raw", round(v["ratio_raw"], 2), {a: (round(c, 2) if c else c) for a, c in v["by_bin"].items()})
print("N var reduction by mu_r", round(out["N_var_reduction_by_mu_r"], 3))
