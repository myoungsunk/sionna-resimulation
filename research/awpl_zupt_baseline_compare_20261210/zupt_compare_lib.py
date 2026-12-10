"""ZUPT baseline vs dual-LP (SWB-C) EKF on the F6 corridor RT package.
Built on swbc_ekf_rss_verify.py (2026-12-10): same FP rule, SWB-C identification, zone R_ss/R_rr, EKF [x,y,psi,b_g].
Changes: vectorised RNG (process noise shared across arms -> paired), and stress knobs:
  zupt      ideal initial ZUPT: true gyro bias(0)=0 and known (P_bb ~ 0). Without: bias ~ N(0, 0.01 deg/s), unknown.
  zupt_T    periodic ZUPT stop every zupt_T s: bias pseudo-measurement, sigma = ARW/sqrt(5 s).
  psi0      initial heading error magnitude (deg), random sign per seed; P_psipsi(0)=psi0^2.
  rw        true gyro-bias random walk (deg/s/sqrt(s)); filter Q_bb matched.
  slip      wheel slip: with prob 0.05 per moving step the wheel over-reads distance by U(10,30) % (unmodelled).
  sf        gyro scale-factor error sd (fraction), per seed, unmodelled.
  qbb_floor process-noise floor on b_g (deg/s/sqrt(s)); lets a +Z filter re-estimate the bias.
"""
import numpy as np, pandas as pd
from pathlib import Path
C = 299792458.0
AX, AY, HZ = 5.3564, 0.0, 1.8
SIG_SP, SIG_RP, GATE = 0.12, 0.07, 10.83
SEEDS = list(range(10, 30)); S = len(SEEDS)
ROUTES = {"A1": "A1/REPEAT", "A2": "A2/REPEAT", "B": "B", "C": "C", "C2": "C2", "D": "D"}

def load(PK):
    PK = Path(PK)
    fq = np.load(PK / "frequencies_hz.npy"); NF = len(fq); NP = 4 * NF
    dt = 1 / (NP * (fq[1] - fq[0])); win = np.hanning(NF)
    def fp_obs(H):
        cir = np.fft.ifft(H[:, :, :, 0] * win[None, :, None], n=NP, axis=1)
        P = np.abs(cir) ** 2; A = np.sqrt(P[:, :, 0] + P[:, :, 1])
        idx = np.argmax(A >= 0.3 * A.max(1, keepdims=True), 1)
        PA, PB = P[np.arange(len(P)), idx, 0], P[np.arange(len(P)), idx, 1]
        return (PB - PA) / (PA + PB), idx * dt * C
    OBS = {}
    for key, fd in {"SWEEP": "CENTERLINE_STATION_SWEEP", **ROUTES}.items():
        s, rng_ = fp_obs(np.load(PK / fd / "H_full.npy"))
        R = pd.read_csv(PK / fd / "RF_MEASUREMENTS.csv")
        R["s_fp"], R["r_fp"] = s[R.pose_id.values], rng_[R.pose_id.values]; OBS[key] = R
    return OBS

def zidx(dx):
    a = np.abs(dx); return np.where(a < 0.8, 0, np.where(a < 2.0, 1, 2))
def wrap(a): return (a + np.pi) % (2 * np.pi) - np.pi

