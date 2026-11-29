"""Stage 2.2 sensitivity (post hoc, reported only, does not change the selection): C0s with the sweep Lpsi per distance bin
(28.2 / 30.3 / 17.2 deg) instead of the pooled 19.3 deg. The pooled sweep correlation mixes bins with different variances.
Output: results/STAGE2_CORR_SENS_LPSI.json"""
import sys, json; sys.path.insert(0, ".")
src = open("stage2_corr.py").read().split("t0 = time.time()\nout = dict(")[0].replace("cache=True", "cache=False")
ns = {"__name__": "stage2_corr_defs"}; exec(compile(src, "stage2_corr_defs", "exec"), ns)
np = ns["np"]; base = ns["loro"]("C0s")
LB = np.array(ns["LPSI_SWEEP_BIN"])
orig = ns["unpack"]
def unpack_bin(cm, x, b):
    if cm == "C0s": return np.full(len(b), np.exp(x[0])), LB[b]
    return orig(cm, x, b)
ns["unpack"] = unpack_bin; ns["fit"].__globals__["unpack"] = unpack_bin
alt = ns["loro"]("C0s")
out = dict(note=__doc__, pooled_lpsi_deg=float(np.degrees(ns["LPSI_SWEEP"])), bin_lpsi_deg=np.degrees(LB).tolist(),
           pooled_nll_pooled_lpsi=base["pooled_nll_per_obs"], pooled_nll_bin_lpsi=alt["pooled_nll_per_obs"],
           delta_bin_minus_pooled=alt["pooled_nll_per_obs"] - base["pooled_nll_per_obs"], ratio_by_route_bin_lpsi=alt["ratio_by_route"])
with open(ns["OUT"] + "/STAGE2_CORR_SENS_LPSI.json", "x") as fh: json.dump(out, fh, indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "note"}))
