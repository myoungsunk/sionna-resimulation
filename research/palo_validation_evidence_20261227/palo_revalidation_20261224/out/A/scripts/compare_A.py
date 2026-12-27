"""Lane A parity: stored vs rerun CSVs, guide section 07 values, per-epoch C6 kernel vs multi-anchor kernel."""
from pathlib import Path
import sys, json, hashlib
import numpy as np, pandas as pd
O = Path(__file__).resolve().parent.parent; W = O.parent.parent
P = W / 'wt_A/research/awpl_dlp_vs_anchors_20261221'
sys.path[:0] = [str(P / 'code'), str(P / 'c6_snapshot/code')]
rows, detail = [], []
def add(item, o, r, d, tol, ok, why='', adopted=None):
    rows.append(dict(item=item, original=o, rerun=r, diff=d, tolerance=tol, mismatch_reason=why,
                     adopted=('yes' if ok else 'no') if adopted is None else adopted, status='MATCH' if ok else 'MISMATCH'))

base = ['drive', 'env', 'config', 'n_anchors', 'layout', 'realisation', 'schedule', 's_mode']
eq = ['drive', 'env', 'metric', 'dlp_s_mode', 'anchor_schedule', 'layout_family']
KEYS = {'runs.csv': (base, 464), 'runs_per_seed.csv': (base + ['seed'], 9280), 'equivalence.csv': (eq, 144),
        'paired_layout_wins.csv': (eq[:-1] + ['n_anchors'], 144), 'layouts.csv': (['layout', 'anchor'], 40),
        'noise_stats.csv': (['drive'], 2)}
T = {}
for f, (key, n) in KEYS.items():
    a, b = (pd.read_csv(O / d / f, float_precision='round_trip') for d in ('original_results', 'rerun_results'))
    a, b = (x.sort_values(key, kind='stable').reset_index(drop=True) for x in (a, b)); T[f] = a, b
    assert not a.duplicated(key).any() and not b.duplicated(key).any(), f
    add(f'{f}: row count (expected {n})', len(a), len(b), len(b) - len(a), 0, len(a) == len(b) == n)
    same = a[key].equals(b[key]); add(f'{f}: condition keys', 'sorted keys', 'identical' if same else 'differ', '', 'exact', same)
    assert same and list(a.columns) == list(b.columns)
    for c in a.columns.drop(key):
        if pd.api.types.is_numeric_dtype(a[c]):
            x, y = a[c].to_numpy(float), b[c].to_numpy(float)
            d = np.where((x == y) | (np.isnan(x) & np.isnan(y)), 0.0, np.abs(x - y)); m = d.max()
            n9, n6 = int((d > 1e-9).sum()), int((d > 1e-6).sum())
            detail.append(dict(file=f, column=c, max_abs_diff=m, rows_gt_1e9=n9, rows_gt_1e6=n6, rows=len(d)))
            add(f'{f}:{c} max abs diff over {len(d)} rows', '', '', m, 1e-9, m <= 1e-9, '' if m <= 1e-9 else f'{n9} rows >1e-9, {n6} rows >1e-6')
        else:
            k = int((a[c].astype(str) != b[c].astype(str)).sum())
            detail.append(dict(file=f, column=c, max_abs_diff=np.nan, rows_gt_1e9=k, rows_gt_1e6=k, rows=len(a)))
            add(f'{f}:{c} text cells differing', '', '', k, 0, k == 0, '' if k == 0 else 'text differs')
pd.DataFrame(detail).to_csv(O / 'column_diffs.csv', index=False)

# guide section 07 table and layout win counts, from runs.csv
def pick(R, drive, **q):
    e = R[(R.drive == drive) & (R.env == 'E0')]
    for k, v in q.items(): e = e[e[k] == v]
    return e.sort_values('layout')
def rnd(R, d, K): e = pick(R, d, n_anchors=K, schedule='budget'); e = e[e.layout.str.startswith('rnd')]; assert len(e) == 8; return e
A, B = T['runs.csv']
def guide(name, g, fn):
    o, r = fn(A), fn(B); ok = round(o, 2) == g and round(r, 2) == g
    add(f'guide07 {name} = {g} deg', o, r, r - o, 'round to 2 dp', ok)
for d, sa, sr, k2, k4 in (('Loop', 5.36, 4.04, 3.58, 2.80), ('Zigzag', 2.03, 2.12, 3.93, 3.83)):
    for nm, g, sm in (('C6 H2 s_all', sa, 's_all'), ('H2 s_rng', sr, 's_rng')):
        guide(f'{nm} {d}', g, lambda R: float(pick(R, d, s_mode=sm).head_rmse_med.iloc[0]))
    for K, g in ((2, k2), (4, k4)):
        guide(f'{K}R E0 budget rnd0-7 median {d}', g, lambda R: float(rnd(R, d, K).head_rmse_med.median()))
def joint(R, d, K, h, x, anchors_better):
    e = rnd(R, d, K); s = pick(R, d, s_mode='s_rng').iloc[0]
    return int(((e[h] <= s[h]) & (e[x] <= s[x])).sum() if anchors_better else ((s[h] <= e[h]) & (s[x] <= e[x])).sum())
