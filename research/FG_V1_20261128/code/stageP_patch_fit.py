"""Stage P: parametric wideband patch model for h_s, fitted to station sweeps, evaluated on N1-N6 (exploratory).
Model: stageP_common.PatchModel (port pattern harmonics with one delay per term, mirror port, anchor = same antenna, native30 FP
tap of the template CIR).  Start: ideal cavity patch (no FFD values).  Solver: scipy least_squares trf, x_scale 'jac'.
Structures: S1 = theta {-1, 1}, phi {-1, 1}; S2 = theta {-3, -1, 0, 1, 3}, phi {-3, -1, 1, 3}; degree 2 in u = 1 - cos(theta).
Fits (target = sweep s_fp "SWB" or h_FFD "capacity, no multipath"):
  S1, S2 on K18p (centre line x = 10.2 .. 17.85); S2 on K40 (centre line) and ALL200 (all stations, yaw every 30 deg),
  warm-started from the S2-K18p fit of the same target.
Output (x mode): results/stageP/STAGEP_PATCH_FIT.json, STAGEP_PATCH_PARAMS.json (fitted parameter vectors).   Runtime about 17 min.
"""
import json, time
import numpy as np
from scipy.optimize import least_squares
from stageP_common import *


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fo, fp = OUT / "STAGEP_PATCH_FIT.json", OUT / "STAGEP_PATCH_PARAMS.json"
    if fo.exists() or fp.exists():
        raise SystemExit(f"exists, not overwritten: {fo}")
    sw, n = load(); S = station_sets(sw)
    S["ALL200"] = S["ALL200"][(S["ALL200"].yaw_deg.round().astype(int) % 30) == 0]
    nn = n[~n.late]; rb = nn.rb.to_numpy(); Gn = geo(nn.x_eval, nn.y_eval, nn.yaw_eval_rad)
    models = {"S1": PatchModel([-1, 1], [-1, 1]), "S2": PatchModel([-3, -1, 0, 1, 3], [-3, -1, 1, 3])}
    runs = [("S1", "K18p", None), ("S2", "K18p", None), ("S2", "K40", "S2|K18p"), ("S2", "ALL200", "S2|K18p")]
    res = {"note": "exploratory, not preregistered; N1-N6 late rows excluded", "N_e_s_rms": rms_by_bin(nn.e_s, rb), "fits": {}}
    params = {}
    for mname, sname, warm in runs:
        M = models[mname]; d = S[sname]; G = geo(d.x_eval, d.y_eval, d.yaw_rad)
        for target in ("s_fp", "h_ffd"):
            x0 = M.init() if warm is None else params[f"{warm}|{target}"]
            t0 = time.time()
            r = least_squares(lambda p: M.s(p, G) - d[target].to_numpy(), x0, method="trf", x_scale="jac", max_nfev=4000)
            key = f"{mname}|{sname}|{target}"; params[key] = r.x
            h = M.s(r.x, Gn)
            res["fits"][key] = {"n_param": M.nparam(), "rows": len(d), "nfev": int(r.nfev), "seconds": round(time.time() - t0, 1),
                                "train_resid_rms": rms_by_bin(r.fun, d.rb),
                                "N_rms_h_minus_hFFD": rms_by_bin(h - nn.h_s.to_numpy(), rb),
                                "N_rms_s_minus_h": rms_by_bin(nn.s_fp.to_numpy() - h, rb),
                                "N_bias_s_minus_h": mean_by_bin(nn.s_fp.to_numpy() - h, rb)}
            print(key, json.dumps(res["fits"][key]["N_rms_s_minus_h"]), flush=True)
    res["manifest"] = manifest(__file__)
    with open(fp, "x") as f:
        json.dump({k: v.tolist() for k, v in params.items()}, f)
    with open(fo, "x") as f:
        json.dump(res, f, indent=1)
    print("wrote", fo)


if __name__ == "__main__":
    main()
