"""STAGE Q step 1: packet-level s quality (Q_s) -> R_s, with NO spatial mean map.  Output results/STAGEQ_MODEL.json (never overwritten).

Why a proxy: the trained Q_s (|s_FP| + first-pulse A/B summed-power RMS width, corridor-trained, bins fixed) needs the per-tap
A/B CIR. N1-N6 have only the frozen V1 feature table (OBSERVATION_FEATURES); their H_full.npy is not in this repo or its
releases. So Q_s is rebuilt here from the two closest available features, fixed before any filter run:
    x1 = 1 - |s_FP|          (same as the trained Q_s)
    x2 = delay_rms_ns        (RMS delay spread of the CIR: stands in for the first-pulse RMS width; NOT the same feature)
Target (no map): e_s = s_FP - h_FFD,s(truth)   (packets z == RT, so this is exactly the filter's s error at the true pose)
Packets used: those where the regime filter keeps s (P(NLOS) <= 0.2), as in the filter.
Per held-out route (LORO, fitted on the other five):
  score = OLS of log(e_s^2 + 1e-6) on [1, x1, x2]  ->  Q bins at the training-score quantiles 1/3, 2/3 (Low / Mid / High)
  sigma2_Q[bin]   = mean e_s^2 of the training packets in the bin (bias not removed: no map)
  sigma2_G[bin]   = same with 4 elevation-quantile bins (geometry-only baseline, no map)
  sigma2_GQ[g, q] = sigma2_G[g] * mean(e^2 / sigma2_G | q bin) (geometry x quality, multiplicative)
--exlate: training packets with e_r = range_m - true range > 1 m (late first path; 8 in N5, 2 in N6, none flagged by the
  regime filter) are left out of the fit only (held-out evaluation keeps them) -> results/STAGEQ_MODEL_EXLATE.json.
Also reported: per-bin RMS on the held-out route (the analogue of the corridor/office table) and z^2 calibration.
"""
import sys, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import I, OUT
import fgu

t0 = time.time(); EXL = "--exlate" in sys.argv; fo = OUT + ("/STAGEQ_MODEL_EXLATE.json" if EXL else "/STAGEQ_MODEL.json")
MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); AN = np.array(MOD["anchor"]); DZ = float(MOD["dz"])
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"; HF = OUT + "/corr_check/N_HFFD.csv.gz"
o = pd.read_csv(FEAT); H = pd.read_csv(HF); R = []
for rt, g in o.groupby("route"):
    g = g.sort_values("pose_id").reset_index(drop=True); h = H[H.route == rt].set_index("pose_id").loc[g.pose_id]
    pn, _ = fgu.regime_pnlos(g.range_m.to_numpy(), g.log_fp_power.to_numpy(), MOD["power_baseline"])
    rho = np.hypot(g.x_eval - AN[0], g.y_eval - AN[1]).to_numpy()
    R.append(pd.DataFrame(dict(route=rt, pose_id=g.pose_id, e=g.s_fp.to_numpy() - h.h_s.to_numpy(), x1=1 - g.abs_s_fp.to_numpy(), x2=g.delay_rms_ns.to_numpy(),
                               elev=np.degrees(np.arctan2(DZ, rho)), use_s=pn <= 0.2,
                               late=(g.range_m.to_numpy() - np.sqrt(rho ** 2 + DZ ** 2)) > 1.)))
D = pd.concat(R, ignore_index=True); RT = sorted(D.route.unique()); res = {}
X = lambda d: np.c_[np.ones(len(d)), d.x1, d.x2]
for ho in RT:
    tr = D[(D.route != ho) & D.use_s & ~(D.late & EXL)]; te = D[(D.route == ho) & D.use_s].copy()
    beta, *_ = np.linalg.lstsq(X(tr), np.log(tr.e ** 2 + 1e-6), rcond=None); sc_tr = X(tr) @ beta; qe = np.quantile(sc_tr, [1 / 3, 2 / 3])
    qb = lambda sc: np.digitize(sc, qe); tr_q = qb(sc_tr); s2q = [float(np.mean(tr.e[tr_q == b] ** 2)) for b in range(3)]
    ge = np.quantile(tr.elev, [.25, .5, .75]); gb = lambda el: np.digitize(el, ge); tr_g = gb(tr.elev); s2g = [float(np.mean(tr.e[tr_g == b] ** 2)) for b in range(4)]
    gq = [float(np.mean(tr.e[tr_q == b] ** 2 / np.array(s2g)[tr_g[tr_q == b]])) for b in range(3)]
    te["q"] = qb(X(te) @ beta); te["g"] = gb(te.elev)
    v = dict(Q=np.array(s2q)[te.q], G=np.array(s2g)[te.g], GQ=np.array(s2g)[te.g] * np.array(gq)[te.q])
    res[ho] = dict(beta=[float(b) for b in beta], q_edges=[float(q) for q in qe], sigma2_Q=s2q, elev_edges=[float(x) for x in ge], sigma2_G=s2g, gq_factor=gq,
                   heldout_rms_by_Q=[float(np.sqrt(np.mean(te.e[te.q == b] ** 2))) if (te.q == b).any() else None for b in range(3)],
                   heldout_n_by_Q=[int((te.q == b).sum()) for b in range(3)],
                   heldout_mean_z2={k: float(np.mean(te.e ** 2 / vv)) for k, vv in v.items()},
                   heldout_z2_by_Q={k: [float(np.mean(te.e[te.q == b] ** 2 / vv[te.q.to_numpy() == b])) if (te.q == b).any() else None for b in range(3)] for k, vv in v.items()})
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(note=__doc__, exlate=EXL, n_used=int(D.use_s.sum()), folds=res,
           manifest=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0, sha256={p.split("/")[-1]: sha(p) for p in [__file__, FEAT, HF, OUT + "/STAGEU_MODEL.json"]}))
with open(fo, "x") as fh: json.dump(out, fh, indent=1)
for ho, r in res.items():
    print(ho, "RMS by Q (held-out)", [None if v is None else round(v, 3) for v in r["heldout_rms_by_Q"]], "n", r["heldout_n_by_Q"], "train sigma_Q", [round(math.sqrt(v), 3) for v in r["sigma2_Q"]],
          "z2", {k: round(v, 2) for k, v in r["heldout_mean_z2"].items()}, "z2 by Q (Q model)", [None if v is None else round(v, 2) for v in r["heldout_z2_by_Q"]["Q"]])
