"""STAGE QT step 1: train the s-noise models on N1-N6, check them on corridor R2/R4/R5 and on Office.  (no filter)
Output results/STAGEQT_TRANSFER.json (never overwritten).

Target everywhere: e_s = s_FP - h_FFD,s(truth pose), no spatial mean map (the FG residual at the true pose).
  N1-N6: OBSERVATION_FEATURES + corr_check/N_HFFD;  R2/R4/R5: OBSERVATION_FEATURES_LABELS (aB_m0, full; its e_s column equals
  s - h_FFD to 4e-15, checked);  Office O01-O03: OFFICE_ROUTE_FEATURES e_s (anchor (5, 2.2, 2.65), same FFD bank), LOS rows (575)
  and all rows (811).
Features available in all three sets (V1 frozen extractor): abs_s_fp, delay_rms_ns (80-tap window RMS; NOT the first-pulse
width of the trained PALO Q_s), elevation from the anchor geometry (dz 2.2 m in both scenes).
Models trained once on all N1-N6 packets that the filter uses for s (P(NLOS) <= 0.2), then frozen:
  G   sigma2 by 4 elevation bins (N quantile edges)
  Q   proxy score = OLS of log(e^2 + 1e-6) on [1, 1-|s|, delay_rms_ns]; 3 bins at the N tertiles; sigma2 by bin
  GQ  sigma2_G[g] * factor_Q[q]
On each target: mean z^2 = e^2 / sigma2 (1 = calibrated), z^2 by model-variance quintile, by elevation bin and by Q bin,
Spearman(sigma2, e^2), and AUROC of the score for |e_s| > 0.05.  For R2/R4/R5 the trained PALO score (zip, first-pulse width,
fitted on these same R packets with the Full-LoS label) is evaluated on the same FG target for comparison (in-sample for it).
"""
import sys, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score
from common import I, OUT
import fgu

t0 = time.time(); fo = OUT + "/STAGEQT_TRANSFER.json"
MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); DZ = float(MOD["dz"])
G1 = I.rsplit("/INTEGRITY_DIAG_001", 1)[0]
FN = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"; HN = OUT + "/corr_check/N_HFFD.csv.gz"
FR = G1 + "/MOUNT45_VALIDATION_20261116/frozen_inputs/OFFICE_CORRIDOR_TRANSFER_FIX_20261026/6a69a36ad0f5_OBSERVATION_FEATURES_LABELS.csv.gz"
FO = I + "/dist_unc_m8/office_transfer/OFFICE_ROUTE_FEATURES.csv.gz"
ZIP = sys.argv[1] if len(sys.argv) > 1 else "/tmp/qszip/x/pulse/metrics/packets.csv.gz"
elev = lambda rho: np.degrees(np.arctan2(DZ, rho))

o = pd.read_csv(FN); H = pd.read_csv(HN); N = []
for rt, g in o.groupby("route"):
    g = g.sort_values("pose_id"); h = H[H.route == rt].set_index("pose_id").loc[g.pose_id]
    pn, _ = fgu.regime_pnlos(g.range_m.to_numpy(), g.log_fp_power.to_numpy(), MOD["power_baseline"])
    N.append(pd.DataFrame(dict(set="N", route=rt, e=g.s_fp.to_numpy() - h.h_s.to_numpy(), abs_s=g.abs_s_fp.to_numpy(), drms=g.delay_rms_ns.to_numpy(),
                               el=elev(np.hypot(g.x_eval - 10., g.y_eval - 0.).to_numpy()), use=pn <= 0.2)))
N = pd.concat(N, ignore_index=True)
r = pd.read_csv(FR); r = r[r.case.str.endswith("aB_m0") & (r.channel == "full")]
pnr, _ = fgu.regime_pnlos(r.range_m.to_numpy(), r.log_fp_power.to_numpy(), MOD["power_baseline"])
R = pd.DataFrame(dict(set="R", route=r.route.to_numpy(), pose_id=r.pose_id.to_numpy(), e=r.e_s.to_numpy(), abs_s=r.abs_s_fp.to_numpy(), drms=r.delay_rms_ns.to_numpy(),
                      el=elev(np.hypot(r.x_eval - 10., r.y_eval - 0.).to_numpy()), use=pnr <= 0.2))
of = pd.read_csv(FO)
O = pd.DataFrame(dict(set="O", route=of.route, e=of.e_s, abs_s=of.abs_s_fp, drms=of.delay_rms_ns, el=elev(of.rho.to_numpy()), use=of.los.astype(bool)))

