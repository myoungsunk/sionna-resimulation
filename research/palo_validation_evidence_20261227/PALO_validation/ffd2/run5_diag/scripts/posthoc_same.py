"""사후: 태그와 앵커에 같은 변형을 건 8가지의 RMSE 와 항등 대비 30초 블록 구간. -> out/posthoc_same.csv"""
import bank, obs as O, numpy as np, pandas as pd
VA = [(a, m) for m in (0, 1) for a in (0, 90, 180, 270)]; Q = pd.read_csv(bank.RUN4/'out/resid_slots.csv.gz'); L = []
for n in ('new', 'old'):
    for r in ('Loop', 'Zigzag', 'B'):
        w = 'loop' if r == 'Loop' else 'bz'; s = np.load(bank.RUN/f'cache/s64_{n}_{w}.npz')['s']; _, d = O.poses(w); i = np.flatnonzero(d.run == {'Zigzag': 'C2'}.get(r, r)); q = Q[(Q.route == r) & Q.both]; s = s[i[np.abs(d.t_mono_s.values[i][None]-q.t.values[:, None]).argmin(1)]]; e = (q.s_meas.values[:, None]-np.stack([s[:, k, k] for k in range(8)], 1))**2
        b = pd.DataFrame(e).assign(n=1.).groupby(q.blk.values).sum().values; g = np.random.default_rng(20261222).integers(0, len(b), (2000, len(b))); x = b[g].sum(1); z = np.sqrt(x[:, :8]/x[:, 8:]); h = np.sqrt(e.mean(0))
        for k, v in enumerate(VA): lo, hi = np.percentile(z[:, k]-z[:, 0], [2.5, 97.5]); L.append(dict(bank=n, rot=v[0], mirror=v[1], route=r, rmse=h[k], d=h[k]-h[0], lo=lo, hi=hi))
L = pd.DataFrame(L); L.to_csv(bank.RUN/'out/posthoc_same.csv', index=False, float_format='%.5g'); print(L.round(3).to_string())
