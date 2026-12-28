"""Rules 2: control handling in the policy comparison, recomputed from the stored per-route results. usage: policy_recheck.py <palo_policy_kappa_fixed_20261228/out> <c6 inputs folder with 8 npz> <out>"""
import sys; from pathlib import Path; import numpy as np, pandas as pd
S, I, O = map(Path, sys.argv[1:4]); FA = ['A', 'D', 'S', 'Z', 'P0F', 'P45F', 'P0S', 'P45S']; TURN = ['P0F', 'P45F', 'S']; pos = lambda v: int((v > 0).sum()); pd.set_option('display.width', 250, 'display.max_columns', 50)
RT = {'B': 'Loop', 'c2orig': 'Zigzag'}; A1, A2 = pd.read_csv(S/'rt48.csv.gz'), pd.read_csv(S/'rt48_slope.csv.gz'); R1, R2 = pd.read_csv(S/'real.csv'), pd.read_csv(S/'real_slope.csv'); old = pd.concat([pd.read_csv(S/'verdicts.csv').drop(columns='V5'), pd.read_csv(S/'verdicts_slope.csv')]).set_index(['policy', 'kap'])
K = ['world', 'policy', 'kap', 'route', 'block']
def blocks(a, col, fam=FA): return a.groupby(K)[col].mean().unstack('route')[fam].mean(axis=1, skipna=False)
def two(b): t = b.groupby('world').mean(); n = b.groupby('world').apply(pos); return t, n, bool((t > 0).all() and (n >= 5).all())
V, D = [], []
for A, R, P in ((A1, R1, ['diag', 'turn', 'both']), (A2, R2, ['axis', 'flat'])):
    H = 'cgap_shift' if 'cgap_shift' in A else 'cgap'; assert A[H].max() == 0 and R[H].max() == 0      # same number of s left out in every control
    A = A.copy(); A.loc[A.out == 0, 'c_shift'] = np.nan
    for p in P:
        for k in ('all', 'kept'):
            a = A[(A.policy == p) & (A.kap == k)]; r = R[(R.policy == p) & (R.kap == k)].set_index('route'); v = dict(policy=p, kap=k); o = old.loc[(p, k)]
            for c in ('V1', 'V2', 'V3', 'M3'): v[c] = bool(o[c])
            # reproduce the old V4: NaN families skipped
            s = a.groupby(K).c_shift.mean().unstack('route').mean(axis=1); t, n, q = two(s); assert q == bool(o.V4), (p, k); v['V4_old'] = q
            f = a[a.rep < 45].copy(); f['c0'] = f.c_shift.fillna(0.); assert (f.c_shift.isna() == (f.out == 0)).all(); s2 = blocks(f, 'c0'); t2, n2, v['V4a'] = two(s2); g5 = blocks(f, 'gain').groupby('world').mean(); g20 = blocks(a, 'gain').groupby('world').mean()
            for w in 'TP': D.append(dict(test='48 RT routes', policy=p, kap=k, world=w, gain_20draws=g20[w], gain_same5draws=g5[w], shift_old=t[w], shift_old_blocks=n[w], shift_8families=t2[w], shift_8families_blocks=n2[w], families_acting=int((f[f.world == w].groupby('route').out.max() > 0).sum())))
            v['V4b'] = np.nan
            if p == 'both':
                i = blocks(f, 'c_inside', TURN); ti, ni, qi = two(i); u = A[(A.policy == 'turn') & (A.kap == k)]; z = blocks(a, 'gain', ['Z']).droplevel(['policy', 'kap'])-blocks(u, 'gain', ['Z']).droplevel(['policy', 'kap']); tz, nz, qz = two(z); v['V4b'] = bool(qi and qz)
                for w in 'TP': D[-2 if w == 'T' else -1].update(inside_turning=ti[w], inside_blocks=ni[w], zigzag_turn_minus_both=tz[w], zigzag_blocks=nz[w])
            m = r[['gain', 'c_shift']+(['c_inside'] if p == 'both' else [])].astype(float); u = m.groupby(lambda x: RT.get(x, x)).mean(); assert len(u) == 6
            v['M1'] = bool(o.M1) and u.gain.mean() > 0; v['M2_old'] = bool(o.M2); v['M4_old'] = bool(o.M4); v['M2r'] = pos(u.gain) >= 5; v['M4r'] = pos(u.c_shift) >= 5; v['M4i'] = pos(u.c_inside) >= 5 if p == 'both' else np.nan; v['n_old'] = f'{int(o.n_better)}/8, {int(o.n_control)}/8'; v['n_new'] = f'{pos(u.gain)}/6, {pos(u.c_shift)}/6'+(f', inside {pos(u.c_inside)}/6' if p == 'both' else '')
            if 'X1' in o and pd.notna(o.X1): v['X1'] = bool(o.X1)
            need = ['V1', 'V2', 'V3', 'V4a', 'V4b', 'M1', 'M2r', 'M3', 'M4r', 'M4i', 'X1']; v['better_old'] = bool(o.better); v['better_new'] = all(bool(v[c]) for c in need if c in v and pd.notna(v[c])); v['fails_new'] = ' '.join(c for c in need if c in v and pd.notna(v[c]) and not v[c]); V.append(v)
            for n_, z in m.iterrows(): D.append(dict(test='measured', policy=p, kap=k, world=n_, gain_20draws=z.gain, shift_old=z.c_shift, inside_turning=z.get('c_inside', np.nan)))