class Model:
    def __init__(self, OBS):
        SW = OBS["SWEEP"].copy(); SW = SW[SW.rf_usable == 1] if "rf_usable" in SW else SW
        SW["r_true"] = np.sqrt((SW.x_m - AX) ** 2 + (SW.y_m - AY) ** 2 + (HZ - SW.z_m) ** 2); SW["dx"] = SW.x_m - AX
        st = []
        for sid, g in SW.groupby("station_id"):
            p = np.deg2rad(g.yaw_deg.values); X = np.c_[np.ones(len(p)), np.cos(2 * p), np.sin(2 * p)]
            coef, *_ = np.linalg.lstsq(X, g.s_fp.values, rcond=None)
            st.append(dict(station_id=sid, dx=g.dx.mean(), n=len(g), c0=coef[0], a=coef[1], b=coef[2], rbias=(g.r_fp - g.r_true).mean()))
        ST = pd.DataFrame(st)
        ST = ST[(ST.n >= 12) & ~ST.station_id.str.contains("superseded")].sort_values("dx").reset_index(drop=True)
        ST["eta"] = np.hypot(ST.a, ST.b); self.ST = ST
        rows = []
        for i, r in ST.iterrows():
            T = ST.drop(i); g = SW[SW.station_id == r.station_id]; p = np.deg2rad(g.yaw_deg.values)
            pred = np.interp(g.dx, T.dx, T.c0) + np.interp(g.dx, T.dx, T.a) * np.cos(2 * p) + np.interp(g.dx, T.dx, T.b) * np.sin(2 * p)
            rows += list(zip(g.dx, g.s_fp - pred, (g.r_fp - g.r_true) - np.interp(g.dx, T.dx, T.rbias)))
        LO = pd.DataFrame(rows, columns=["dx", "e_s", "e_r"]); LO["zone"] = zidx(LO.dx)
        zs = LO.groupby("zone").e_s.apply(lambda v: np.sqrt(np.mean(v ** 2))).reindex([0, 1, 2]).values
        zr = LO.groupby("zone").e_r.apply(lambda v: np.sqrt(np.mean(v ** 2))).reindex([0, 1, 2]).values
        self.zs, self.zr = zs, zr
        self.RSS, self.RRR = zs ** 2 + SIG_SP ** 2, zr ** 2 + SIG_RP ** 2
        self.DXK = ST.dx.values; self.C0K, self.AK, self.BK, self.RBK = ST.c0.values, ST.a.values, ST.b.values, ST.rbias.values
        self.dC0, self.dA, self.dB = (np.gradient(v, self.DXK) for v in (self.C0K, self.AK, self.BK))
    def hs(self, x, psi):
        D = self.DXK; dx = np.clip(x - AX, D[0], D[-1]); c2, s2 = np.cos(2 * psi), np.sin(2 * psi)
        a, b = np.interp(dx, D, self.AK), np.interp(dx, D, self.BK)
        inr = (x - AX > D[0]) & (x - AX < D[-1])
        hx = np.interp(dx, D, self.dC0) + np.interp(dx, D, self.dA) * c2 + np.interp(dx, D, self.dB) * s2
        return np.interp(dx, D, self.C0K) + a * c2 + b * s2, np.where(inr, hx, 0.0), -2 * a * s2 + 2 * b * c2

