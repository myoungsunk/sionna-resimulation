# cell 07 | run run_7km57eesqjvphdp3cb1zyxfh5y | status failed | admitted 2026-12-07T06:37:31.350Z
# 측정 station sweep으로 식 (4)의 π-주기성, 우함수성, 고조파 구성, 감도 예측을 직접 검정
# group: Fig. 3 측정 응답: station별 3-parameter fit, simulation 이동 겹치기
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
fz = pd.read_csv(U + 'yaw_curves_fused.csv'); xmap = pd.read_csv(U + 'power_extremes.csv').query("metric=='fp'").set_index('station_id').x0_m
def s_of(d): r = 10 ** (np.asarray(d, float) / 10); return (r - 1) / (r + 1)
rows = []
for sid, g in fz[fz.metric == 'fp'].groupby('station_id'):
    g = g.sort_values('grid_deg'); ok = (g.flag_D == 'FIT') & g.D.notna()
    if ok.sum() < 36: continue                      # full 36-angle curves only, so harmonics are orthogonal
    psi = np.radians(g.grid_deg.values); s = s_of(g.D.values)
    c = np.fft.rfft(s) / len(s); amp = 2 * np.abs(c); amp[0] = abs(c[0])
    psi0 = -0.5 * np.angle(c[2]); eta = amp[2]
    half = np.sqrt(np.mean((s[:18] - s[18:]) ** 2))                      # s(psi) vs s(psi+180)
    refl = np.interp((2 * np.degrees(psi0) - g.grid_deg.values) % 360, np.r_[g.grid_deg.values, 360], np.r_[s, s[0]])
    even = np.sqrt(np.mean((s - refl) ** 2))                              # s(psi0+D) vs s(psi0-D)
    ds = (np.roll(s, -1) - np.roll(s, 1)) / np.radians(20); pred = -2 * eta * np.sin(2 * (psi - psi0))
    rows.append(dict(station=sid, x=xmap[sid], s0=c[0].real, a1=amp[1], a2=amp[2], a3=amp[3], a4=amp[4], odd_power=np.sum(amp[1::2] ** 2) / np.sum(amp[1:] ** 2),
                     frac2=amp[2] ** 2 / np.sum(amp[1:] ** 2), rms_pi=half, rms_even=even, slope_r=np.corrcoef(ds, pred)[0, 1], slope_gain=np.polyfit(pred, ds, 1)[0]))
H = pd.DataFrame(rows).sort_values('x'); H['off'] = H.x - 5.4
pd.set_option('display.width', 220)
print(H[['station', 'off', 's0', 'a1', 'a2', 'a3', 'a4', 'frac2', 'odd_power', 'rms_pi', 'rms_even', 'slope_r', 'slope_gain']].round(3).to_string(index=False))
c = H[H.off.abs() <= 1.5]; f_ = H[H.off.abs() > 1.5]
for name, d in (('|offset|<=1.5 m', c), ('|offset|>1.5 m', f_), ('all', H)):
    print(f"{name}: n={len(d)} | 2psi power share median {d.frac2.median():.2f} (min {d.frac2.min():.2f}) | odd-harmonic share median {d.odd_power.median():.3f} | "
          f"rms[s(psi)-s(psi+180)] median {d.rms_pi.median():.3f} | rms evenness median {d.rms_even.median():.3f} | a4/a2 median {(d.a4/d.a2).median():.2f} | slope corr median {d.slope_r.median():.2f}, gain median {d.slope_gain.median():.2f}")
# repeatability of s between attempts (per-attempt spread of A-B in dB at the FIT grid angles with >=2 attempts) and level offsets
m = fz[(fz.metric == 'fp') & (fz.flag_D == 'FIT') & (fz.attempts_D >= 2)]
print("grid values with >=2 attempts:", len(m), "| A-B spread between attempts: median %.2f dB, 90th pct %.2f dB" % (m.spread_D_db.median(), m.spread_D_db.quantile(0.9)))
print("same rows, A spread: median %.2f dB ; B spread: median %.2f dB" % (m.spread_A_db.median(), m.spread_B_db.median()))
lo = pd.read_csv(U + 'run_level_offsets.csv'); print(list(lo.columns)); 
gcol = [k for k in lo.columns if k.lower() in ('g_db', 'g', 'level_offset_db', 'offset_db')]
print(lo.head(3).to_string()); 

