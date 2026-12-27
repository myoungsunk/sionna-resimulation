"""Why does the P6 FFD comparison (new FFD better) disagree with run1 (new FFD worse) on the same runs B and C2?
Join the two per-transaction tables on run+txn and compare measured s, predictions and positions."""
import pandas as pd, numpy as np, sys
p = pd.read_csv(sys.argv[1] + '/paired_transactions.csv'); r = pd.read_csv('ffd2/run1/out/resid_slots.csv.gz')
rm = lambda x: np.sqrt(np.nanmean(x**2)); c = lambda a, b: np.corrcoef(a, b)[0, 1]
for run, route in (('B', 'B'), ('C2', 'Zigzag')):
    a = p[p.run == run]; b = r[(r.route == route) & r.both.astype(bool)]; m = a.merge(b, on='txn', suffixes=('_p', '_r'))
    print(f'\n{run}: P6 n={len(a)} run1 n={len(b)} joined={len(m)}  dt max={abs(m.t_p-m.t_r).max():.3f}')
    print('  position: x_p-x_r mean %.4f sd %.4f | y diff mean %.4f | dx_p-dx_r mean %.4f' % ((m.x_p-m.x_r).mean(), (m.x_p-m.x_r).std(), (m.y_p-m.y_r).mean(), (m.dx_p-m.dx_r).mean()))
    print('  measured s: corr(s6,s_meas)=%.4f  rms diff=%.4f  corr(s6,-s_meas)=%.4f' % (c(m.s6, m.s_meas), rm(m.s6-m.s_meas), c(m.s6, -m.s_meas)))
    for k in ('old', 'new'):
        print(f'  {k}: corr(run1 s, P6 direct s3)={c(m["s_"+k], m["s3_"+k]):.3f}  corr(run1 s, P6 multipath s5)={c(m["s_"+k], m["s5_"+k]):.3f}  rms(run1 - P6 s5)={rm(m["s_"+k]-m["s5_"+k]):.3f}'
              f' | RMSE vs own measured: run1 {rm(m["e_"+k]):.4f}  P6 direct {rm(m.s6-m["s3_"+k]):.4f}  P6 multipath {rm(m.s6-m["s5_"+k]):.4f}')
    print('  cross: run1 prediction vs P6 measured: old %.4f new %.4f | P6 multipath prediction vs run1 measured: old %.4f new %.4f' % (rm(m.s6-m.s_old), rm(m.s6-m.s_new), rm(m.s_meas-m.s5_old), rm(m.s_meas-m.s5_new)))
    print(m[['txn', 'x_p', 'x_r', 'dx_p', 'dx_r', 's6', 's_meas', 's3_old', 's5_old', 's_old', 's3_new', 's5_new', 's_new']].iloc[::max(1, len(m)//6)].round(3).to_string(index=False))
