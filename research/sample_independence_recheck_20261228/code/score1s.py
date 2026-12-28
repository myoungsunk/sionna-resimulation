"""1-second scoring for the frozen rules of the 0 deg drives (RULES_0deg_drives_FROZEN_20261228.md). Filter = the default decided with them: exact derivative of the
station model, constant kappa from the station sweep (s 40.0, range 32.4), no ZUPT; ranges outside .5-15 m dropped. kernj.py is read, checked against its hash
and run unchanged, except that the state after every motion step is also stored.
Scoring as in the policy plan of 24 Dec (policy_replay.py): grid = start + 1, 2, 3 ... s; the latest motion state at or before the grid time; reference interpolated,
points outside the reference or in a reference gap > .5 s left out and COUNTED; a state older than 1 s counts as stale and is left out and COUNTED.
Value of a drive = median over the 20 starts of the PAIRED difference (positive: the second arm is better).
usage: score1s.py check            the eight drives measured before the rules, and the checks
       score1s.py one <drive.npz> <run folder or log.json>   one later drive with U, X, Tr in the C6 frame. eligibility.py is run first, on the whole time axis and
                                   the logs; unless it answers 통과 nothing is scored. The counts below see only the 1 s grid points and do NOT replace it."""
import sys, hashlib; sys.path.insert(0, '/mnt/project-files/jacobian_causal_kappa_20261228/code')
from common import *
import eligibility
KH = 'd326373b948bfc48ca26b4211d647bc06361a0bfa7e113fed490bb6137ab1b28'; OUT = Path(__file__).resolve().parents[1]/'results'
def kernel():
    p = Path(kernj.__file__); s = p.read_text(); assert hashlib.sha256(p.read_bytes()).hexdigest() == KH, 'kernj.py changed'
    for a, b in (('    for k in range(1, len(U)):\n', '    HI = np.empty((len(U), 3, S)); HI[0] = x, y, psi\n    for k in range(1, len(U)):\n'), ('            xi += 1\n', '            xi += 1\n        HI[k] = x, y, psi\n'), ('    if trace: o[', "    o['hist'] = HI.reshape(len(U), 3, N, NC)\n    if trace: o[")): assert s.count(a) == 1, a; s = s.replace(a, b)
    d = {'__name__': 'kern1s'}; exec(compile(s, 'kern1s', 'exec'), d); return d['run']
RUN = kernel()
def grid_score(U, T, H_, t0, t1):
    g = t0+np.arange(1, int(np.floor(t1-t0))+1); k = np.searchsorted(U[:, 0], g, 'right')-1; stale = (k < 1) | (g-U[np.maximum(k, 0), 0] > 1.); i = np.searchsorted(T[:, 0], g); gap = np.diff(T[:, 0])[np.clip(i-1, 0, len(T)-2)]; ref = (g >= T[0, 0]) & (g <= T[-1, 0]) & (gap <= .5); v = ref & ~stale
    R = np.stack([np.interp(g[v], T[:, 0], T[:, j]) for j in (1, 2, 3)], 1); e = H_[k[v]]-R[:, :, None, None]; h = np.rad2deg(wrap(e[:, 2])); return dict(head=np.sqrt((h**2).mean(0)), xy=100*np.sqrt((e[:, 0]**2+e[:, 1]**2).mean(0))), dict(grid=len(g), no_reference=int((~ref).sum()), stale=int((stale & ref).sum()))
wrap = kernj.wrap
def arms(ks=SW_S, kr=SW_R, c=None, jac='exact'): c = {**(c or C22), 'ks': ks, 'kr': kr}; return [kernj.opt(c, 0, 0, jac), kernj.opt(c, 1, 0, jac), kernj.opt(c, 1, 1, jac), kernj.opt(c, 1, 1, jac, pol='both')]
A = ('DR', 'DR+range', 'DR+range+s', 'DR+range+s, both left out')
def score(U, X, T, t0=None, t1=None, **k):
    o = RUN(U, X, T, arms(**k)); q, n = grid_score(U, T, o['hist'], U[0, 0] if t0 is None else t0, U[-1, 0] if t1 is None else t1); m = np.median; h = q['head']
    return dict(**{f'{a} 1s': m(h[i]) for i, a in enumerate(A)}, **{f'{a} RF': m(o['head'][i]) for i, a in enumerate(A)}, **{f'{a} xy 1s': m(q['xy'][i]) for i, a in enumerate(A[:3])}, main=m(h[1]-h[2]), aux=m(h[2]-h[3]), main_RF=m(o['head'][1]-o['head'][2]), nees=m(o['nees'][2]), **n), o, q