V = pd.DataFrame(V); D = pd.DataFrame(D); V.to_csv(O/'policy_verdicts_old_new.csv', index=False); D.to_csv(O/'policy_controls.csv', index=False, float_format='%.6g')
print(V.to_string(index=False)); print(D[D.test != 'measured'].dropna(axis=1, how='all').round(3).to_string(index=False)); q = D[D.test == 'measured']
for c in ('gain_20draws', 'shift_old', 'inside_turning'): print('measured', {'gain_20draws': 'gain against all s', 'shift_old': 'against the shifted control', 'inside_turning': 'against the control shifted inside turns'}[c]); print(q.pivot_table(index=['policy', 'kap'], columns='world', values=c).round(2).to_string())
# range window and range kappa
F = dict(w=.7157, Lpsi=12.6837, Lx=.4733)
def kapr(U, t):
    n = len(t); dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; ym = np.r_[0, .5*(y[1:]+y[:-1])]; x = np.cumsum(U[:, 1]*np.cos(ym)); z = np.cumsum(U[:, 1]*np.sin(ym)); a, b, c = (np.interp(t, U[:, 0], v) for v in (x, z, y)); s = 0.
    for k in range(1, min(51, n)): dp = np.rad2deg(abs((c[k:]-c[:-k]+np.pi) % (2*np.pi)-np.pi)); s += (F['w']*np.exp(-dp/F['Lpsi']-np.hypot(a[k:]-a[:-k], b[k:]-b[:-k])/F['Lx'])).sum()
    return 1+2*s/n
print('range kappa with the times of all finite ranges / of 0.5-15 m only')
for n in ('Loop', 'B', 'Zigzag', 'b_seam055', 'c2a', 'c2s', 'c2t', 'c2orig'):
    z = np.load(I/f'{n}.npz', allow_pickle=False); w = z['win']; U = z['U']; U = U[(U[:, 0] >= w[0]) & (U[:, 0] <= w[1])]; X = z['X']; X = X[(X[:, 0] >= w[0]) & (X[:, 0] <= w[1])]; r = X[:, 2]; f = np.isfinite(r); g = f & (r > .5) & (r < 15); print(f'  {n:10s} removed {int(f.sum()-g.sum())} of {f.sum()}  kappa {kapr(U, X[f, 0]):.3f} -> {kapr(U, X[g, 0]):.3f}')
