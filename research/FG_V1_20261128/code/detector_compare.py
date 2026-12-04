"""Does a different first-path detector remove the worst cases (late first path picked on the wrong port)?
Output results/DETECTOR_COMPARE.json (never overwritten).  usage: detector_compare.py INPUT_DIR

Inputs (public releases, sha256 checked against PALO zip fetch_inputs.py; not committed):
  corridor  INPUT_DIR/R{2,4,5}_B0_Full_10__online.npz  (Hrf = Full; TX0, 2 RX; 3,136 packets). clean_Hrf is NOT a direct-only
            channel (identical s to Hrf), so the corridor direct reference is the PALO corridor_labels.csv.gz (native detector on the
            direct-only RT: tap N_L, s N_L), used for every detector.
  office    INPUT_DIR/office/O0{1,2,3}_M0/CASES/O0*_O0_M0_FULL/{H_FULL, H_DIRECT_LOS, LOS_EXISTS}.npy (TX0; 811 packets, 575 with LOS)
CIR as the V1/PALO receiver: Hann on 257 bins, 1028-point IFFT, tap 0.499 ns. All detectors use the Full response only.
  native30  strongest port (whole-CIR peak), first tap >= 30 % of its peak            (current; == V1 fp_tap)
  native20  strongest port, 20 %
  B30       each port's own first 30 % crossing, the earlier                           (PALO 'B')
  joint30   summed power |A|^2+|B|^2, first tap >= 30 % of its peak amplitude (sqrt)  (port-agnostic)
  joint20   as joint30 at 20 %
  fb4       native30, but B30 when native30 - B30 >= 4 taps (fallback on port disagreement)
s at the chosen tap = (P_A - P_B)/(P_A + P_B); range moves with the tap (dt c per tap).
Reference per detector: the same detector on the direct-only channel (direct tap and s).  Late = tap_full - tap_direct >= 5
(>= 2.5 ns, ~0.75 m); early = tap_full - tap_direct <= -2.
FG target (corridor): e_s = s_det - h_FFD(truth) with h_FFD = s_native - e_s(label) from OBSERVATION_FEATURES_LABELS (aB_m0 Full);
  e_r likewise. Office: OFFICE_ROUTE_FEATURES (rows matched to H by native s, checked).
Noise check (RT has no noise, so lower thresholds look free): complex white noise added to the CIR at a peak-to-noise ratio of
  25 dB and 35 dB per packet (seed 7); reported as the noise-induced tap shift of the same detector (noisy - noiseless <= -2 taps:
  a noise sample crossed the threshold before the first path).
Corridor 'early' for the 20 % detectors is not evaluable (the direct reference is a 30 % detection on the direct-only RT).
"""
import sys, json, hashlib, datetime
import numpy as np, pandas as pd
from pathlib import Path
from common import I

D = Path(sys.argv[1]); CL = sys.argv[2] if len(sys.argv) > 2 else "/tmp/qszip/x/pulse/corridor_labels.csv.gz"; fo = Path(__file__).resolve().parent.parent / "results/DETECTOR_COMPARE.json"
NF, NT = 257, 1028; DF = 1.95e6; DT = 1 / (NT * DF); C0 = 299792458.0
G1 = I.rsplit("/INTEGRITY_DIAG_001", 1)[0]
FR = G1 + "/MOUNT45_VALIDATION_20261116/frozen_inputs/OFFICE_CORRIDOR_TRANSFER_FIX_20261026/6a69a36ad0f5_OBSERVATION_FEATURES_LABELS.csv.gz"
FO = I + "/dist_unc_m8/office_transfer/OFFICE_ROUTE_FEATURES.csv.gz"
DETS = ["native30", "native20", "B30", "joint30", "joint20", "fb4"]


def cir(H): return np.fft.ifft(H * np.hanning(NF)[None, :, None], n=NT, axis=1) * NF


def first(a, frac):                                   # a: n x T amplitude -> first tap >= frac * max
    return (a >= frac * a.max(axis=1, keepdims=True)).argmax(axis=1)


