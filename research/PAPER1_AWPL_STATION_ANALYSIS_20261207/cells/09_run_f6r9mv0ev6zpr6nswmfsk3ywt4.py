# cell 09 | run run_f6r9mv0ev6zpr6nswmfsk3ywt4 | status succeeded | admitted 2026-12-07T06:51:30.471Z
# 시뮬레이션을 좌우 거울상(ψ0 부호 반전)으로 두었을 때 측정과의 일치도 계산
# group: Fig. 3 측정 응답: station별 3-parameter fit, simulation 이동 겹치기
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd
T = pd.read_csv('Fig03_meas_station_fits.csv')
d = np.load('/home/claude/fig3/obs.npz'); sx, syaw = d['x'], d['yaw']; sxs = np.unique(sx); soff = sxs - 10.0
def fit3(psi_deg, s):
    p = np.radians(psi_deg); A = np.c_[np.ones_like(p), np.cos(2 * p), np.sin(2 * p)]; c, *_ = np.linalg.lstsq(A, s, rcond=None)
    return 0.5 * np.degrees(np.arctan2(c[2], c[1]))
w90 = lambda v: (np.asarray(v) + 90) % 180 - 90
res = {}
for name in ('H_LoS_tx1_s', 'H_full_tx1_s'):
    sh = np.array([w90(fit3(syaw[np.isclose(sx, xi)], d[name][np.isclose(sx, xi)])) for xi in sxs])
    for lab, pred in (('as recorded', np.interp(T.off, soff, sh)), ('y-mirror (psi0 -> -psi0)', -np.interp(T.off, soff, sh)), ('x-mirror', np.interp(-T.off, soff, sh))):
        dd = np.abs(T.psi0 - pred); c = T.off.abs() <= 1.5
        print(f"{name[:6]} | {lab:26s} corr {np.corrcoef(T.psi0, pred)[0,1]:+.2f} | median |diff| all {np.median(dd):.1f} deg, |off|<=1.5 m {np.median(dd[c]):.1f} deg, off<-1.5 m {np.median(dd[T.off < -1.5]):.1f} deg, off>1.5 m {np.median(dd[T.off > 1.5]):.1f} deg")
print("n stations:", len(T), "| within 1.5 m:", int((T.off.abs() <= 1.5).sum()), "| off<-1.5:", int((T.off < -1.5).sum()), "| off>1.5:", int((T.off > 1.5).sum()))

