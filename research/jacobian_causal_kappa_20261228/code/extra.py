"""(1) Cut test: the estimate at time t must not change when everything after t is deleted from the input. (2) POST HOC, not in the rules: exact derivative with
the second-choice kappas, and the submitted-paper setting (box start, visit folds, kappa 8.76 / 7.16) with the exact derivative."""
from common import *
def cut(n):
    U, X, T = get(n); R = []
    def est(U, X, mode, h=None):
        Path_n = None
        if mode == 'new': K = kap_of(U, X); z = still(U, 1.); ks, kr = K['s']['online'], K['r']['online']
        else: ks, kr = Path_(U, X[:, 0], 100).kappa(FS), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(FR); z = still(U, 1., False)
        return kernj.run(U, X, T, [kernj.opt({**C22, 'ks': 0, 'kr': 0}, 1, 1, 'exact', ks, kr, zz) for zz in (None, z)], trace=True)['trace']
    # cut inside the longest stop as well, where the old mask looks ahead
    z = still(U, 1., False); e = np.flatnonzero(np.diff(np.r_[0, z, 0])); i = np.argmax(U[e[1::2]-1, 0]-U[e[::2], 0]); ts = U[e[::2][i], 0]+.6; T_ = U[0, 0]+np.array([.25, .5, .75])*(U[-1, 0]-U[0, 0])
    full = {m: est(U, X, m) for m in ('new', 'old')}
    for nm, tc in [('25 %', T_[0]), ('50 %', T_[1]), ('75 %', T_[2]), ('.6 s into the longest stop', ts)]:
        u = U[U[:, 0] <= tc]; x = X[X[:, 0] <= u[-1, 0]]
        for m in ('new', 'old'):
            c = est(u, x, m); k = len(c[0])-1; assert c[0][k] == full[m][0][k]; d = np.rad2deg(np.abs(c[1][k]-full[m][1][k])).reshape(2, 20).max(1); R.append(dict(drive=n, cut=nm, setting=m, no_zupt=d[0], zupt=d[1]))
    return R
def kap_of(U, X):
    ps = np.arange(len(X)); pr = np.flatnonzero(np.isfinite(X[:, 2])); o = {}
    for nm, ix, F, K in (('s', ps, FS, 100), ('r', pr, FR, 50)): r = rho(U, X[ix, 0], F, K).sum(1); on = 1+2*np.cumsum(r)/np.arange(1, len(r)+1); o[nm] = dict(online=on[np.clip(np.searchsorted(ix, ps, 'right')-1, 0, None)])
    return o
def post(n):
    U, X, T = get(n); K, _ = kappas(n); lab, J = [], []
    for kp in ('whole', 'online', 'online_start', 'sweep'):
        for a, s in (('DR+range', 0), ('DR+range+s', 1)): J.append(kernj.opt({**C22, 'ks': 0, 'kr': 0}, 1, s, 'exact', K['s'][kp], K['r'][kp])); lab.append((kp, a))
    o = kernj.run(U, X, T, J); return [dict(drive=n, kap=k, arm=a, head=np.median(o['head'][i]), xy=np.median(o['xy'][i]), nees=np.median(o['nees'][i])) for i, (k, a) in enumerate(lab)]
def paper(n):
    U, X, T = load(n, 'box'); c = calibrate(range(22), M, 'visit'); fx = whole2(U, X); R = []
    for nm, ks, kr, cc in (('paper kappa', c['ks'], c['kr'], c), ('corrected kappa', *fx, C22)):
        o = kernj.run(U, X, T, [kernj.opt(cc, 1, 1, j, ks, kr) for j in ('table', 'exact')]); R += [dict(drive=n, setting=nm, ks=ks, jac=j, head=np.median(o['head'][i]), xy=np.median(o['xy'][i])) for i, j in enumerate(('table', 'exact'))]
    return R
def whole2(U, X): z = X[:, 2]; return Path_(U, X[:, 0], 100).kappa(FS), Path_(U, X[(z > .5) & (z < 15), 0], 50).kappa(FR)
if __name__ == '__main__':
    pd.set_option('display.width', 220)
    with Pool(4) as p: c = pd.DataFrame(sum(p.map(cut, O, chunksize=1), [])); q = pd.DataFrame(sum(p.map(post, O, chunksize=1), [])); w = pd.DataFrame(sum(p.map(paper, ['Loop', 'Zigzag', 'B'], chunksize=1), []))
    c.to_csv(RES/'cut_test.csv', index=False); q.to_csv(RES/'posthoc_exact_kappa.csv', index=False); w.to_csv(RES/'posthoc_box_start.csv', index=False)
    print('cut test: largest heading change at the cut [deg] over 8 drives x 20 seeds'); print(c.groupby(['setting', 'cut'], sort=False)[['no_zupt', 'zupt']].max().to_string())
    for v, nd in (('head', 2), ('xy', 1), ('nees', 2)): t = q.pivot_table(index=['arm', 'kap'], columns='drive', values=v, sort=False)[O]; t['mean'] = t.mean(axis=1); print('POST HOC exact derivative,', v); print(t.round(nd).to_string())
    print('POST HOC box start'); print(w.round(2).to_string())
