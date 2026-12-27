"""Policy hook on the pinned C6 kernel (same injection as the pilot run.py) and the 1 s grid scorer."""
from pathlib import Path
import os, sys, time, hashlib
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[v] = '1'
sys.dont_write_bytecode = True
import numpy as np
KIT = Path(__file__).resolve().parents[1]/'work/kit'; sys.path.insert(0, str(KIT/'code'))
import kernel_multi as base
POLICIES = ('fixed', 'diag', 'turn', 'both', 'turn_other')
SKIP = dict(fixed=lambda D, T: D & False, diag=lambda D, T: D, turn=lambda D, T: D | True if T else D & False,
            both=lambda D, T: D & T, turn_other=lambda D, T: ~D & T)
SRC = (KIT/'code/kernel_multi.py').read_text()
assert hashlib.sha256(SRC.encode()).hexdigest() == 'fc5e64f9d3029352891db93473aaca8b9e9c21565e464eb792f4f9a6aba8b67c'
assert (base.COV['kappa_r'], base.COV['kappa_s'], base.GATE, base.SEEDS) == (7.16, 8.76, 10.83, list(range(10, 30)))
PATCH = [('        ntry[q] += S', """        if q == 's':
            D = np.abs((np.rad2deg(St[:, 2]) + 45) % 90 - 45) > 37.5
            skip = SKIP(D, TURN[xi]); LOG.append((xi, D, ok.copy(), ok & ~skip)); ok = ok & ~skip
        ntry[q] += S"""),
         ('        dt = ut[k] - ut[k - 1]; ds = ud[k]', '        HIST.append(St[:, :3].copy())\n        dt = ut[k] - ut[k - 1]; ds = ud[k]'),
         ('    eh = np.rad2deg(np.array(eh))', '    HIST.append(St[:, :3].copy())\n    eh = np.rad2deg(np.array(eh))')]
NEW = SRC
for o, n in PATCH: assert NEW.count(o) == 1, o; NEW = NEW.replace(o, n)
CODE = compile(NEW, 'instrumented.py', 'exec')
class Column:
    def __init__(self, v): self.v = v
    def to_numpy(self): return self.v
_t = np.genfromtxt(KIT/'c6_snapshot/calibration/stations_22.csv', delimiter=',', names=True, dtype=None, encoding='utf-8')
assert len(_t) == 22
MODEL = base.StationModel({k: Column(_t[k]) for k in _t.dtype.names})

def turning(u, t):
    """T per RF row and the empty-window flag: mean |gyro| over [t-0.5, t], deg/s."""
    i = np.searchsorted(u[:, 0], t-.5); j = np.searchsorted(u[:, 0], t, 'right'); c = np.r_[0., np.cumsum(np.abs(np.rad2deg(u[:, 2])))]
    return (c[j]-c[i])/np.maximum(1, j-i) >= 2, j == i

def load(route):
    with np.load(KIT/f'c6_snapshot/inputs/{route}.npz', allow_pickle=False) as f: return {k: f[k] for k in f.files}

def replay(z, policy, X=None, original=False):
    """One policy, 20 seeds. X overrides the RF rows [t, s, range]."""
    U, Tr, (t0, t1) = z['U'], z['Tr'], z['win']; X = z['X'] if X is None else X
    X = X[(X[:, 0] >= t0) & (X[:, 0] <= t1)]; u = U[(U[:, 0] >= t0) & (U[:, 0] <= t1)]; T, empty = turning(u, X[:, 0])
    a = (U, Tr, t0, t1, X[:, 0], X[:, 1], X[:, 2:3], [(base.AX1, base.AY1)], MODEL, True); c0 = time.perf_counter(); p0 = time.process_time()
    if original: return base.run(*a)
    ns = dict(__file__=str(KIT/'code/kernel_multi.py'), SKIP=SKIP[policy], TURN=T, LOG=[], HIST=[]); exec(CODE, ns); r = ns['run'](*a)
    xi, D, ok, acc = (np.array(v) for v in zip(*ns['LOG'])); T_ = T[xi][:, None]
    n = dict(attempts=np.full(20, len(xi)), nis_reject=(~ok).sum(0), policy_excluded=(ok & ~acc).sum(0), accepted=acc.sum(0),
             **{f'D{d}T{t}': ((D == d) & (T_ == t)).sum(0) for d in (0, 1) for t in (0, 1)})
    assert (n['attempts'] == n['nis_reject']+n['policy_excluded']+n['accepted']).all()
    assert (n['attempts'] == sum(n[f'D{d}T{t}'] for d in (0, 1) for t in (0, 1))).all()
    assert n['attempts'][0] == r['n_s'] and n['accepted'].sum() == round(r['accept_s']*r['n_s']*20)
    r.update(hist=np.array(ns['HIST']), ut=u[:, 0], counts=n, n_empty=int(empty.sum()), n_empty_s=int(empty[xi].sum()), n_rows=len(X), secs=time.perf_counter()-c0, cpu_s=time.process_time()-p0)
    assert len(r['hist']) == len(u); return r