def detect(c):
    amp = np.abs(c); pw = amp ** 2; n = len(c); i = np.arange(n); port = amp.max(axis=1).argmax(axis=1)
    e30 = np.stack([first(amp[:, :, k], .3) for k in range(2)], 1); e20 = np.stack([first(amp[:, :, k], .2) for k in range(2)], 1)
    ja = np.sqrt(pw.sum(axis=2))
    t = dict(native30=e30[i, port], native20=e20[i, port], B30=e30.min(axis=1), joint30=first(ja, .3), joint20=first(ja, .2))
    t["fb4"] = np.where(t["native30"] - t["B30"] >= 4, t["B30"], t["native30"])
    s = {k: (pw[i, v, 0] - pw[i, v, 1]) / pw[i, v].sum(axis=1) for k, v in t.items()}
    return t, s


def add_noise(c, pnr_db, rng):
    pk = (np.abs(c) ** 2).max(axis=(1, 2)); sig = np.sqrt(pk * 10 ** (-pnr_db / 10) / 2)[:, None, None]
    return c + sig * (rng.standard_normal(c.shape) + 1j * rng.standard_normal(c.shape))


rows = []
lab = pd.read_csv(FR); lab = lab[lab.case.str.endswith("aB_m0") & (lab.channel == "full")]
for rt in ["R2", "R4", "R5"]:
    z = np.load(D / f"{rt}_B0_Full_10__online.npz"); full = cir(z["Hrf"]); pid = z["pose_id"]
    tf, sf = detect(full); L = lab[lab.route == rt].set_index("pose_id").loc[pid]
    cl = pd.read_csv(CL); cl = cl[cl.route == rt].set_index("pose_id").loc[pid]
    assert np.array_equal(tf["native30"], cl.N_F.to_numpy())
    tl = {k: cl.N_L.to_numpy() for k in DETS}; sl = {k: cl.s_N_L.to_numpy() for k in DETS}
    assert np.array_equal(tf["native30"], L.fp_tap.to_numpy()) and np.allclose(sf["native30"], L.s_fp.to_numpy(), atol=1e-12)
    hs = L.s_fp.to_numpy() - L.e_s.to_numpy(); hr = L.range_m.to_numpy() - L.e_r.to_numpy()
    noisy = {p: detect(add_noise(full, p, np.random.default_rng([7, int(rt[1:]), p])))[0] for p in (25, 35)}
    for k in DETS:
        rows.append(pd.DataFrame(dict(env="corridor", route=rt, det=k, dtap=tf[k] - tl[k], e_s=sf[k] - hs, e_mp=sf[k] - sl[k],
                                      e_r=(tf[k] - tf["native30"]) * DT * C0 + L.e_r.to_numpy(),
                                      dtap_n25=noisy[25][k] - tf[k], dtap_n35=noisy[35][k] - tf[k], los=True)))
of = pd.read_csv(FO)
for rt in ["O01", "O02", "O03"]:
    b = D / "office" / f"{rt}_M0/CASES/{rt}_O0_M0_FULL"; H = np.load(b / "H_FULL.npy")[:, :, :, 0]; HL = np.load(b / "H_DIRECT_LOS.npy")[:, :, :, 0]
    ok = np.load(b / "LOS_EXISTS.npy").ravel().astype(bool); tf, sf = detect(cir(H)); tl, sl = detect(cir(HL)); F = of[of.route == rt].reset_index(drop=True)
    assert len(F) == len(H) and np.allclose(sf["native30"], F.s_fp.to_numpy(), atol=1e-9), rt
    hs = F.s_fp.to_numpy() - F.e_s.to_numpy()
    noisy = {p: detect(add_noise(cir(H), p, np.random.default_rng([7, int(rt[1:]) + 10, p])))[0] for p in (25, 35)}
    for k in DETS:
        rows.append(pd.DataFrame(dict(env="office", route=rt, det=k, dtap=np.where(ok, tf[k] - tl[k], np.nan), e_s=sf[k] - hs, e_mp=np.where(ok, sf[k] - sl[k], np.nan),
                                      e_r=(tf[k] - tf["native30"]) * DT * C0 + F.e_r.to_numpy(),
                                      dtap_n25=noisy[25][k] - tf[k], dtap_n35=noisy[35][k] - tf[k], los=ok)))
