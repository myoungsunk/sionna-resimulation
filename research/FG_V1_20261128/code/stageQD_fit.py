"""STAGE QD step 1: refit the no-map s-noise models on N1-N6 for each first-path detector (Snowball pulse v2 features).
Output results/STAGEQD_MODEL.json (never overwritten).
Detectors: native30 (current), native20, joint30, joint20 (results/pulse_n1n6_v2). For each, s and the range move to that tap:
  s_det from the v2 table; z_r_det = range_m + (tap_det - tap_native) * dt * c  (dt = 1/(1028 * 1.95 MHz)).
Per held-out route (LORO over N1-N6), packets the filter uses for s (P(NLOS) <= 0.2):
  r_offset      median of (z_r_det - z_r_native) on the training routes (subtracted at run time so the FFD range offset fitted
                for native30 stays valid)
  sigma2_G      4 elevation-quantile bins of e_s,det = s_det - h_FFD,s(truth)
  gp_factor     mean(e^2 / sigma2_G | PALO tier)   (tier from the native first pulse, as computed on Snowball)
"""
import json, time, hashlib, datetime
import numpy as np, pandas as pd
from common import I, OUT
import fgu

t0 = time.time(); fo = OUT + "/STAGEQD_MODEL.json"; MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); DZ = float(MOD["dz"])
C0 = 299792458.0; DT = 1 / (1028 * 1.95e6)
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"; HF = OUT + "/corr_check/N_HFFD.csv.gz"; PF = OUT + "/pulse_n1n6_v2/N_PULSE_FEATURES.csv.gz"
DET = dict(native30=("s_fp", "tap_native"), native20=("s_native20", "tap_native20"), joint30=("s_joint30", "tap_joint30"), joint20=("s_joint20", "tap_joint20"))
o = pd.read_csv(FEAT); H = pd.read_csv(HF); V = pd.read_csv(PF)
d = o.merge(H[["route", "pose_id", "h_s"]], on=["route", "pose_id"]).merge(V.drop(columns=["s_fp"]), on=["route", "pose_id"])
pn, _ = fgu.regime_pnlos(d.range_m.to_numpy(), d.log_fp_power.to_numpy(), MOD["power_baseline"])
d["use"] = pn <= 0.2; d["el"] = np.degrees(np.arctan2(DZ, np.hypot(d.x_eval - 10., d.y_eval))); d["t"] = d.palo_tier.map({"low": 0, "middle": 1, "high": 2})
res = {}
for det, (sc, tc) in DET.items():
    s = d[sc] if sc != "s_fp" else d.s_fp; d["e"] = s - d.h_s; d["dr"] = (d[tc] - d.tap_native) * DT * C0; res[det] = {}
    for ho in sorted(d.route.unique()):
        tr = d[(d.route != ho) & d.use]; te = d[(d.route == ho) & d.use]
        ge = np.quantile(tr.el, [.25, .5, .75]); gb = lambda x: np.digitize(x, ge)
        s2g = [float(np.mean(tr.e[gb(tr.el) == b] ** 2)) for b in range(4)]
        gpf = [float(np.mean(tr.e[tr.t == b] ** 2 / np.array(s2g)[gb(tr.el[tr.t == b])])) for b in range(3)]
        res[det][ho] = dict(r_offset=float(np.median(tr.dr)), elev_edges=[float(x) for x in ge], sigma2_G=s2g, gp_factor=gpf,
                            heldout_rms_e=float(np.sqrt(np.mean(te.e ** 2))), heldout_n_abs_e_gt_03=int((abs(te.e) > .3).sum()),
                            heldout_z2_G=float(np.mean(te.e ** 2 / np.array(s2g)[gb(te.el)])),
                            heldout_z2_GP=float(np.mean(te.e ** 2 / (np.array(s2g)[gb(te.el)] * np.array(gpf)[te.t]))))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(note=__doc__, dt_ns=DT * 1e9, detectors=res,
           manifest=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0, sha256={p.split("/")[-1]: sha(p) for p in [__file__, FEAT, HF, PF]}))
with open(fo, "x") as fh: json.dump(out, fh, indent=1)
for det, r in res.items():
    print(det, {ho: (round(x["heldout_rms_e"], 3), x["heldout_n_abs_e_gt_03"], round(x["heldout_z2_G"], 2), round(x["heldout_z2_GP"], 2), round(x["r_offset"], 3)) for ho, x in r.items()})
