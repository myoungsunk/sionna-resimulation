"""EKF with h_s completed from eq. (5) coefficients of the RT centre-line sweep (2026-12-10).

Usage:
    python swbc_eq5_ekf.py <F6_RF_PACKAGE_20261210 folder> <station_fits.csv> [out_dir]

station_fits.csv: AWPL_STATION_SWEEP_EQ5_20261209/data/station_fits.csv (rows source=sim; eq5_* and free_*).

Models for h_s (all eq. (4) form s = s0 + eta*cos 2(psi - psi0)):
  M4_cab : station-wise LS (c0, a, b) on the package FP s, interpolated in (c0, a, b)  [= published SWB-C]
  M5_eq5 : RT eq. (5) coefficients (eq5_s0, eq5_eta, eq5_psi0), interpolated in (s0, eta, psi0)
  M4_sp  : RT free eq. (4) fit (free_*), interpolated in (s0, eta, psi0)  [control for the interpolation form]
Each model's R_ss is its own leave-one-station-out residual on the package sweep, per |dx| zone, plus packet variance.
Range model, EKF, noise and seeds are the same as swbc_ekf_rss_verify.py.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PK = Path(sys.argv[1]); FITS = Path(sys.argv[2])
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).resolve().parent
OUT.mkdir(parents=True, exist_ok=True)
C = 299792458.0
AX, AY, HZ = 5.3564, 0.0, 1.8
SIG_SP, SIG_RP, GATE = 0.12, 0.07, 10.83
SEEDS = list(range(10, 30))
ROUTES = {"A1": "A1/REPEAT", "A2": "A2/REPEAT", "B": "B", "C": "C", "C2": "C2", "D": "D"}
CONDS = {"B0": 0.015, "L2_GYRO_ARW": 0.060}

fq = np.load(PK / "frequencies_hz.npy"); NF = len(fq); NP = 4 * NF
dt = 1 / (NP * (fq[1] - fq[0])); win = np.hanning(NF)


def fp_obs(H):
    cir = np.fft.ifft(H[:, :, :, 0] * win[None, :, None], n=NP, axis=1)
    P = np.abs(cir) ** 2
    A = np.sqrt(P[:, :, 0] + P[:, :, 1])
    idx = np.argmax(A >= 0.3 * A.max(1, keepdims=True), 1)
    PA, PB = P[np.arange(len(P)), idx, 0], P[np.arange(len(P)), idx, 1]
    return (PB - PA) / (PA + PB), idx * dt * C


OBS = {}
for key, fd in {"SWEEP": "CENTERLINE_STATION_SWEEP", **ROUTES}.items():
    s, r = fp_obs(np.load(PK / fd / "H_full.npy"))
    R = pd.read_csv(PK / fd / "RF_MEASUREMENTS.csv")
    R["s_fp"], R["r_fp"] = s[R.pose_id.values], r[R.pose_id.values]
    OBS[key] = R

SW = OBS["SWEEP"].copy()
SW = SW[SW.rf_usable == 1]
SW["dx"] = SW.x_m - AX
SW["r_true"] = np.sqrt(SW.dx ** 2 + (SW.y_m - AY) ** 2 + (HZ - SW.z_m) ** 2)


def zidx(dx):
    a = np.abs(dx)
    return np.where(a < 0.8, 0, np.where(a < 2.0, 1, 2))


# ---------- range model: identical to the published SWB-C run (24 stations by station_id) ----------
st = []
for sid, g in SW.groupby("station_id"):
    p = np.deg2rad(g.yaw_deg.values)
    X = np.c_[np.ones(len(p)), np.cos(2 * p), np.sin(2 * p)]
    coef, *_ = np.linalg.lstsq(X, g.s_fp.values, rcond=None)
    st.append(dict(station_id=sid, dx=g.dx.mean(), n=len(g), c0=coef[0], a=coef[1], b=coef[2],
                   rbias=(g.r_fp - g.r_true).mean()))
ST = pd.DataFrame(st)
ST = ST[(ST.n >= 12) & ~ST.station_id.str.contains("superseded")].sort_values("dx").reset_index(drop=True)
DXR, RBK = ST.dx.values, ST.rbias.values
er = []
for i, r in ST.iterrows():
    T = ST.drop(i); g = SW[SW.station_id == r.station_id]
    er += list(zip(g.dx, (g.r_fp - g.r_true) - np.interp(g.dx, T.dx, T.rbias)))
ER = pd.DataFrame(er, columns=["dx", "e"]); ER["z"] = zidx(ER.dx)
RRR_ZONE = ER.groupby("z").e.apply(lambda v: np.mean(v ** 2)).reindex([0, 1, 2]).values + SIG_RP ** 2


# ---------- s models ----------
class CabModel:
    """(c0, a, b) linear interpolation; published SWB-C."""
    def __init__(self, dx, c0, a, b):
        self.k = np.asarray(dx); self.c0, self.a, self.b = map(np.asarray, (c0, a, b))

    def _slope(self, v, dxq):
        i = np.clip(np.searchsorted(self.k, dxq) - 1, 0, len(self.k) - 2)
        return (v[i + 1] - v[i]) / (self.k[i + 1] - self.k[i])

    def __call__(self, x, psi):
        dx = np.clip(x - AX, self.k[0], self.k[-1]); inr = (x - AX > self.k[0]) & (x - AX < self.k[-1])
        c2, s2 = np.cos(2 * psi), np.sin(2 * psi)
        a, b = np.interp(dx, self.k, self.a), np.interp(dx, self.k, self.b)
        h = np.interp(dx, self.k, self.c0) + a * c2 + b * s2
        hx = self._slope(self.c0, dx) + self._slope(self.a, dx) * c2 + self._slope(self.b, dx) * s2
        return h, np.where(inr, hx, 0.0), -2 * a * s2 + 2 * b * c2


class SepModel(CabModel):
    """(s0, eta, psi0) linear interpolation, psi0 unwrapped on its 180-deg period."""
    def __init__(self, dx, s0, eta, psi0_deg):
        self.k = np.asarray(dx); self.s0, self.eta = np.asarray(s0), np.asarray(eta)
        self.p0 = np.unwrap(np.deg2rad(2 * np.asarray(psi0_deg))) / 2

    def __call__(self, x, psi):
        dx = np.clip(x - AX, self.k[0], self.k[-1]); inr = (x - AX > self.k[0]) & (x - AX < self.k[-1])
        eta, p0 = np.interp(dx, self.k, self.eta), np.interp(dx, self.k, self.p0)
        c, s = np.cos(2 * (psi - p0)), np.sin(2 * (psi - p0))
        h = np.interp(dx, self.k, self.s0) + eta * c
        hx = self._slope(self.s0, dx) + self._slope(self.eta, dx) * c + 2 * eta * s * self._slope(self.p0, dx)
        return h, np.where(inr, hx, 0.0), -2 * eta * s


FS = pd.read_csv(FITS)
FS = FS[FS.source == "sim"].sort_values("dx_m").reset_index(drop=True)


def make(name, tab):
    if name == "M4_cab":
        return CabModel(tab.dx, tab.c0, tab.a, tab.b)
    pre = "eq5_" if name == "M5_eq5" else "free_"
    return SepModel(tab.dx_m, tab[pre + "s0"], tab[pre + "eta"], tab[pre + "psi0_deg"])


def loso_rss(name):
    """Zone R_ss from leave-one-station-out residuals of the model on the package sweep s."""
    tab, key, col = (ST, "station_id", "station_id") if name == "M4_cab" else (FS, "station", "attempt")
    rows = []
    for i in range(len(tab)):
        m = make(name, tab.drop(i).reset_index(drop=True))
        g = SW[SW[col] == tab[key].iloc[i]]
        h, _, _ = m(g.x_m.values, np.deg2rad(g.yaw_deg.values))
        rows += list(zip(g.dx, g.s_fp - h))
    E = pd.DataFrame(rows, columns=["dx", "e"]); E["z"] = zidx(E.dx)
    rms = E.groupby("z").e.apply(lambda v: np.sqrt(np.mean(v ** 2))).reindex([0, 1, 2]).values
    full = make(name, tab)
    hf, _, _ = full(SW.x_m.values, np.deg2rad(SW.yaw_deg.values))
    return rms, np.sqrt(np.mean((SW.s_fp - hf) ** 2)), full


MODELS = {}
zrows = []
for name in ["M4_cab", "M5_eq5", "M4_sp"]:
    rms, insample, mdl = loso_rss(name)
    MODELS[name] = (mdl, rms ** 2 + SIG_SP ** 2)
    zrows.append(dict(model=name, loso_near=rms[0], loso_mid=rms[1], loso_far=rms[2], insample_rms=insample))
pd.DataFrame(zrows).round(5).to_csv(OUT / "EQ5_MODEL_ZONES.csv", index=False)


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def run_route(R, use_s, model, rss_zone, arw_deg):
    R = R.sort_values("sequence_index").reset_index(drop=True)
    S = len(SEEDS); rng = [np.random.default_rng(int(s)) for s in SEEDS]
    xt, yt, pt, tt = R.x_m.values, R.y_m.values, np.deg2rad(R.yaw_deg.values), R.time_s.values
    hz = HZ - R.z_m.values
    ARW, BSIG = np.deg2rad(arw_deg), np.deg2rad(0.01)
    bt = np.array([g.normal(0, BSIG) for g in rng])
    X = np.zeros((S, 4))
    X[:, 0] = xt[0] + np.array([g.normal(0, 0.1) for g in rng])
    X[:, 1] = yt[0] + np.array([g.normal(0, 0.1) for g in rng])
    X[:, 2] = pt[0] + np.array([g.normal(0, np.deg2rad(3)) for g in rng])
    P = np.zeros((S, 4, 4)); P[:, 0, 0] = P[:, 1, 1] = 0.01; P[:, 2, 2] = np.deg2rad(3) ** 2; P[:, 3, 3] = BSIG ** 2
    N = len(R); E = np.zeros((N, S, 3)); NE = np.zeros((N, S)); PPsi = np.zeros((N, S))
    nis = [[], [], []]
    ups = ["r"] + (["s"] if use_s == "rs" else []) if use_s != "s" else ["s"]
    for k in range(N):
        if k > 0:
            dtk = max(tt[k] - tt[k - 1], 1e-3)
            pm = pt[k - 1] + wrap(pt[k] - pt[k - 1]) / 2
            ds = (xt[k] - xt[k - 1]) * np.cos(pm) + (yt[k] - yt[k - 1]) * np.sin(pm)
            dpsi = wrap(pt[k] - pt[k - 1])
            dsm = ds * (1 + np.array([g.normal(0, 0.01) for g in rng]))
            dpm = dpsi + bt * dtk + np.array([g.normal(0, ARW * np.sqrt(dtk)) for g in rng])
            dpe = dpm - X[:, 3] * dtk; psim = X[:, 2] + dpe / 2
            c, s = np.cos(psim), np.sin(psim)
            X[:, 0] += dsm * c; X[:, 1] += dsm * s; X[:, 2] = wrap(X[:, 2] + dpe)
            F = np.tile(np.eye(4), (S, 1, 1)); F[:, 0, 2] = -dsm * s; F[:, 1, 2] = dsm * c; F[:, 2, 3] = -dtk
            Q = np.zeros((S, 4, 4)); qs = (0.01 * ds) ** 2 + 1e-6
            Q[:, 0, 0] = qs * c * c + 1e-6; Q[:, 1, 1] = qs * s * s + 1e-6; Q[:, 0, 1] = Q[:, 1, 0] = qs * c * s
            Q[:, 2, 2] = ARW ** 2 * dtk; Q[:, 3, 3] = 1e-12 * dtk
            P = F @ P @ F.transpose(0, 2, 1) + Q
        for u in ups:
            Hr = np.zeros((S, 4))
            if u == "r":
                zm = R.r_fp.values[k] + np.array([g.normal(0, SIG_RP) for g in rng])
                dxe, dye = X[:, 0] - AX, X[:, 1] - AY; rh = np.sqrt(dxe ** 2 + dye ** 2 + hz[k] ** 2); zi = zidx(dxe)
                hval = rh + np.interp(np.clip(dxe, DXR[0], DXR[-1]), DXR, RBK)
                Hr[:, 0], Hr[:, 1] = dxe / rh, dye / rh; Rv = RRR_ZONE[zi]
            else:
                zm = R.s_fp.values[k] + np.array([g.normal(0, SIG_SP) for g in rng])
                hval, hx, hp = model(X[:, 0], X[:, 2]); Hr[:, 0], Hr[:, 2] = hx, hp
                zi = zidx(X[:, 0] - AX); Rv = rss_zone[zi]
            nu = zm - hval
            PH = np.einsum("sij,sj->si", P, Hr); Sinn = np.einsum("si,si->s", Hr, PH) + Rv; nk = nu ** 2 / Sinn
            if u == "s":
                for zz in range(3):
                    nis[zz].extend(nk[zi == zz].tolist())
            K = PH / Sinn[:, None]; K[nk > GATE] = 0
            X = X + K * nu[:, None]; X[:, 2] = wrap(X[:, 2])
            IKH = np.tile(np.eye(4), (S, 1, 1)) - np.einsum("si,sj->sij", K, Hr)
            P = IKH @ P @ IKH.transpose(0, 2, 1) + np.einsum("si,sj->sij", K, K) * Rv[:, None, None]
        e = np.stack([X[:, 0] - xt[k], X[:, 1] - yt[k], wrap(X[:, 2] - pt[k])], 1); E[k] = e
        NE[k] = np.einsum("si,sij,sj->s", e, np.linalg.inv(P[:, :3, :3]), e); PPsi[k] = P[:, 2, 2]
    eh = np.rad2deg(E[:, :, 2]); exy = np.hypot(E[:, :, 0], E[:, :, 1])
    per = pd.DataFrame(dict(seed=SEEDS, head_rmse=np.sqrt((eh ** 2).mean(0)), xy_rmse=np.sqrt((exy ** 2).mean(0)),
                            nees3=NE.mean(0), pose95=(NE < 7.815).mean(0),
                            head95=((E[:, :, 2] ** 2 / PPsi) < 3.841).mean(0),
                            mirror=((np.abs(eh) > 30).mean(0) > 0.10).astype(int)))
    return per, [np.mean(v) if v else np.nan for v in nis]


per_all, nis_all = [], []
for cn, arw in CONDS.items():
    for rt in ROUTES:
        for name, (mdl, rss) in MODELS.items():
            for use, arm in [("rs", "H2"), ("s", "H2s")]:
                p, nz = run_route(OBS[rt], use, mdl, rss, arw)
                p["cond"], p["route"], p["model"], p["arm"] = cn, rt, name, arm; per_all.append(p)
                nis_all.append(dict(cond=cn, route=rt, model=name, arm=arm, nis_near=nz[0], nis_mid=nz[1], nis_far=nz[2]))
PER = pd.concat(per_all)
PER.to_csv(OUT / "EQ5_EKF_PERSEED.csv", index=False)
pd.DataFrame(nis_all).to_csv(OUT / "EQ5_EKF_NIS.csv", index=False)
T = PER.groupby(["cond", "route", "model", "arm"]).agg(
    head_deg=("head_rmse", "median"), xy_cm=("xy_rmse", lambda v: 100 * np.median(v)), nees3=("nees3", "median"),
    pose95=("pose95", "median"), head95=("head95", "median"), mirror_seeds=("mirror", "sum")).reset_index()
T.round(3).to_csv(OUT / "EQ5_EKF_SUMMARY.csv", index=False)

# paired per-seed comparison, M5_eq5 minus M4_cab (H2), bootstrap CI of the median heading difference
PER = pd.read_csv(OUT / "EQ5_EKF_PERSEED.csv")
q = PER[PER.arm == "H2"].pivot_table(index=["cond", "route", "seed"], columns="model",
                                     values=["head_rmse", "xy_rmse"]).reset_index()
rows = []
for (cn, rt), g in q.groupby(["cond", "route"]):
    dh = g[("head_rmse", "M5_eq5")] - g[("head_rmse", "M4_cab")]
    dxy = 100 * (g[("xy_rmse", "M5_eq5")] - g[("xy_rmse", "M4_cab")])
    rng = np.random.default_rng(0)
    bs = [np.median(rng.choice(dh.values, len(dh))) for _ in range(5000)]
    rows.append(dict(cond=cn, route=rt, d_head_med=np.median(dh), ci_lo=np.percentile(bs, 2.5),
                     ci_hi=np.percentile(bs, 97.5), d_xy_cm_med=np.median(dxy), eq5_better_seeds=int((dh < 0).sum())))
pd.DataFrame(rows).round(3).to_csv(OUT / "EQ5_VS_M4_PAIRED.csv", index=False)
print("written to", OUT)