A = pd.concat(rows, ignore_index=True)


def summ(d):
    e = d.e_s.to_numpy(); r = d.e_r.to_numpy()
    return dict(n=int(len(d)), late=int((d.dtap >= 5).sum()), early=int((d.dtap <= -2).sum()), er_gt_1m=int((r > 1).sum()),
                rms_e_s=float(np.sqrt(np.mean(e ** 2))), p99_abs_e_s=float(np.quantile(abs(e), .99)), max_abs_e_s=float(abs(e).max()), n_abs_e_s_gt_03=int((abs(e) > .3).sum()),
                rms_e_mp=float(np.sqrt(np.nanmean(d.e_mp ** 2))), rms_e_r=float(np.sqrt(np.mean(r ** 2))),
                early_noise_pnr25=int((d.dtap_n25 <= -2).sum()), early_noise_pnr35=int((d.dtap_n35 <= -2).sum()),
                late_noise_pnr25=int((d.dtap_n25 >= 5).sum()))
# per detector, the corridor packets that are late (>= 5 taps) under native30


res = {f"{env}|{sub}|{k}": summ(g[g.los] if sub == "los" else g) for (env, k), g in A.groupby(["env", "det"]) for sub in (["all"] if env == "corridor" else ["los", "all"])}
# packets that are late under native30: what each detector does with them
nat = A[A.det == "native30"].reset_index(drop=True); badidx = np.flatnonzero((nat.dtap >= 5).to_numpy() | (nat.e_r > 1).to_numpy())
worst = {k: dict(e_s=[float(x) for x in A[A.det == k].reset_index(drop=True).e_s.to_numpy()[badidx]],
                 dtap=[None if np.isnan(x) else int(x) for x in A[A.det == k].reset_index(drop=True).dtap.to_numpy()[badidx]]) for k in DETS}
worst["where"] = nat.loc[badidx, ["env", "route"]].to_dict("records")
ci = np.flatnonzero(((nat.env == "corridor") & (nat.dtap >= 5)).to_numpy())
corr_late = {k: [dict(route=A[A.det == k].reset_index(drop=True).route[j], dtap=int(A[A.det == k].reset_index(drop=True).dtap[j]),
                      e_s=round(float(A[A.det == k].reset_index(drop=True).e_s[j]), 3), e_r=round(float(A[A.det == k].reset_index(drop=True).e_r[j]), 3)) for j in ci] for k in DETS}
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(note=__doc__, res=res, native_worst_cases=worst, corridor_late_by_detector=corr_late,
           manifest=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), script_sha256=sha(__file__),
                         inputs={p.name: sha(p) for p in sorted(D.glob("*.npz")) + sorted(D.glob("O0*_M0.tar.gz"))}, labels_sha256=sha(FR), corridor_labels_sha256=sha(CL), office_features_sha256=sha(FO)))
with open(fo, "x") as fh: json.dump(out, fh, indent=1)
cols = ["n", "late", "early", "er_gt_1m", "n_abs_e_s_gt_03", "rms_e_s", "p99_abs_e_s", "max_abs_e_s", "rms_e_mp", "rms_e_r", "early_noise_pnr25", "early_noise_pnr35"]
print(pd.DataFrame(res).T[cols].round(4).to_string())
print("native30 worst cases:", len(badidx), "where", pd.DataFrame(worst["where"]).value_counts().to_dict())
for k in DETS: print(k, "corridor native-late packets:", [(x["route"], x["dtap"], x["e_s"], x["e_r"]) for x in corr_late[k]])
