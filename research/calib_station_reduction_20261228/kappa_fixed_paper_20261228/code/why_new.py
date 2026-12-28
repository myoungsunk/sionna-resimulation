"""Coefficient swap (why3.py, inner -> 22-station coefficients in the out zone) and the kappa_r = 1 sentence, repeated with both corrected kappas. Same definitions as why3.py; noise fixed at the 22-station V with old or new kappas."""
import sys; sys.path.insert(0, '/mnt/project-files/why_three_20261228/code'); sys.path.insert(0, '/mnt/project-files/kappa_fixed_paper_20261228/code')
from why3 import *; import kapset as Q
def g(a):
    name, start = a; c, c22, V, V22 = setup(); U, X, T = load(name, start); D = Data(); Fs, Fr = Q.fit_s(D, range(22), 'visit'), Q.fit_r(range(22), c22['b0'], c22['b1']); ks, kr = Q.Path_(U, X[:, 0], 100).kappa(Fs), Q.Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(Fr); VD = drivefit([d for d, _ in JOBS[:8] if d != name]); mI = np.mean([V[s] for s in I3], 0); z = Z['out']; b = []
    b += [('I', V[s]) for s in I3]+[('E', V[s]) for s in E3]+[('I+out', swap(V[s], V22, z)) for s in I3]+[('I+in', swap(V[s], V22, Z['in'])) for s in I3]+[(f'I+out:{p}', swap(V[s], V22, z, p)) for p in 'apo' for s in I3]+[('I+outD', swap(V[s], VD, z)) for s in I3]+[('E+outI', swap(V[s], mI, z)) for s in E3]
    kern._IN[name] = (U, X, T); R = []
    for lab, k1, k2 in (('old', c22['ks'], c22['kr']), ('new', ks, kr)):
        w = kern.cfg({**c22, 'ks': k1, 'kr': k2}); o = kern.run(name, [{**w, 'prof': np.concatenate([v, np.gradient(v, KNOT, axis=1)]), 'lo': KNOT[0], 'hi': KNOT[-1]} for _, v in b]); R += [dict(drive=name, start=start, kap=lab, arm=n, head=h) for (n, _), h in zip(b, np.median(o['head'], 1))]
        o = kern.run(name, [kern.cfg({**c[s], 'ks': k1 if lab == 'new' else c[s]['ks'], 'kr': 1.}) for s in E3]+[kern.cfg({**c[s], 'ks': 1., 'kr': 1.}) for s in E3]); R += [dict(drive=name, start=start, kap=lab, arm='kr=1' if i < 12 else 'both=1', head=h) for i, h in enumerate(np.median(o['head'], 1))]
    return R
if __name__ == '__main__':
    with Pool(4) as p: d = pd.DataFrame(sum(p.map(g, JOBS, chunksize=1), []))
    d.to_csv('/mnt/project-files/kappa_fixed_paper_20261228/results/why_new.csv', index=False)
    for st in ('data', 'box'):
        for k in ('old', 'new'):
            t = d[(d.start == st) & (d.kap == k)].groupby(['arm', 'drive'])['head'].median().unstack(); gap = t.loc['I']-t.loc['E']; j = gap.index[gap > 1]; rec = (t.loc['I', j]-t[j]).mean(axis=1)/gap[j].mean(); rev = (t.loc['E+outI', j]-t.loc['E', j]).mean()/gap[j].mean(); print(st, k, 'judged', list(j), 'reverse %.2f' % rev); print(t.assign(mean=t.mean(axis=1), rec=rec, ge_half=((t.loc['I', j]-t[j])/gap[j] >= .5).mean(axis=1)).round(2).to_string())