def grid_score(r, z, start='win', ref='grid', cut=True):
    """start/ref/cut exist only to try alternative readings in Part A; the defaults are the pre-run choice."""
    Tr, (t0, t1) = z['Tr'], z['win']; t0 = t0 if start == 'win' else r['ut'][0]; g = t0+np.arange(1, int(t1-t0)+1); tr = Tr[:, 0]
    k = np.searchsorted(r['ut'], g, 'right')-1; none = k < 0; k = np.maximum(k, 0); stale = none | (g-r['ut'][k] > 1); at = g if ref == 'grid' else r['ut'][k]
    out = (g < tr[0]) | (g > tr[-1]); hi = np.clip(np.searchsorted(tr, g), 1, len(tr)-1); gap = ~out & (tr[hi]-tr[hi-1] > .5) & (g != tr[hi])
    use = ~out & ~gap; q = r['hist'][k]; e = [q[..., i]-np.interp(at, tr, Tr[:, i+1])[:, None] for i in range(3)]
    eh = np.rad2deg(base.wrap(e[2])); ep = np.hypot(e[0], e[1]); bad = (ep > .30) | (np.abs(eh) > 5) | stale[:, None]
    def longest(b):
        d = np.diff(np.r_[0, b.astype(int), 0]); s = np.flatnonzero(d == 1); return int((np.flatnonzero(d == -1)-s).max()) if len(s) else 0
    run = bad & use[:, None] if cut else bad[use]
    return dict(head_rmse=np.sqrt((eh[use]**2).mean(0)), pos_p95=np.percentile(ep[use], 95, axis=0), fail_pct=100*bad[use].mean(0), longest_s=np.array([longest(run[:, s]) for s in range(20)])), dict(grid=len(g), scored=int(use.sum()), out_of_ref=int(out.sum()), ref_gap=int(gap.sum()), stale=int(stale.sum()))

if __name__ == '__main__':   # self-check
    D = np.array([True, False]); want = dict(fixed=(0, 0, 0, 0), diag=(1, 0, 1, 0), turn=(0, 0, 1, 1), both=(0, 0, 1, 0), turn_other=(0, 0, 0, 1))
    for p in POLICIES: assert (*SKIP[p](D, np.bool_(False)), *SKIP[p](D, np.bool_(True))) == want[p], p
    u = np.c_[np.arange(0, 3, .05), np.zeros(60), np.deg2rad(np.where(np.arange(60) % 2, 3, -3))]; T, em = turning(u, np.array([1., 9.])); assert T.tolist() == [True, False] and em.tolist() == [False, True]   # alternating sign must not cancel
    z = dict(Tr=np.array([[0, 0, 0, 0], [2.2, 0, 0, 0], [2.6, 0, 0, 0], [3.4, 0, 0, 0], [3.8, 0, 0, 0], [4.2, 0, 0, 0.]]), win=(0., 6.)); z['Tr'] = np.r_[[[t, 0, 0, 0] for t in np.arange(0, 2.5, .4)], z['Tr'][2:]]
    h = np.zeros((60, 20, 3)); h[30:, :, 0] = 1; m, q = grid_score(dict(hist=h, ut=np.arange(60)*.1), z); assert q == dict(grid=6, scored=3, out_of_ref=2, ref_gap=1, stale=0) and m['longest_s'][0] == 1 and abs(m['fail_pct'][0]-100/3) < 1e-9, (q, m)
    print('self-check ok')
