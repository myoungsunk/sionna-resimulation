"""Self-check (asserts). 1 fixed settings reproduce the stored result keys and values. 2 crossed diagonal (rnd_i, noise i) = stored rows.
3 anchor selection and filter read no future sample. Usage: python -B selfcheck.py"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
O = Path(__file__).resolve().parents[1]; L = O / 'lf_7a82dd8d/research/awpl_dlp_vs_anchors_20261221/results'
sys.path.insert(0, str(O.parents[1] / 'wt_07/research/awpl_dlp_vs_anchors_20261221/code')); import run_compare as rc; km = rc.km
KEY = ['drive', 'env', 'config', 'n_anchors', 'layout', 'realisation', 'schedule', 's_mode']; TOL = 1e-9; out = []
def cmp(name, a, b, key):
    a, b = (q.set_index(key).sort_index() for q in (a, b)); assert a.index.is_unique and b.index.is_unique
    m = a.index.intersection(b.index); assert len(m) == len(a), (name, len(a), len(m)); b = b.loc[a.index]
    for c in a.columns:
        if c == 'eh_sha16': continue                                # platform rounding, not a criterion (lane A)
        assert (a[c].isna() == b[c].isna()).all(); d = float(np.abs(a[c] - b[c]).max()); out.append(dict(item=f'{name}: {c}', rows=len(a), diff=d)); assert d <= TOL, (name, c, d)
for f, k in (('runs.csv', KEY), ('runs_per_seed.csv', KEY + ['seed'])):
    s, r = pd.read_csv(L / f), pd.read_csv(O / 'run_original' / f); assert len(s) == len(r); cmp('original ' + f, s, r[s.columns], k)
p = O / 'run_cross/runs.csv'
if p.exists():
    s, r = pd.read_csv(L / 'runs.csv'), pd.read_csv(p); r = r[(r.degradation == 'none') & ~r.config.str.contains('of')][s.columns]
    q = s[(s.n_anchors < 2) | s.layout.str.startswith('rnd')]; r = r[(r.n_anchors < 2) | (r.layout.str[3:] == r.realisation.astype(str))]
    cmp('crossed diagonal runs.csv', q, r[r.schedule != 'budget2'], KEY)
D = rc.DATA['Zigzag']; km.use(rc.design(rc.BASE)[1]); Z = rc.ranges(D, 'Zigzag', 'E0', 'rnd2', 3, 4, 'budget', dict(cross=1, select=2)); w = np.zeros(len(Z), bool); w[D['rng_ep']] = True
def go(Z): return km.run(D['U'], D['Tr'], D['t0'], D['t1'], D['X'][:, 0], D['X'][:, 1], Z, rc.LAYOUTS['rnd2'], rc.MODEL, False, select=2, per_epoch=1, slot_rows=w)
o = go(Z)
for cut in (120, 601, 900):                                         # 600 = a re-selection row: changing row >= cut must not alter anything before it
    Y = Z.copy(); Y[cut:] = np.random.default_rng(1).uniform(1, 9, Y[cut:].shape); q = go(Y); n = (cut - 1) // km.DWELL + 1
    assert np.array_equal(o['St'][:cut], q['St'][:cut]) and np.array_equal(o['sel'][:n], q['sel'][:n]); assert not np.array_equal(o['St'][cut:], q['St'][cut:])
Y = Z.copy(); Y[600:] = np.nan; assert np.array_equal(go(Y)['sel'][:51], o['sel'][:51])   # the choice made AT row 600 does not see row 600
print('selection switches', (np.sort(o['sel'][1:], 2) != np.sort(o['sel'][:-1], 2)).any(2).sum(0))
pd.DataFrame(out).to_csv(O / 'selfcheck.csv', index=False); print(pd.DataFrame(out).to_string()); print('SELFCHECK PASS', 'with crossed diagonal' if p.exists() else 'without crossed diagonal')