def one(n): U, X, T = get(n); r, o, _ = score(U, X, T); k = np.searchsorted(U[:, 0], X[:, 0]); ok = k < len(U); R = np.interp(X[ok, 0], T[:, 0], T[:, 3]); h = np.sqrt((np.rad2deg(wrap(o['hist'][k[ok], 2]-R[:, None, None]))**2).mean(0)); return dict(drive=n, **r, check_hist=float(np.abs(h-o['head']).max()))
def kit(n):
    """The scorer against the policy kit of 24 Dec: its window, kappas, derivative and folds must give its stored 1 s heading."""
    p = {'B': '/home/user/w/c6x/inputs_r30/B_box.npz'}.get(n, f'/home/user/w/research/awpl_c6_range_error_20261217/inputs/{n}.npz'); z = np.load(p, allow_pickle=False); w = z['win']; U, X = (z[k][(z[k][:, 0] >= w[0]) & (z[k][:, 0] <= w[1])] for k in 'UX'); c = calibrate(range(22), M, 'visit'); r, _, q = score(U, X, z['Tr'], w[0], w[1], ks=c['ks'], kr=c['kr'], c=c, jac='table'); return n, q['head'][[1, 2, 3]], r
if __name__ == '__main__':
    pd.set_option('display.width', 230, 'display.max_columns', 40)
    if sys.argv[1] == 'one':
        with np.load(sys.argv[2], allow_pickle=False) as f: U, X, T = f['U'], f['X'].copy(), f['Tr']
        e = eligibility.check(U, X, T, eligibility.log_from(sys.argv[3]) if len(sys.argv) > 3 else {}); print(eligibility.text(e))
        if e['verdict'] != eligibility.PASS: sys.exit('채점하지 않음')
        t0, t1 = max(X[0, 0], T[0, 0])-.5, min(X[-1, 0], T[-1, 0]); U, X = (v[(v[:, 0] >= t0) & (v[:, 0] <= t1)] for v in (U, X)); b = ~((X[:, 2] > .5) & (X[:, 2] < 15)); X[b, 2] = np.nan; print(pd.Series(score(U, X, T)[0]).to_string())
    else:
        with Pool(4) as p: D = pd.DataFrame(p.map(one, O, chunksize=1)).set_index('drive'); K = p.map(kit, ['Loop', 'B', 'Zigzag'], chunksize=1)
        D.to_csv(OUT/'score1s_eight_drives.csv', float_format='%.6g'); D.loc['mean'] = D.mean(); s = D[[f'{a} {q}' for a in A[:3] for q in ('RF', '1s')]+['main_RF', 'main', 'aux', 'nees', 'grid', 'no_reference', 'stale']]; print(s.round(2).to_string()); print('position cm, 1 s'); print(D[[f'{a} xy 1s' for a in A[:3]]].round(1).to_string())
        R = pd.read_csv('/mnt/project-files/jacobian_causal_kappa_20261228/results/posthoc_exact_kappa.csv'); R = R[R.kap == 'sweep'].pivot(index='drive', columns='arm', values='head').loc[O]; print('check 1: RF-epoch values equal the stored ones of the default filter, max diff', max(np.abs(D.loc[O, a+' RF']-R[a]).max() for a in R)); print('check 2: heading rebuilt from the stored states at the RF epochs, max diff', D.check_hist[:-1].max())
        E = Path(sys.argv[2])
        for n, h, r in K: b = pd.read_csv(E/n/'by_seed.csv'); print('check 3: policy kit', n, [float(np.abs(np.sort(v)-np.sort(b[b.policy == q].grid_heading_rmse_deg)).max()) for q, v in zip(('H1', 'fixed', 'both'), h)], 'grid points without reference', r['no_reference'])