tr = N[N.use]; X = lambda d: np.c_[np.ones(len(d)), 1 - d.abs_s, d.drms]
beta, *_ = np.linalg.lstsq(X(tr), np.log(tr.e ** 2 + 1e-6), rcond=None); qe = np.quantile(X(tr) @ beta, [1 / 3, 2 / 3]); ge = np.quantile(tr.el, [.25, .5, .75])
qb = lambda d: np.digitize(X(d) @ beta, qe); gb = lambda d: np.digitize(d.el, ge)
s2q = np.array([np.mean(tr.e[qb(tr) == b] ** 2) for b in range(3)]); s2g = np.array([np.mean(tr.e[gb(tr) == b] ** 2) for b in range(4)])
fq = np.array([np.mean(tr.e[qb(tr) == b] ** 2 / s2g[gb(tr)[qb(tr) == b]]) for b in range(3)])
MODELS = dict(G=lambda d: s2g[gb(d)], Q=lambda d: s2q[qb(d)], GQ=lambda d: s2g[gb(d)] * fq[qb(d)])


def check(d, name):
    out = dict(n=int(len(d)), rms_e=float(np.sqrt(np.mean(d.e ** 2))), auroc_score_abs_e_gt_005=float(roc_auc_score(np.abs(d.e) > .05, X(d) @ beta)) if (np.abs(d.e) > .05).any() else None,
               rms_by_Q=[float(np.sqrt(np.mean(d.e[qb(d) == b] ** 2))) if (qb(d) == b).any() else None for b in range(3)], n_by_Q=[int((qb(d) == b).sum()) for b in range(3)])
    for m, f in MODELS.items():
        v = f(d); z2 = d.e.to_numpy() ** 2 / v; q5 = pd.qcut(pd.Series(v).rank(method="first"), 5, labels=False).to_numpy()
        out[m] = dict(mean_z2=float(z2.mean()), z2_by_var_quintile=[float(z2[q5 == k].mean()) for k in range(5)],
                      z2_by_elev_bin=[float(z2[gb(d) == k].mean()) if (gb(d) == k).any() else None for k in range(4)],
                      z2_by_Q=[float(z2[qb(d) == k].mean()) if (qb(d) == k).any() else None for k in range(3)],
                      spearman_var_e2=float(spearmanr(v, d.e ** 2).correlation))
    return out


res = dict(train_N=check(tr, "N"), R_used=check(R[R.use], "R"), O_los=check(O[O.use], "O"), O_all=check(O, "Oall"))
for rt in ["R2", "R4", "R5"]: res[f"{rt}_used"] = check(R[R.use & (R.route == rt)], rt)
# trained PALO score on the same R packets and FG target
Z = pd.read_csv(ZIP); Z = Z[(Z.env == "Corridor") & (Z.detector == "native")]
P = json.load(open(ZIP.rsplit("/pulse/", 1)[0] + "/physical/score_parameters.json"))
Z["p"] = 1 / (1 + np.exp(-(P["intercept"] + P["coefficients"][0] * Z.abs_s_fp + P["coefficients"][1] * np.log1p(Z.pooled_rms_ns))))
m = R[R.use].merge(Z[["route", "pose_id", "p", "pooled_rms_ns", "e_s_mp"]], on=["route", "pose_id"], how="inner")
res["R_palo_trained_score_on_FG_target"] = dict(n=int(len(m)), auroc_abs_e_gt_005=float(roc_auc_score(np.abs(m.e) > .05, m.p)),
    auroc_proxy_same_rows=float(roc_auc_score(np.abs(m.e) > .05, X(m) @ beta)), spearman_p_e2=float(spearmanr(m.p, m.e ** 2).correlation),
    rms_e_by_palo_tier=[float(np.sqrt(np.mean(m.e[t] ** 2))) for t in (m.p < P["q25"], (m.p >= P["q25"]) & (m.p <= P["q75"]), m.p > P["q75"])],
    corr_FG_target_vs_full_minus_los=float(np.corrcoef(m.e, m.e_s_mp)[0, 1]), spearman_pooled_rms_vs_delay_rms=float(spearmanr(m.pooled_rms_ns, m.drms).correlation))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(note=__doc__, model=dict(beta=beta.tolist(), q_edges=qe.tolist(), elev_edges=ge.tolist(), sigma2_Q=s2q.tolist(), sigma2_G=s2g.tolist(), gq_factor=fq.tolist()), res=res,
           manifest=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0, sha256={p.split("/")[-1]: sha(p) for p in [__file__, FN, HN, FR, FO, ZIP]}))
with open(fo, "x") as fh: json.dump(out, fh, indent=1)
print(json.dumps(out["model"]))
for k, v in res.items():
    if "palo" in k: print(k, json.dumps({a: (round(b, 3) if isinstance(b, float) else [round(x, 3) for x in b] if isinstance(b, list) else b) for a, b in v.items()})); continue
    print(f"{k:8s} n {v['n']} rmsE {v['rms_e']:.3f} AUROC {v['auroc_score_abs_e_gt_005']:.3f} rms_by_Q {[round(x, 3) if x else None for x in v['rms_by_Q']]} n_by_Q {v['n_by_Q']}")
    for mname in MODELS: print(f"   {mname:3s} z2 {v[mname]['mean_z2']:.2f} byVarQ {[round(x, 2) for x in v[mname]['z2_by_var_quintile']]} byElev {[None if x is None else round(x, 2) for x in v[mname]['z2_by_elev_bin']]} rho {v[mname]['spearman_var_e2']:.2f}")
