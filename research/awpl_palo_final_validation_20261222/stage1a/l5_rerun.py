"""L4/L5: Table I under alternative LiDAR references. 'rescore' keeps stored C6 estimates and only changes the reference;
'rerun' regenerates the same seed perturbations around the alternative reference and reruns the unchanged C6 filter."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
OUT = 'out'; ARMS = ['H0','H1','H2']; DPAPER = 2.5360521188793705
def rescore(route, ref):
    z = D.load(route); Tr = z['Tr']; r = {}
    for a in ARMS:
        s = np.load(f'{D.C6}/results/series/kr716_{route}_{a}.npz'); t, h = s['t'], s['h']
        old = np.interp(t, Tr.t, Tr.yaw); est = np.deg2rad(h) + old[:, None]
        e = np.rad2deg(D.wrap(est - np.interp(t, ref.t, ref.yaw)[:, None])); r[a] = float(np.median(np.sqrt((e**2).mean(0))))
    return r
rows = []
def add(route, label, ref, kind):
    if kind == 'rescore':
        r = rescore(route, ref); rows.append(dict(route=route, reference=label, mode='rescore', **{f'{a}_head': r[a] for a in ARMS}))
    else:
        rr = {}
        for a in ARMS:
            per, *_ = D.run(route, a, Tr=ref); rr[a] = D.table(per)
        rows.append(dict(route=route, reference=label, mode='rerun', **{f'{a}_head': rr[a][0] for a in ARMS}, **{f'{a}_pos_cm': rr[a][1] for a in ARMS}))
    print(rows[-1], flush=True)
Z = D.load('Zigzag')['Tr']
for dlt in [0.0, 1.0, 2.0, 2.31, 2.4218125363699032, DPAPER, 3.0]:
    ref = Z.copy(); ref['yaw'] = Z.yaw + np.deg2rad(DPAPER - dlt)
    for k in ('rescore', 'rerun'): add('Zigzag', f'delta={dlt:.4f}', ref, k)
for nm in ('b_loop3_no_curtain', 'b_loop3_full_map'):
    d = pd.read_csv(f'/home/user/work/r30x/{nm}.csv'); ref = pd.DataFrame(dict(t=d.t_mono_s, x=d.x_m, y=d.y_m, yaw=np.unwrap(d.yaw_rad)))
    # the stored Loop Tr was built in the same body frame; check offset of x,y at the first epoch
    for k in ('rescore', 'rerun'): add('Loop', nm, ref, k)
for a in ARMS:
    pass
df = pd.DataFrame(rows)
for m in ('H0','H1'):
    df[f'H2_vs_{m}_head_pct'] = 100*(1 - df.H2_head/df[f'{m}_head'])
df['order_H2<H0'] = df.H2_head < df.H0_head; df['order_H2<H1'] = df.H2_head < df.H1_head
df.to_csv(f'{OUT}/L4_L5_reference_variants.csv', index=False); print(df.round(3).to_string())
