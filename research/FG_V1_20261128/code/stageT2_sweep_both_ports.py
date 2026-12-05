"""Stage T2 (2026-12-05, exploratory): patch model fitted to the station sweep of BOTH anchor ports (no N data in the fit), so that
N1-N6 is an out-of-sample check.  TX1 sweep: results/n1n6_tx1_v1/SWEEP_FEATURES_TX1.csv.gz (commit 0b592878; its s_fp - e_s
equals results/stageT/SWEEP_HFFD_TX1.csv.gz to 8.4e-7).
Arms (S2 structure, weighted as stage T: one reweight by bin 1/sigma^2, cap 30, start stageT J0 parameters):
  K0   fit sweep TX0 only                    -> predict sweep TX1 and N TX1 (in-room port change, out of sample)
  K2   fit sweep TX0 + sweep TX1             -> N both ports (out of sample)
  K2h  same rows, target h_FFD               (capacity)
Sweep rows: all 200 stations, yaw every 30 deg, late rows of either port out.
Output (x mode): results/stageT/STAGET2_SWEEP_BOTH.json.
"""
import json, time
import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from stageP_common import *
from stageT_tx1 import geo_r, s_model, OUT_T


def main():
    fo = OUT_T / "STAGET2_SWEEP_BOTH.json"
    if fo.exists():
        raise SystemExit(f"exists, not overwritten: {fo}")
    sw, n = load()
    s1 = pd.read_csv(BASE / "results/n1n6_tx1_v1/SWEEP_FEATURES_TX1.csv.gz")[["x_eval", "y_eval", "yaw_deg", "s_fp", "e_s", "e_r", "valid"]]
    sw = sw.merge(s1.rename(columns={"s_fp": "s1", "e_s": "e1", "e_r": "er1", "valid": "valid1"}), on=["x_eval", "y_eval", "yaw_deg"], validate="one_to_one")
    sw["h1"] = sw.s1 - sw.e1
    k = sw[~sw.late & sw.valid1 & (sw.er1 <= 1.0) & ((sw.yaw_deg.round().astype(int) % 30) == 0)].copy()
    t1 = pd.read_csv(BASE / "results/n1n6_tx1_v1/OBSERVATION_FEATURES.csv.gz")[["route", "pose_id", "s_fp", "range_m"]]
    n = n.merge(t1.rename(columns={"s_fp": "s1", "range_m": "range1"}), on=["route", "pose_id"], validate="one_to_one")
    n = n.merge(pd.read_csv(OUT_T / "N_HFFD_TX1.csv.gz"), on=["route", "pose_id"], validate="one_to_one")
    nn = n[~n.late & ((n.range1 - n.h_r) <= 1.0)].copy(); rb = nn.rb.to_numpy()
    M = PatchModel([-3, -1, 0, 1, 3], [-3, -1, 1, 3])
    p0 = np.array(json.load(open(OUT_T / "STAGET_TX1.json"))["part4"]["J0"]["params"])
    G0 = geo_r(k.x_eval, k.y_eval, k.yaw_rad); Gn = geo_r(nn.x_eval, nn.y_eval, nn.yaw_eval_rad); kb = k.rb.to_numpy()
    res = {"note": "exploratory; fit uses sweep only, N is out of sample (same corridor)", "sweep_rows_per_port": int(len(k)),
           "N_rows": int(len(nn)), "N_e_s_tx0": rms_by_bin(nn.e_s, rb), "N_e_s_tx1": rms_by_bin(nn.s1 - nn.h_s_tx1, rb),
           "sweep_e_s_tx0": rms_by_bin(k.e_s, kb), "sweep_e_s_tx1": rms_by_bin(k.e1, kb), "arms": {}}
    arms = {"K0": ([0], "s"), "K2": ([0, 1], "s"), "K2h": ([0, 1], "h")}
    for name, (txs, target) in arms.items():
        t0 = time.time()
        Y = np.concatenate([(k.s_fp if tx == 0 else k.s1).to_numpy() if target == "s" else (k.h_ffd if tx == 0 else k.h1).to_numpy() for tx in txs])
        RB = np.concatenate([kb for _ in txs])
        pred = lambda p: np.concatenate([s_model(M, p, G0, tx) for tx in txs])
        x0 = p0.copy(); w = np.ones(len(Y))
        for it in range(2):
            r = least_squares(lambda p: (pred(p) - Y) * np.sqrt(w), x0, method="trf", x_scale="jac", max_nfev=3000); x0 = r.x
            if it == 0:
                s2 = pd.Series((pred(r.x) - Y) ** 2).groupby(RB).mean(); w = 1.0 / s2.reindex(RB).to_numpy(); w = np.maximum(w, w.max() / 30); w /= w.max()
        h0 = s_model(M, r.x, Gn, 0); h1 = s_model(M, r.x, Gn, 1); hs1 = s_model(M, r.x, G0, 1); hs0 = s_model(M, r.x, G0, 0)
        res["arms"][name] = {"nfev": int(r.nfev), "seconds": round(time.time() - t0),
                             "sweep_tx0_h_minus_hFFD": rms_by_bin(hs0 - k.h_ffd, kb), "sweep_tx1_h_minus_hFFD": rms_by_bin(hs1 - k.h1, kb),
                             "sweep_tx1_s_minus_h": rms_by_bin(k.s1 - hs1, kb),
                             "N_tx0_h_minus_hFFD": rms_by_bin(h0 - nn.h_s, rb), "N_tx1_h_minus_hFFD": rms_by_bin(h1 - nn.h_s_tx1, rb),
                             "N_tx0_s_minus_h": rms_by_bin(nn.s_fp - h0, rb), "N_tx1_s_minus_h": rms_by_bin(nn.s1 - h1, rb),
                             "N_tx0_bias": mean_by_bin(nn.s_fp - h0, rb), "N_tx1_bias": mean_by_bin(nn.s1 - h1, rb), "params": r.x.tolist()}
        print(name, json.dumps({q: {b: round(v, 4) for b, v in res["arms"][name][q].items()} for q in res["arms"][name] if isinstance(res["arms"][name][q], dict)}), flush=True)
    res["manifest"] = manifest(__file__, [BASE / "results/n1n6_tx1_v1/SWEEP_FEATURES_TX1.csv.gz", BASE / "results/n1n6_tx1_v1/OBSERVATION_FEATURES.csv.gz"])
    with open(fo, "x") as f:
        json.dump(res, f, indent=1)
    print("wrote", fo, json.dumps({q: res[q] for q in ("N_e_s_tx0", "N_e_s_tx1", "sweep_e_s_tx0", "sweep_e_s_tx1")}))


if __name__ == "__main__":
    main()
