"""POST HOC (written after the judged run; does not change the verdict). Why did the reverse swap 2b fail, how big is the phase error, what do the noise values look like."""
from why3 import *
c, c22, V, V22 = setup(); mI = np.mean([V[s] for s in I3], 0); ss = lambda S: np.median([c[s]['ks']*c[s]['vs'] for s in S], 0)
W = lambda x: (x+np.pi/2) % np.pi-np.pi/2
def g(a):
    name, start = a; VD = drivefit([d for d, _ in JOBS[:8] if d != name]); cf = kern.cfg(c22); arms = []
    for s in E3: arms += [('E', V[s])]+[(f'E+{z}I_each', swap(V[s], V[t], Z[z])) for z in ('out', 'midout') for t in I3]+[(f'E+out:{p}I_each', swap(V[s], V[t], Z['out'], p)) for p in ('p', 'a') for t in I3]+[('E+midoutI_mean', swap(V[s], mI, Z['midout']))]
    for t in I3: arms += [('I', V[t]), ('22+outI_each', swap(V22, V[t], Z['out'])), ('22+out:pI_each', swap(V22, V[t], Z['out'], 'p')), ('22+out:aI_each', swap(V22, V[t], Z['out'], 'a')), ('I+outD:p', swap(V[t], VD, Z['out'], 'p')), ('I+outD:a', swap(V[t], VD, Z['out'], 'a')), ('I+outleft', swap(V[t], V22, Z['out'] & (KNOT < 0))), ('I+outright', swap(V[t], V22, Z['out'] & (KNOT > 0)))]
    arms += [('22', V22)]; kern._IN[name] = load(name, start); o = kern.run(name, [{**cf, 'prof': np.concatenate([v, np.gradient(v, KNOT, axis=1)]), 'lo': KNOT[0], 'hi': KNOT[-1]} for _, v in arms])
    return pd.DataFrame(dict(drive=name, start=start, arm=[k for k, _ in arms], head=np.median(o['head'], 1)))
if __name__ == '__main__':
    print('kappa V: 22', (c22['ks']*c22['vs']).round(3), 'I', ss(I3).round(3), 'E', ss(E3).round(3)); print('V_s  22', c22['vs'].round(3), 'I', np.median([c[s]['vs'] for s in I3], 0).round(3), 'E', np.median([c[s]['vs'] for s in E3], 0).round(3), 'kappa', c22['ks'], np.median([c[s]['ks'] for s in I3]), np.median([c[s]['ks'] for s in E3]))
    VA = drivefit([d for d, _ in JOBS[:8]]); ph = lambda v: np.rad2deg(polar(v)[2]); P = pd.DataFrame(dict(dx=KNOT, p22=ph(V22), pdrive=ph(VA), a22=polar(V22)[1], adrive=polar(VA)[1], I_err=np.median([np.abs(np.rad2deg(W(polar(V[s])[2]-polar(V22)[2]))) for s in I3], 0), E_err=np.median([np.abs(np.rad2deg(W(polar(V[s])[2]-polar(V22)[2]))) for s in E3], 0), I_errD=np.median([np.abs(np.rad2deg(W(polar(V[s])[2]-polar(VA)[2]))) for s in I3], 0), E_errD=np.median([np.abs(np.rad2deg(W(polar(V[s])[2]-polar(VA)[2]))) for s in E3], 0)))
    dx = np.concatenate([refpose(d)[0] for d, _ in JOBS[:8]]); P['n_drive'] = [int((np.abs(dx-k) < .15).sum()) for k in KNOT]; print(P.round(2).to_string())
    with Pool(4) as p: r = pd.concat(p.map(g, JOBS, chunksize=1))
    r.to_csv(OUT/'posthoc_arms.csv', index=False)
    for st in ('data', 'box'):
        T = r[r.start == st].groupby(['arm', 'drive'])['head'].median().unstack(); gap = T.loc['I']-T.loc['E']; j = gap.index[gap > 1]; T['mean'] = T.mean(axis=1); lossE = (T.loc[:, j].mean(axis=1)-T.loc['E', j].mean())/gap[j].mean(); loss22 = (T.loc[:, j].mean(axis=1)-T.loc['22', j].mean())/(T.loc['I', j].mean()-T.loc['22', j].mean()); print(st, list(j)); print(T.assign(loss_vs_E=lossE, loss_vs_22=loss22).round(2).to_string())