for d, K, better, nm, g in (('Loop', 2, True, '2R <= s_rng', (6, 2)), ('Zigzag', 4, False, 's_rng <= 4R', (5, 4))):
    for (h, x, m), w in zip((('head_rmse_med', 'xy_rmse_med', 'RMSE'), ('head_p95_med', 'xy_p95_med', 'P95')), g):
        o, r = joint(A, d, K, h, x, better), joint(B, d, K, h, x, better)
        add(f'guide07 {d} joint heading+position {nm} {m} layouts of 8 (guide {w}/8)', o, r, r - o, 0, o == r == w)
rows.append(dict(item='guide07 H2 Mb Loop 8.23 / Zigzag 4.80 deg', original='8.2285 / 4.8047 (commit 64173c59 stage5/est/out/repro.txt)',
    rerun='', diff='', tolerance='round to 2 dp', mismatch_reason='Mb model and results are not in commit 7a82dd8d; stored value located in 64173c59, not rerun in lane A',
    adopted='no', status='NOT_RUN'))

# per-epoch: frozen C6 kernel vs kernel_multi. The recording gate leaves both sources untouched.
import ekf, run_compare as rc
km = rc.km
class Gate:
    __array_ufunc__ = None
    def __init__(s, v): s.v, s.ni = v, []
    def __ge__(s, ni): s.ni.append(ni.copy()); return ni <= s.v
ep = []
for d in rc.DRIVES:
    D = rc.DATA[d]
    for arm, K, sm in (('H0', 0, None), ('H1', 1, None), ('H2', 1, 's_all')):
        ekf.GATE = Gate(ekf.CONFIG['filter']['gate_nis']); _, tr, ck = ekf.run(d, arm)
        g0 = ekf.GATE; km.GATE = Gate(km.CONFIG['filter']['gate_nis'])
        Z = rc.ranges(D, d, 'E0', 'line', 0, K, 'rate') if K else None
        s = rc.s_series(D, d, 'E0', 0, sm) if sm else D['X'][:, 1]
        o = km.run(D['U'], D['Tr'], D['t0'], D['t1'], D['X'][:, 0], s, Z, rc.LAYOUTS['line'][:1], rc.MODEL, use_s=bool(sm))
        g1 = km.GATE; assert tr['h'].shape == o['eh'].shape and len(g0.ni) == len(g1.ni)
        n0, n1 = (np.array(g.ni).reshape(-1, len(km.SEEDS)) for g in (g0, g1))
        ok0, ok1 = n0 <= g0.v, n1 <= g1.v
        assert hashlib.sha256(ok0.tobytes()).hexdigest() == ck['gates']      # recorder saw exactly C6's gates
        cfg = {'H0': 'DR', 'H1': 'DR+1R', 'H2': 'DR+1R+DLP'}[arm]
        q = A[(A.drive == d) & (A.config == cfg) & A.env.isin(['none', 'E0']) & A.s_mode.isin(['-', 's_all'])]; assert len(q) == 1
        sha = hashlib.sha256(o['eh'].tobytes()).hexdigest()[:16]; c6sha = hashlib.sha256(tr['h'].tobytes()).hexdigest()[:16]
        e = dict(drive=d, arm=arm, epochs=len(tr['t']), seeds=len(km.SEEDS), max_dt_s=np.abs(tr['t'] - o['t']).max(),
                 max_dheading_deg=np.abs(tr['h'] - o['eh']).max(), max_dposition_cm=np.abs(tr['p'] - o['exy'] * 100).max(),
                 gate_decisions=ok0.size, gate_differences=int((ok0 != ok1).sum()), gate_rejections=int((~ok0).sum()),
                 max_dNIS=np.abs(n0 - n1).max() if n0.size else 0.0, stored_eh_sha16=q.eh_sha16.iloc[0], multi_eh_sha16=sha, c6_eh_sha16=c6sha)
        ep.append(e)
        for k, u in (('max_dheading_deg', 'deg'), ('max_dposition_cm', 'cm'), ('gate_differences', 'count')):
            add(f'per-epoch {d} {arm}: C6 snapshot vs kernel_multi {k}', 'c6_snapshot/code/ekf.py', 'code/kernel_multi.py', e[k], 0, e[k] == 0, '' if e[k] == 0 else f'nonzero {u}')
        ok = q.eh_sha16.iloc[0] == sha
        add(f'per-epoch {d} {arm}: heading error array sha16, stored vs rerun', q.eh_sha16.iloc[0], sha, '', 'exact', ok, '' if ok else 'not bit-identical to stored run')
pd.DataFrame(ep).to_csv(O / 'per_epoch_c6.csv', index=False)
pd.DataFrame(rows).to_csv(O / 'parity_A.csv', index=False)
X = pd.DataFrame(rows); print(X.status.value_counts().to_string())
print(X[X.status != 'MATCH'].drop(columns=['adopted']).to_string()); print(X[X['item'].str.startswith('guide07')][['item', 'original', 'rerun', 'status']].to_string())
print(pd.DataFrame(ep).T.to_string()); print(pd.DataFrame(detail).to_string())
