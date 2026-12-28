"""Drives: does the front-side distortion cause the heading loss of the inner triplets? s is left out (reference pose, diagnostic only) in parts of the out zone."""
import sys; sys.path.insert(0, '/mnt/project-files/why_three_20261228/code'); from why3 import *
def h(name):
    c, c22, V, V22 = setup(); U, X0, Tr = load(name, 'data'); t = [np.interp(X0[:, 0], Tr[:, 0], Tr[:, k]) for k in (1, 2, 3)]; dx, dy = t[0]-kern.AX, t[1]-kern.AY; rel = (np.rad2deg(np.arctan2(-dy, -dx)-t[2])+180) % 360-180; o = np.abs(dx) >= 1.65; F = np.abs(rel) < 90; g = kern.cfg(c22); mk = lambda v: {**g, 'ss': c22['ks']*c22['vs'], 'prof': np.concatenate([v, np.gradient(v, KNOT, axis=1)]), 'lo': KNOT[0], 'hi': KNOT[-1]}; R = []
    for n, m in (('all s', o & False), ('no front, out zone', o & F), ('no rear, out zone', o & ~F), ('no s, out zone', o)):
        X = X0.copy(); X[m, 1] = np.nan; kern._IN[name] = (U, X, Tr); q = np.median(kern.run(name, [mk(V[s]) for s in I3+E3]+[mk(V22)])['head'], 1); R.append(dict(drive=name, cut=n, share=m.mean(), I=np.median(q[:9]), E=np.median(q[9:21]), all22=q[21]))
    return R
if __name__ == '__main__':
    with Pool(4) as p: d = pd.DataFrame(sum(p.map(h, [j[0] for j in JOBS[:8]], chunksize=1), []))
    d.to_csv('/mnt/project-files/psi0_cause_20261228/results/drop.csv', index=False); print(d.pivot(index='cut', columns='drive', values='I').assign(mean=lambda t: t.mean(axis=1)).round(2).to_string()); print(d.groupby('cut')[['share', 'I', 'E', 'all22']].mean().round(3).to_string()); print(d.pivot(index='cut', columns='drive', values='share').round(2).to_string())
