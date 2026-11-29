"""Stage 2.1 check: parameter recovery of the exact-likelihood fit on synthetic residuals drawn from the model itself
(N1-N6 geometry, M1 sigma knots 0.012/0.03/0.06/0.12/0.16, L 0.3 m, Lpsi 20 deg, per-bin nugget). 3 replicates.
Output: results/STAGE2_VARIANCE_RECOVERY.json"""
import sys, types, numpy as np; sys.path.insert(0, ".")
sys.argv = ["x"]
src = open("stage2_variance.py").read().split("t0 = time.time(); out = dict(")[0].replace("cache=True", "cache=False")   # definitions only, no run
ns = {}; exec(compile(src, "stage2_variance_defs", "exec"), ns)
R = ns["R"]; rng = np.random.default_rng(7)
TH = np.log(np.array([0.012, 0.03, 0.06, 0.12, 0.16]) ** 2); L, LP = 0.3, np.radians(20)
lv, _ = ns["design"]("M1", R); s2 = np.exp(lv(TH)); f = ns["NUG"][R.bin.to_numpy()]; ds = R.ds.to_numpy(); dp = R.dpsi.to_numpy()
st = (R.route != R.route.shift()).to_numpy()
res = []
for rep in range(3):
    e = np.empty(len(R)); b = 0.
    for k in range(len(R)):
        b = rng.normal() if st[k] else np.exp(-abs(ds[k]) / L - abs(dp[k]) / LP) * b + np.sqrt(1 - np.exp(-abs(ds[k]) / L - abs(dp[k]) / LP) ** 2) * rng.normal()
        e[k] = np.sqrt(s2[k]) * (np.sqrt(1 - f[k]) * b + np.sqrt(f[k]) * rng.normal())
    D = R.copy(); D["eps_s"] = e; p = ns["fit"]("M1", D)
    res.append((p["L_m"], p["Lpsi_deg"], np.sqrt(np.exp(np.array(p["theta"])))))
    print("rep", rep, "L", round(p["L_m"], 3), "Lpsi", round(p["Lpsi_deg"], 1), "sigma knots", np.round(np.sqrt(np.exp(np.array(p["theta"]))), 4))
import json
with open(ns["OUT"] + "/STAGE2_VARIANCE_RECOVERY.json", "x") as fh: json.dump(dict(truth=dict(L_m=L, Lpsi_deg=20., sigma_knots=[0.012, 0.03, 0.06, 0.12, 0.16]), fits=[dict(L_m=a, Lpsi_deg=b, sigma_knots=c.tolist()) for a, b, c in res]), fh, indent=1)
print("written")
