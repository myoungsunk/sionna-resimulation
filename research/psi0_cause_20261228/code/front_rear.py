"""Per-station front/rear difference with a station bootstrap, and front/rear axes of every robot-side RT candidate (body.py)."""
from scan import *
K = np.load('/home/user/w/cause/k.npz'); wr = lambda a: (a+180) % 360-180; psi = PO.psi_deg.values; rel = wr(np.where(DX < 0, 0., 180.)-psi); F = np.abs(rel) < 90; out = np.abs(DX) >= 1.65; ST = PO.station.values
q = 2*np.deg2rad(psi); X = np.c_[np.ones(len(q)), np.cos(q), np.sin(q)]
ax = lambda s, m: np.rad2deg(np.arctan2(*np.linalg.lstsq(X[m], s[m], rcond=None)[0][[2, 1]]))/2
g_ = np.random.default_rng(0)
for n in ('rt stored', 'rt old confirmed'):
    for sd, sm in (('left', DX < 0), ('right', DX > 0)):
        u = np.unique(ST[out & sm]); 
        for h, hm in (('front', F), ('rear', ~F)):
            f = lambda S_: ax(MS2, M2)-ax(R2, M2)
            v = []
            for b in range(2001):
                pick = u if b == 0 else g_.choice(u, len(u)); i = np.concatenate([np.flatnonzero((ST == s) & hm) for s in pick]); c = lambda s: np.rad2deg(np.arctan2(*np.linalg.lstsq(X[i], s[i], rcond=None)[0][[2, 1]]))/2; v.append(wr(2*(c(MS)-c(K[n])))/2)
            print(n, sd, h, 'measured-RT axis %.1f  95%% station bootstrap [%.1f, %.1f]' % (v[0], *np.percentile(v[1:], [2.5, 97.5])), 'rms s %.2f' % np.sqrt(np.mean((MS-K[n])[out & sm & hm]**2)))
o = np.load('/home/user/w/cause/body_s.npy'); nm = pd.read_csv('/mnt/project-files/psi0_cause_20261228/results/body.csv').cond[1:].tolist(); T = [(n, *[ax(s, out & a & b) for a in (DX < 0, DX > 0) for b in (F, ~F)]) for n, s in [('MEASURED', MS)]+list(zip(nm, o))]
d = pd.DataFrame(T, columns=['cond', 'L_front', 'L_rear', 'R_front', 'R_rear']); d['dist'] = np.sqrt(((d.iloc[:, 1:5]-d.iloc[0, 1:5])**2).astype(float).mean(axis=1)); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/front_rear_candidates.csv', index=False); print(d.round(1).to_string())
