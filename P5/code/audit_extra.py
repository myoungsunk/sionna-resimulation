"""P5 감사 반영용 보조 수치. 저장소 루트에서: python -B audit_extra.py <결과폴더> (analysis.py 뒤에 실행, 기존 CSV는 읽기만 한다)"""
import itertools, sys
from pathlib import Path
import numpy as np, pandas as pd
out = Path(sys.argv[1]); d = pd.read_csv(out/'poses_bands.csv', float_precision='round_trip').sort_values(['station', 'psi_deg']); F = pd.read_csv(out/'decomposition.csv'); F = F[F.stage == 'L5_L6']; rng = np.random.default_rng(20261221); COMP = ('b', 'eta', 'psi0', 'u'); O = []
add = lambda m, v, lo=np.nan, hi=np.nan: O.append(dict(measure=m, value=v, lo=lo, hi=hi))
sets = [k for n in range(5) for k in itertools.combinations(COMP, n)]; rows, U = [], {}
for st, z in d.groupby('station'):
    p = 2*np.radians(z.psi_deg.to_numpy()); r = p/2; X = np.c_[np.ones_like(p), np.cos(p), np.sin(p)]; S = z[['s_L5', 's_L6']].to_numpy(); c = np.linalg.lstsq(X, S, rcond=None)[0]; u = S-X@c; pr = [(k[0], np.hypot(k[1], k[2]), np.arctan2(k[2], k[1])) for k in c.T]
    v = {}
    for k in sets: b, e, a = (pr[int(COMP[i] in k)][i] for i in range(3)); v[k] = np.mean((b+e*np.cos(p-a)+u[:, int('u' in k)]-S[:, 0])**2)
    du = u[:, 1]-u[:, 0]; Y = np.c_[np.cos(r), np.sin(r), np.cos(4*r), np.sin(4*r)]; Y -= X@np.linalg.lstsq(X, Y, rcond=None)[0]
    rows.append(dict(station=st, block=z.physical_block.iloc[0], left14=np.mean((du-Y@np.linalg.lstsq(Y, du, rcond=None)[0])**2)/v[COMP], **{'|'.join(k): x for k, x in v.items()})); g = np.arange(0, 360, 10); U[st] = np.interp(g, z.psi_deg % 360, du, period=360) if (z.psi_deg % 360).is_monotonic_increasing else np.interp(g, np.sort(z.psi_deg % 360), du[np.argsort(z.psi_deg % 360)], period=360)
B = pd.DataFrame(rows); num = [c for c in B if c not in ('station', 'block')]; B = B.groupby('block')[num].mean(); full = '|'.join(COMP); i = rng.integers(0, 22, (4000, 22)); tot = B[full].to_numpy()
def ordshare(order):
    """앞에서부터 차례로 더할 때 각 성분이 더하는 제곱오차(블록별)."""
    o, k = {}, ()
    for c in order: n = tuple(x for x in COMP if x in k or x == c); o[c] = (B['|'.join(n)]-B['|'.join(k)]).to_numpy(); k = n
    return o
A = {o: ordshare(o) for o in itertools.permutations(COMP)}; sh = {c: [a[c].mean()/tot.mean() for a in A.values()] for c in COMP}
for c in COMP: add(f'order_min_{c}', min(sh[c])); add(f'order_max_{c}', max(sh[c]))
def ci(num): q = num[i].mean(1)/tot[i].mean(1); return num.mean()/tot.mean(), *np.quantile(q, [.025, .975])
add('shape_minus_phase_order_mean', *ci(np.mean([a['u']-a['psi0'] for a in A.values()], 0))); best = max(A, key=lambda o: A[o]['psi0'].mean()); add('shape_minus_phase_phase_best_order', *ci(A[best]['u']-A[best]['psi0']))
z = pd.read_csv(out/'decomposition.csv'); z = z[z.stage == 'L5_L6'].groupby(['block', 'zone'])[['db', 'deta', 'dpsi0', 'dx_m', 'du_h1_share', 'du_h6_share']].mean().reset_index().sort_values('dx_m')
for c, zn in (('du_h1_share', 'Far'), ('du_h6_share', 'Near')): add(f'{c}_{zn}', z[z.zone == zn][c].mean())
zz = F.groupby('block').zone.first(); [add(f'mse_left_after_1psi_4psi_{n}', (B.left14*B[full])[zz[B.index].to_numpy() == n].sum()/B[full][zz[B.index].to_numpy() == n].sum()) for n in ('Near', 'Mid', 'Far')]
for bl, q in F.groupby('block'):
    if len(q) == 2: a, b = q.station; add(f'repeat_shape_corr_{bl}', np.corrcoef(U[a], U[b])[0, 1])
m = lambda a: np.mean((a[1:]-a.mean())*(a[:-1]-a.mean()))/a.var(); X = z.dx_m.abs().to_numpy()
for c in ('dpsi0', 'db', 'deta'): v = z[c].to_numpy(); add(f'moran_{c}', m(v)); add(f'moran_detrended_{c}', m(v-np.polyval(np.polyfit(X, v, 2), X)))
h = d[d.band == 'high']; g = [x.eps_exact_L6.to_numpy() for _, x in h.groupby('physical_block')]; q = [np.median(np.concatenate([g[k] for k in rng.integers(0, len(g), len(g))])) for _ in range(1000)]; add('high_signed_eps_median', h.eps_exact_L6.median(), *np.quantile(q, [.025, .975])); w = [np.median(x) for x in g]; add('high_signed_eps_block_min', min(w)); add('high_signed_eps_block_max', max(w))
for D in (-2, 2): add(f'high_abs_eps_if_offset_{D:+d}deg', (h.eps_exact_L6-D).abs().median())
O = pd.DataFrame(O); O.to_csv(out/'audit_extra.csv', index=False); print(best, '\n', O.round(3).to_string())