def run_route(M, R, use_r, use_s, zupt, arw_deg=0.015, psi0=3.0, psi0_fixed=True, rw=0.0, slip=False, sf=0.0, zupt_T=0.0, pseed=0, qbb_floor=0.0):
    R = R.sort_values("sequence_index").reset_index(drop=True)
    gp = np.random.default_rng([pseed, 1]); gm = np.random.default_rng([pseed, 2])   # process (shared across arms) / measurement
    xt, yt, pt, tt = R.x_m.values, R.y_m.values, np.deg2rad(R.yaw_deg.values), R.time_s.values
    hz = HZ - R.z_m.values; ARW, BSIG, K = np.deg2rad(arw_deg), np.deg2rad(0.01), np.deg2rad(rw)
    b_unknown = gp.normal(0, BSIG, S); sgn = gp.choice([-1.0, 1.0], S); e_psi_g = gp.normal(0, 1, S)
    e_x, e_y = gp.normal(0, 0.1, S), gp.normal(0, 0.1, S); sfe = gp.normal(0, 1, S) * sf
    bt = np.zeros(S) if zupt else b_unknown.copy()
    X = np.zeros((S, 4)); X[:, 0] = xt[0] + e_x; X[:, 1] = yt[0] + e_y
    X[:, 2] = pt[0] + np.deg2rad(psi0) * (sgn if psi0_fixed else e_psi_g)
    P = np.zeros((S, 4, 4)); P[:, 0, 0] = P[:, 1, 1] = 0.01; P[:, 2, 2] = np.deg2rad(psi0) ** 2
    P[:, 3, 3] = np.deg2rad(1e-4) ** 2 if zupt else BSIG ** 2
    N = len(R); E = np.zeros((N, S, 3)); I4 = np.tile(np.eye(4), (S, 1, 1))
    def upd(X, P, Hr, nu, Rv, gate=True):
        PH = np.einsum("sij,sj->si", P, Hr); Sinn = np.einsum("si,si->s", Hr, PH) + Rv
        Kg = PH / Sinn[:, None]
        if gate: Kg[nu ** 2 / Sinn > GATE] = 0
        X = X + Kg * nu[:, None]; X[:, 2] = wrap(X[:, 2])
        IKH = I4 - np.einsum("si,sj->sij", Kg, Hr)
        return X, IKH @ P @ IKH.transpose(0, 2, 1) + np.einsum("si,sj->sij", Kg, Kg) * Rv[:, None, None]
    for k in range(N):
        if k > 0:
            dtk = max(tt[k] - tt[k - 1], 1e-3)
            pm = pt[k - 1] + wrap(pt[k] - pt[k - 1]) / 2
            ds = (xt[k] - xt[k - 1]) * np.cos(pm) + (yt[k] - yt[k - 1]) * np.sin(pm); dpsi = wrap(pt[k] - pt[k - 1])
            n_w, n_g, n_b, u_p, u_m = gp.normal(0, 0.01, S), gp.normal(0, 1, S), gp.normal(0, 1, S), gp.random(S), gp.uniform(0.1, 0.3, S)
            dsm = ds * (1 + n_w)
            if slip and abs(ds) > 1e-4: dsm = dsm * (1 + np.where(u_p < 0.05, u_m, 0.0))
            bt = bt + K * np.sqrt(dtk) * n_b
            dpm = dpsi * (1 + sfe) + bt * dtk + ARW * np.sqrt(dtk) * n_g
            dpe = dpm - X[:, 3] * dtk; psim = X[:, 2] + dpe / 2; c, s = np.cos(psim), np.sin(psim)
            X[:, 0] += dsm * c; X[:, 1] += dsm * s; X[:, 2] = wrap(X[:, 2] + dpe)
            F = I4.copy(); F[:, 0, 2] = -dsm * s; F[:, 1, 2] = dsm * c; F[:, 2, 3] = -dtk
            Q = np.zeros((S, 4, 4)); qs = (0.01 * ds) ** 2 + 1e-6
            Q[:, 0, 0] = qs * c * c + 1e-6; Q[:, 1, 1] = qs * s * s + 1e-6; Q[:, 0, 1] = Q[:, 1, 0] = qs * c * s
            Q[:, 2, 2] = ARW ** 2 * dtk; Q[:, 3, 3] = (K ** 2 + np.deg2rad(qbb_floor) ** 2 + 1e-12) * dtk
            P = F @ P @ F.transpose(0, 2, 1) + Q
            if zupt_T > 0 and int(tt[k] // zupt_T) > int(tt[k - 1] // zupt_T):
                sb = ARW / np.sqrt(5.0); Hr = np.zeros((S, 4)); Hr[:, 3] = 1
                X, P = upd(X, P, Hr, bt + gm.normal(0, sb, S) - X[:, 3], np.full(S, sb ** 2), gate=False)
        nr, ns = gm.normal(0, SIG_RP, S), gm.normal(0, SIG_SP, S)
        if use_r:
            Hr = np.zeros((S, 4)); dxe, dye = X[:, 0] - AX, X[:, 1] - AY; rh = np.sqrt(dxe ** 2 + dye ** 2 + hz[k] ** 2)
            hval = rh + np.interp(np.clip(dxe, M.DXK[0], M.DXK[-1]), M.DXK, M.RBK); Hr[:, 0], Hr[:, 1] = dxe / rh, dye / rh
            X, P = upd(X, P, Hr, R.r_fp.values[k] + nr - hval, M.RRR[zidx(dxe)])
        if use_s:
            Hr = np.zeros((S, 4)); hval, hx, hp = M.hs(X[:, 0], X[:, 2]); Hr[:, 0], Hr[:, 2] = hx, hp
            X, P = upd(X, P, Hr, R.s_fp.values[k] + ns - hval, M.RSS[zidx(X[:, 0] - AX)])
        E[k] = np.stack([X[:, 0] - xt[k], X[:, 1] - yt[k], wrap(X[:, 2] - pt[k])], 1)
    eh = np.rad2deg(E[:, :, 2]); exy = np.hypot(E[:, :, 0], E[:, :, 1]); h = N // 2
    return pd.DataFrame(dict(seed=SEEDS, head_rmse=np.sqrt((eh ** 2).mean(0)), head_rmse_late=np.sqrt((eh[h:] ** 2).mean(0)),
                             head_end=np.abs(eh[-1]), xy_rmse=np.sqrt((exy ** 2).mean(0)), xy_rmse_late=np.sqrt((exy[h:] ** 2).mean(0)),
                             mirror=((np.abs(eh) > 30).mean(0) > 0.10).astype(int)))
