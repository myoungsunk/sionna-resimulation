"""SWB-C -> EKF -> R_ss verification on the F6 corridor RT package (2026-12-10).

Usage:
    python swbc_ekf_rss_verify.py <F6_RF_PACKAGE_20261210 folder> [out_dir]

Steps
 1. First path from H (TX0 only): Hann window over 257 bins, 4x zero-padded IFFT,
    30 % amplitude leading edge on |c_A|^2+|c_B|^2. s = (P_B - P_A)/(P_A + P_B)
    (TX0 with A/B swapped; reproduces the packaged s_sim, RMSE ~0.01). Range = c * tau_edge.
 2. SWB-C from the centre-line sweep only: per station s = c0 + a cos2psi + b sin2psi,
    coefficients linearly interpolated along signed dx (y ignored). Leave-one-station-out
    residuals give R_ss and range bias mu_r per zone (|dx| <0.8, 0.8-2, >=2 m).
 3. EKF [x, y, psi, b_g], 20 seeds, wheel 1 %, gyro ARW 0.015 (B0) / 0.060 (L2_GYRO_ARW) deg/sqrt(s),
    gyro bias ~N(0, 0.01 deg/s), initial error 0.1 m / 3 deg, injected packet noise s 0.12 / range 0.07 m,
    scalar NIS gate 10.83.
    Arms: H0 DR, H1 +range, H2s +s only, H2 +range+s (zone R_ss), H2c (pooled R_ss), H2p (packet-noise R_ss only).
 4. Diagnostics: R_ss inflation kappa 5/20, range variance x20.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PK = Path(sys.argv[1])
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent
OUT.mkdir(parents=True, exist_ok=True)
C = 299792458.0
AX, AY, HZ = 5.3564, 0.0, 1.8                       # anchor, from truth ranges
SIG_SP, SIG_RP, GATE = 0.12, 0.07, 10.83
SEEDS = list(range(10, 30))
ROUTES = {"A1": "A1/REPEAT", "A2": "A2/REPEAT", "B": "B", "C": "C", "C2": "C2", "D": "D"}
ARMS = ["H0", "H1", "H2s", "H2", "H2c", "H2p"]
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
    s, rng_ = fp_obs(np.load(PK / fd / "H_full.npy"))
    R = pd.read_csv(PK / fd / "RF_MEASUREMENTS.csv")
    R["s_fp"], R["r_fp"] = s[R.pose_id.values], rng_[R.pose_id.values]
    OBS[key] = R

# ---------- SWB-C identification (centre line only) ----------
SW = OBS["SWEEP"].copy()
SW = SW[SW.rf_usable == 1]
SW["r_true"] = np.sqrt((SW.x_m - AX) ** 2 + (SW.y_m - AY) ** 2 + (HZ - SW.z_m) ** 2)
SW["dx"] = SW.x_m - AX
st = []
for sid, g in SW.groupby("station_id"):
    p = np.deg2rad(g.yaw_deg.values)
    X = np.c_[np.ones(len(p)), np.cos(2 * p), np.sin(2 * p)]
    coef, *_ = np.linalg.lstsq(X, g.s_fp.values, rcond=None)
    st.append(dict(station_id=sid, dx=g.dx.mean(), n=len(g), c0=coef[0], a=coef[1], b=coef[2],
                   rbias=(g.r_fp - g.r_true).mean()))
ST = pd.DataFrame(st)
ST = ST[(ST.n >= 12) & ~ST.station_id.str.contains("superseded")].sort_values("dx").reset_index(drop=True)
ST["eta"] = np.hypot(ST.a, ST.b); ST["psi0_deg"] = np.rad2deg(np.arctan2(ST.b, ST.a)) / 2


def zidx(dx):
    a = np.abs(dx)
    return np.where(a < 0.8, 0, np.where(a < 2.0, 1, 2))


rows = []
for i, r in ST.iterrows():
    T = ST.drop(i); g = SW[SW.station_id == r.station_id]; p = np.deg2rad(g.yaw_deg.values)
    pred = (np.interp(g.dx, T.dx, T.c0) + np.interp(g.dx, T.dx, T.a) * np.cos(2 * p)
            + np.interp(g.dx, T.dx, T.b) * np.sin(2 * p))
    rb = np.interp(g.dx, T.dx, T.rbias)
    rows += list(zip(g.dx, g.s_fp - pred, (g.r_fp - g.r_true) - rb))
LO = pd.DataFrame(rows, columns=["dx", "e_s", "e_r"]); LO["zone"] = zidx(LO.dx)
zs = LO.groupby("zone").e_s.apply(lambda v: np.sqrt(np.mean(v ** 2))).reindex([0, 1, 2]).values
zr = LO.groupby("zone").e_r.apply(lambda v: np.sqrt(np.mean(v ** 2))).reindex([0, 1, 2]).values
RSS_ZONE = zs ** 2 + SIG_SP ** 2
RSS_POOL = np.mean(LO.e_s ** 2) + SIG_SP ** 2
RRR_ZONE = zr ** 2 + SIG_RP ** 2
ST.round(5).to_csv(OUT / "SWBC_STATION_MODEL.csv", index=False)
pd.DataFrame(dict(zone=["near", "mid", "far"], loso_s_rms=zs, loso_r_rms=zr, R_ss=RSS_ZONE, R_rr=RRR_ZONE)
             ).round(6).to_csv(OUT / "SWBC_ZONE_TABLE.csv", index=False)

DXK = ST.dx.values; C0K, AK, BK, RBK = ST.c0.values, ST.a.values, ST.b.values, ST.rbias.values
dC0, dA, dB = (np.gradient(v, DXK) for v in (C0K, AK, BK))


def hs(x, psi):
    dx = np.clip(x - AX, DXK[0], DXK[-1])
    c2, s2 = np.cos(2 * psi), np.sin(2 * psi)
    a, b = np.interp(dx, DXK, AK), np.interp(dx, DXK, BK)
    inr = (x - AX > DXK[0]) & (x - AX < DXK[-1])
    hx = np.interp(dx, DXK, dC0) + np.interp(dx, DXK, dA) * c2 + np.interp(dx, DXK, dB) * s2
    return np.interp(dx, DXK, C0K) + a * c2 + b * s2, np.where(inr, hx, 0.0), -2 * a * s2 + 2 * b * c2


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def run_route(R, arm, arw_deg, rss_zone, rrr_zone):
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
    nis = {0: [[], [], []], 1: [[], [], []]}
    info = np.zeros((2, 3))
    ups = (["r"] if arm in ("H1", "H2", "H2c", "H2p") else []) + (["s"] if arm in ("H2", "H2c", "H2p", "H2s") else [])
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
                hval = rh + np.interp(np.clip(dxe, DXK[0], DXK[-1]), DXK, RBK)
                Hr[:, 0], Hr[:, 1] = dxe / rh, dye / rh; Rv = rrr_zone[zi]; j = 0
            else:
                zm = R.s_fp.values[k] + np.array([g.normal(0, SIG_SP) for g in rng])
                hval, hx, hp = hs(X[:, 0], X[:, 2]); Hr[:, 0], Hr[:, 2] = hx, hp; zi = zidx(X[:, 0] - AX)
                Rv = {"H2": rss_zone[zi], "H2s": rss_zone[zi], "H2c": np.full(S, RSS_POOL),
                      "H2p": np.full(S, SIG_SP ** 2)}[arm]; j = 1
            nu = zm - hval
            PH = np.einsum("sij,sj->si", P, Hr); Sinn = np.einsum("si,si->s", Hr, PH) + Rv; nis_k = nu ** 2 / Sinn
            ok = nis_k <= GATE
            for zz in range(3):
                nis[j][zz].extend(nis_k[zi == zz].tolist())
            K = PH / Sinn[:, None]; K[~ok] = 0
            P0 = P[:, 2, 2].copy()
            X = X + K * nu[:, None]; X[:, 2] = wrap(X[:, 2])
            IKH = np.tile(np.eye(4), (S, 1, 1)) - np.einsum("si,sj->sij", K, Hr)
            P = IKH @ P @ IKH.transpose(0, 2, 1) + np.einsum("si,sj->sij", K, K) * Rv[:, None, None]
            gain = 1 / P[:, 2, 2] - 1 / P0
            for zz in range(3):
                info[j, zz] += gain[zi == zz].sum() / S
        e = np.stack([X[:, 0] - xt[k], X[:, 1] - yt[k], wrap(X[:, 2] - pt[k])], 1); E[k] = e
        NE[k] = np.einsum("si,sij,sj->s", e, np.linalg.inv(P[:, :3, :3]), e); PPsi[k] = P[:, 2, 2]
    eh = np.rad2deg(E[:, :, 2]); exy = np.hypot(E[:, :, 0], E[:, :, 1])
    per = pd.DataFrame(dict(seed=SEEDS, head_rmse=np.sqrt((eh ** 2).mean(0)), xy_rmse=np.sqrt((exy ** 2).mean(0)),
                            nees3=NE.mean(0), pose95=(NE < 7.815).mean(0),
                            head95=((E[:, :, 2] ** 2 / PPsi) < 3.841).mean(0),
                            mirror=((np.abs(eh) > 30).mean(0) > 0.10).astype(int)))
    ex = {f"nis_{'r' if j == 0 else 's'}_{z}": (np.mean(nis[j][i]) if nis[j][i] else np.nan)
          for j in (0, 1) for i, z in enumerate(["near", "mid", "far"])}
    ex.update({f"info_{'r' if j == 0 else 's'}_{z}": info[j, i] for j in (0, 1) for i, z in enumerate(["near", "mid", "far"])})
    return per, ex


per_all, ex_all = [], []
for cn, arw in CONDS.items():
    for rt in ROUTES:
        for arm in ARMS:
            p, e = run_route(OBS[rt], arm, arw, RSS_ZONE, RRR_ZONE)
            p["cond"], p["route"], p["arm"] = cn, rt, arm; per_all.append(p)
            ex_all.append(dict(cond=cn, route=rt, arm=arm, **e))
pd.concat(per_all).to_csv(OUT / "SWBC_EKF_PERSEED.csv", index=False)
pd.DataFrame(ex_all).to_csv(OUT / "SWBC_EKF_NIS_INFO.csv", index=False)

diag = []
for tag, rss, rrr in [("kappa5", (RSS_ZONE - SIG_SP ** 2) * 5 + SIG_SP ** 2, RRR_ZONE),
                      ("kappa20", (RSS_ZONE - SIG_SP ** 2) * 20 + SIG_SP ** 2, RRR_ZONE),
                      ("Rrr_x20", RSS_ZONE, RRR_ZONE * 20)]:
    for rt in ROUTES:
        p, _ = run_route(OBS[rt], "H2", CONDS["B0"], rss, rrr); p["variant"], p["route"] = tag, rt; diag.append(p)
pd.concat(diag).to_csv(OUT / "SWBC_EKF_DIAG_PERSEED.csv", index=False)

T = pd.concat(per_all).groupby(["cond", "route", "arm"]).agg(
    head_deg=("head_rmse", "median"), xy_cm=("xy_rmse", lambda v: 100 * np.median(v)), nees3=("nees3", "median"),
    pose95=("pose95", "median"), head95=("head95", "median"), mirror_seeds=("mirror", "sum")).reset_index()
T.round(3).to_csv(OUT / "SWBC_EKF_SUMMARY.csv", index=False)
print("written to", OUT)
