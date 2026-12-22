"""Compare replica trajectories (L1 baseline, L2 init variants, L3 map/extrinsic variants) on the Table I evaluation window;
then rescore stored C6 estimates against each (fixed rescore) and rerun the unchanged filter (full rerun)."""
import sys, glob, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
L = D.load('Loop'); w = L['win']; ref0 = pd.read_csv('/home/user/work/r30x/b_loop3_no_curtain.csv')
base = pd.read_csv('out/L1_odom.csv')
def on(df, t): return np.interp(t, df.t_mono_s, df.x_m), np.interp(t, df.t_mono_s, df.y_m), np.interp(t, df.t_mono_s, np.unwrap(df.yaw_rad))
tt = base.t_mono_s[(base.t_mono_s >= w[0]) & (base.t_mono_s <= w[1])].values
bx, by, bw = on(base, tt); rows = []
def rescore(ref):
    r = {}
    for a in ('H0', 'H1', 'H2'):
        s = np.load(f'{D.C6}/results/series/kr716_Loop_{a}.npz'); t, h = s['t'], s['h']; old = np.interp(t, L['Tr'].t, L['Tr'].yaw)
        e = np.rad2deg(D.wrap(np.deg2rad(h) + old[:, None] - np.interp(t, ref.t, ref.yaw)[:, None])); r[a] = float(np.median(np.sqrt((e**2).mean(0))))
    return r
for f in sorted(glob.glob('out/L[123]_*.csv')):
    if 'perturb' in f or f.endswith('_basin.csv') or 'dropleft' in f: continue
    df = pd.read_csv(f)
    if 't_mono_s' not in df: continue
    x, y, w_ = on(df, tt); dp = 100*np.hypot(x-bx, y-by); dw = np.rad2deg(D.wrap(w_-bw))
    win = df[(df.t_mono_s >= w[0]) & (df.t_mono_s <= w[1])]
    fail = (win.fit_accepted == 0).values; runs = np.diff(np.r_[0, fail.astype(int), 0]); starts = np.where(runs == 1)[0]; ends = np.where(runs == -1)[0]
    longest = float((win.t_mono_s.values[ends-1] - win.t_mono_s.values[starts]).max()) if len(starts) else 0.0
    ref = pd.DataFrame(dict(t=df.t_mono_s, x=df.x_m, y=df.y_m, yaw=np.unwrap(df.yaw_rad)))
    rs = rescore(ref); rr = {}
    for a in ('H0', 'H1', 'H2'):
        per, *_ = D.run('Loop', a, Tr=ref); rr[a] = D.table(per)
    row = dict(variant=f.split('/')[-1][:-4], dpos_rms_cm=float(np.sqrt(np.mean(dp**2))), dpos_p95_cm=float(np.percentile(dp, 95)), dpos_max_cm=float(dp.max()),
               dyaw_rms_deg=float(np.sqrt(np.mean(dw**2))), dyaw_p95_deg=float(np.percentile(np.abs(dw), 95)), dyaw_max_deg=float(np.abs(dw).max()), dyaw_mean_deg=float(dw.mean()),
               fail_rate=float(fail.mean()), longest_fail_s=longest,
               **{f'rescore_{a}': rs[a] for a in rs}, **{f'rerun_{a}_head': rr[a][0] for a in rr}, **{f'rerun_{a}_pos': rr[a][1] for a in rr})
    rows.append(row); print(row, flush=True)
# replica vs stored no_curtain
x, y, w_ = on(ref0, tt); print('L1 vs stored no_curtain: max dpos cm', 100*np.hypot(x-bx, y-by).max(), 'max dyaw deg', np.abs(np.rad2deg(D.wrap(w_-bw))).max())
pd.DataFrame(rows).to_csv('out/L1_L3_variants.csv', index=False)
