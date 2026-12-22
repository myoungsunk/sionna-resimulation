"""Compare C2 reference variants with the paper reference (base) and rerun Table I (Zigzag) on each."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
Z = D.load('Zigzag'); w = Z['win']; B = pd.read_csv('base/truth_C2.csv'); rows = []
for v in ('base', 'laserx087', 'laseryaw', 'nocurtain', 'dropend', 'hold'):
    T = pd.read_csv(f'{v}/truth_C2.csv'); k = (B.t >= w[0]) & (B.t <= w[1])
    x, y, yw = (np.interp(B.t[k], T.t, T[c]) for c in ('x', 'y', 'yaw'))
    dp = 100*np.hypot(x-B.x[k], y-B.y[k]); dw = np.rad2deg(D.wrap(yw-B.yaw[k]))
    ref = pd.DataFrame(dict(t=T.t, x=T.x, y=T.y, yaw=T.yaw)); r = dict(variant=v, dpos_rms_cm=float(np.sqrt(np.mean(dp**2))), dpos_max_cm=float(dp.max()),
        dyaw_rms_deg=float(np.sqrt(np.mean(dw**2))), dyaw_p95_deg=float(np.percentile(np.abs(dw), 95)), dyaw_max_deg=float(np.abs(dw).max()), dyaw_mean_deg=float(dw.mean()))
    for a in ('H0', 'H1', 'H2'):
        per, *_ = D.run('Zigzag', a, Tr=ref); r[f'{a}_head'], r[f'{a}_pos'] = D.table(per)
    rows.append(r); print(r, flush=True)
pd.DataFrame(rows).to_csv('L3_zigzag_variants.csv', index=False)
