"""STAGE QP step 1: R_s from the trained PALO Q_s tiers on N1-N6 (first-pulse features from Snowball, results/pulse_n1n6).
Output results/STAGEQP_MODEL.json (never overwritten).
Target (no map): e_s = s_FP - h_FFD,s(truth); packets the filter uses for s (P(NLOS) <= 0.2). PALO score/tiers are used as given
(corridor-fit logistic, tiers low < 0.1766 < middle < 0.4629 < high); only the variance per tier is fitted, LORO over N routes:
  sigma2_P[tier]       = mean e^2 of the training packets in the tier
  sigma2_G[elev bin]   = 4 elevation-quantile bins (as stageQ_fit)
  gp_factor[tier]      = mean(e^2 / sigma2_G | tier)
'pd' = port disagreement: native FP tap - B FP tap >= 5 (40 of 6,389 N packets). Variants fitted with these packets left out of
training (they are dropped at run time in the +pd arms); the no-pd variants keep them.
"""
import json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import I, OUT
import fgu

t0 = time.time(); fo = OUT + "/STAGEQP_MODEL.json"; MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); DZ = float(MOD["dz"])
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"; HF = OUT + "/corr_check/N_HFFD.csv.gz"; PF = OUT + "/pulse_n1n6/N_PULSE_FEATURES.csv.gz"
o = pd.read_csv(FEAT); H = pd.read_csv(HF); Pp = pd.read_csv(PF)
d = o.merge(H[["route", "pose_id", "h_s"]], on=["route", "pose_id"]).merge(Pp[["route", "pose_id", "palo_tier", "tap_native_minus_B", "s_fp"]].rename(columns={"s_fp": "s_chk"}), on=["route", "pose_id"])
assert np.abs(d.s_fp - d.s_chk).max() < 1e-9
pn, _ = fgu.regime_pnlos(d.range_m.to_numpy(), d.log_fp_power.to_numpy(), MOD["power_baseline"])
d["e"] = d.s_fp - d.h_s; d["el"] = np.degrees(np.arctan2(DZ, np.hypot(d.x_eval - 10., d.y_eval))); d["use"] = pn <= 0.2; d["pd"] = d.tap_native_minus_B >= 5
T = {"low": 0, "middle": 1, "high": 2}; d["t"] = d.palo_tier.map(T)
res = {}
for ho in sorted(d.route.unique()):
    r = {}
    for var, drop in (("keep", False), ("nopd", True)):
        tr = d[(d.route != ho) & d.use & ~(d.pd & drop)]; te = d[(d.route == ho) & d.use & ~(d.pd & drop)]
        ge = np.quantile(tr.el, [.25, .5, .75]); gb = lambda x: np.digitize(x, ge)
        s2g = [float(np.mean(tr.e[gb(tr.el) == b] ** 2)) for b in range(4)]; s2p = [float(np.mean(tr.e[tr.t == b] ** 2)) for b in range(3)]
        gpf = [float(np.mean(tr.e[tr.t == b] ** 2 / np.array(s2g)[gb(tr.el[tr.t == b])])) for b in range(3)]
        v = dict(P=np.array(s2p)[te.t], G=np.array(s2g)[gb(te.el)], GP=np.array(s2g)[gb(te.el)] * np.array(gpf)[te.t])
        r[var] = dict(elev_edges=[float(x) for x in ge], sigma2_G=s2g, sigma2_P=s2p, gp_factor=gpf,
                      heldout_rms_by_tier=[float(np.sqrt(np.mean(te.e[te.t == b] ** 2))) if (te.t == b).any() else None for b in range(3)],
                      heldout_z2={k: float(np.mean(te.e ** 2 / x)) for k, x in v.items()},
                      heldout_z2_by_elev={k: [float(np.mean((te.e ** 2 / x)[gb(te.el) == b])) if (gb(te.el) == b).any() else None for b in range(4)] for k, x in v.items()})
    res[ho] = r
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(note=__doc__, folds=res, n_pd=int(d.pd.sum()), n_used=int(d.use.sum()),
           manifest=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0, sha256={p.split("/")[-1]: sha(p) for p in [__file__, FEAT, HF, PF]}))
with open(fo, "x") as fh: json.dump(out, fh, indent=1)
for ho, r in res.items():
    for var in ("keep", "nopd"):
        x = r[var]; print(ho, var, "sigma_P", [round(math.sqrt(v), 3) for v in x["sigma2_P"]], "RMS by tier", [None if v is None else round(v, 3) for v in x["heldout_rms_by_tier"]],
                          "z2", {k: round(v, 2) for k, v in x["heldout_z2"].items()}, "P z2 by elev", [None if v is None else round(v, 2) for v in x["heldout_z2_by_elev"]["P"]])
