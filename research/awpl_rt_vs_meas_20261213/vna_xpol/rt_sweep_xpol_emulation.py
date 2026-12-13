"""RT centre-line station sweep with the measured complex cross-pol leakage, compared with the measured station sweep.
usage: python rt_sweep_xpol_emulation.py <F6_RF_PACKAGE_20261210 dir> <station_model.csv of the measurement branch> <vna_xpol_leakage.csv> <out dir>
First-path read-out as in the RT package rule (Hanning, 4x zero-pad IFFT, first tap >= 30 % of max, s=(P_B-P_A)/(P_A+P_B)).
anchor placement: TX' = TX0 + ex*TX1.  tag placement: A' = A + ex*B, B' = B + ec*A (B is the co port for TX0).
anchor port p20: ex=b, ec=a; p21: ex=a, ec=b. The sign of (ex, ec) depends on the port polarity convention, so both are run."""
import sys, os, numpy as np, pandas as pd
from pathlib import Path
SWPKG, MODEL, LEAK, OUT = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]; os.makedirs(OUT, exist_ok=True)
REAR0 = 2.0476936631970295; AXR = 5.3564
fq = np.load(SWPKG / "frequencies_hz.npy"); NF = len(fq); NP = 4 * NF; win = np.hanning(NF)
def fp_s(HA, HB):
    PA, PB = (np.abs(np.fft.ifft(h * win, n=NP, axis=1)) ** 2 for h in (HA, HB)); A = np.sqrt(PA + PB)
    idx = np.argmax(A >= 0.3 * A.max(1, keepdims=True), 1); i = np.arange(len(A)); return (PB[i, idx] - PA[i, idx]) / (PA[i, idx] + PB[i, idx])
H = np.load(SWPKG / "CENTERLINE_STATION_SWEEP" / "H_full.npy"); SW0 = pd.read_csv(SWPKG / "CENTERLINE_STATION_SWEEP" / "RF_MEASUREMENTS.csv")
def emu(place, ex, ec):
    A0, B0, A1, B1 = H[:, :, 0, 0], H[:, :, 1, 0], H[:, :, 0, 1], H[:, :, 1, 1]
    return {"none": (A0, B0), "anchor": (A0 + ex * A1, B0 + ex * B1), "tag": (A0 + ex * B0, B0 + ec * A0)}[place]
def stations(place, ex, ec):
    s = fp_s(*emu(place, ex, ec)); SW = SW0.copy(); SW["s_fp"] = s[SW.pose_id.values]; SW = SW[SW.rf_usable == 1]; SW["dx"] = SW.x_m - AXR; out = []
    for sid, g in SW.groupby("station_id"):
        if len(g) < 12 or "superseded" in sid: continue
        p = np.deg2rad(g.yaw_deg.values); c = np.linalg.lstsq(np.c_[np.ones(len(p)), np.cos(2 * p), np.sin(2 * p)], g.s_fp.values, rcond=None)[0]
        out.append(dict(dx=g.dx.mean(), c0=c[0], a=c[1], b=c[2]))
    return pd.DataFrame(out).sort_values("dx").reset_index(drop=True)
M = pd.read_csv(MODEL).sort_values("dx").reset_index(drop=True); M["eta"] = np.hypot(M.a, M.b); M["psi0"] = np.degrees(0.5 * np.arctan2(M.b, M.a))
def cmp(T):
    k = (M.dx.abs() < 2.0) & (M.dx >= T.dx.min()) & (M.dx <= T.dx.max()); c2, s2 = np.interp(M.dx[k], T.dx, T.a), np.interp(M.dx[k], T.dx, T.b)
    d = (M.psi0[k].values - np.degrees(0.5 * np.arctan2(s2, c2)) + 90) % 180 - 90; kn = (M.dx[k].abs() < 0.8).values; e = np.hypot(c2, s2)
    return dict(n_station=int(k.sum()), psi0_bias_deg=d.mean(), psi0_rms_deg=np.sqrt(np.mean(d ** 2)), psi0_bias_near_deg=d[kn].mean(), eta_rt_near=e[kn].mean(), eta_rt_mid=e[~kn].mean(),
                eta_meas_near=M.eta[k].values[kn].mean(), eta_meas_mid=M.eta[k].values[~kn].mean())
rows = [dict(case="RT as is", **cmp(stations("none", 0, 0)))]
for _, q in pd.read_csv(LEAK).iterrows():
    a, b = q.a_re + 1j * q.a_im, q.b_re + 1j * q.b_im
    for port, (ex, ec) in {"p20": (b, a), "p21": (a, b)}.items():
        for place in ("anchor", "tag"):
            for sg in (1, -1): rows.append(dict(case=f"d{int(q.d_mm)} {port} {place} sign{'+' if sg > 0 else '-'}", **cmp(stations(place, sg * ex, sg * ec))))
D = pd.DataFrame(rows); D.round(4).to_csv(OUT + "/rt_sweep_xpol_emulation.csv", index=False); print(D.round(3).to_string())
