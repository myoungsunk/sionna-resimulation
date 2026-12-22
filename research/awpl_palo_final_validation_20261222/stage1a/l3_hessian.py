"""L3: information of each scan-to-map fit (point-to-plane Hessian H = J^T J at the converged pose, 8 cm gate) on the Loop
evaluation window. sigma proxies = rms / sqrt(diag H) (no cross terms) and rms / sqrt(lambda_min) (weakest direction).
Rows are binned along the corridor axis (reference x) and compared with the L2/L3 differences from the baseline track."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
w = D.load('Loop')['win']; b = pd.read_csv('out/L1_odom.csv'); b = b[(b.t_mono_s >= w[0]) & (b.t_mono_s <= w[1])].reset_index(drop=True)
rms = np.maximum(b.rms_m, 0.005)
b['sx_cm'] = 100*rms/np.sqrt(b.Hxx); b['sy_cm'] = 100*rms/np.sqrt(b.Hyy); b['sth_deg'] = np.rad2deg(rms/np.sqrt(b.Htt)); b['sweak'] = rms/np.sqrt(np.maximum(b.Hmin, 1e-12))
for v in ('L2_cv', 'L2_hold', 'L3_dropend'):
    d = pd.read_csv(f'out/{v}.csv'); b[f'd_{v}_cm'] = 100*np.hypot(np.interp(b.t_mono_s, d.t_mono_s, d.x_m)-b.x_m, np.interp(b.t_mono_s, d.t_mono_s, d.y_m)-b.y_m)
    b[f'dyaw_{v}_deg'] = np.abs(np.rad2deg(D.wrap(np.interp(b.t_mono_s, d.t_mono_s, np.unwrap(d.yaw_rad))-np.unwrap(b.yaw_rad))))
b['xbin'] = (np.floor(b.x_m/0.5)*0.5).round(1)
q = lambda c: [round(float(np.percentile(b[c], p)), 4) for p in (50, 95, 99)]
summary = dict(scans=len(b), sx_cm_p50_95_99=q('sx_cm'), sy_cm=q('sy_cm'), sth_deg=q('sth_deg'), x_facing_p05=float(np.percentile(b.x_facing, 5)),
               inliers_p05=float(np.percentile(b.inliers, 5)), rms_mm_p50_95=[1000*float(np.percentile(b.rms_m, 50)), 1000*float(np.percentile(b.rms_m, 95))],
               corr_sx_vs_dcv=float(np.corrcoef(b.sx_cm, b.d_L2_cv_cm)[0, 1]), corr_sx_vs_ddropend=float(np.corrcoef(b.sx_cm, b.d_L3_dropend_cm)[0, 1]),
               corr_sth_vs_dyaw_hold=float(np.corrcoef(b.sth_deg, b.dyaw_L2_hold_deg)[0, 1]))
g = b.groupby('xbin').agg(n=('sx_cm', 'size'), sx_cm=('sx_cm', 'median'), sy_cm=('sy_cm', 'median'), sth_deg=('sth_deg', 'median'), x_facing=('x_facing', 'median'),
                          d_cv_cm=('d_L2_cv_cm', 'median'), d_dropend_cm=('d_L3_dropend_cm', 'median'), dyaw_hold_deg=('dyaw_L2_hold_deg', 'median')).reset_index()
g.to_csv('out/L3_hessian_by_x.csv', index=False); pd.Series(summary).to_json('out/L3_hessian_summary.json', indent=1)
print(summary); print(g.round(3).to_string())
