"""F, A′ 의 포트 교환, 회전 합성, M0 항등식. -> out/repro.csv"""
import os; os.environ['PALO_COND'] = 'F'
import bank, rtpost, obs as O, sys, numpy as np, pandas as pd
from rtpost import rz, segments, channel, fp_obs
from concurrent.futures import ProcessPoolExecutor
GA = [0, 22.5, -20, 45]; DD = (0, -.5, .5)
def init(k): bank.use(k); rtpost.init(257)
def sym(j):
    f, y = j; g = rtpost.G; s = segments(f, g['bins']); R = [rz(y+d)@rz(a)@rz(180) for a in GA for d in DD]; h, w, u = (channel(s, *q)[:, 3, :, :, 0] for q in ((g['banks'], R, 257), (g['banks'][::-1], R, 257, (1,)), (g['banks'], [rz(y+d+a+180) for a in GA for d in DD], 257)))
    P, W, U = (np.stack(fp_obs(q)[:2]) for q in (h, w, u)); v = lambda p: ((p[1]-p[0])/(p[0]+p[1])).reshape(len(GA), 3); a, b, c = v(P), v(W), v(U); q = lambda s: (s[:, 2]-s[:, 1])/(2*np.deg2rad(.5)); return np.abs(a+b).max(), np.abs(q(a)+q(b)).max(), np.abs(q(a)**2-q(b)**2).max(), np.abs(P/U-1).max(), np.abs(a-c).max()
if __name__ == '__main__':
    P = [(t/f, y) for t, q in (O.poses('loop'), O.poses('bz')) for _, z in q.groupby('run') for f, y in list(zip(z.trace_file, z.yaw_deg))[::max(1, len(z)//100)][:100]]; L = []
    from gen import *
    for K, N in (('newF', 'F'), ('oldF', 'A′')):
        with ProcessPoolExecutor(12, initializer=init, initargs=(K,)) as ex: S = np.array(list(ex.map(sym, P, chunksize=5))).max(0)
        L += [(f'{N} 포트 교환: s, ds 부호, ds^2 최대차', f'{S[:3].max():.1e}', '<=1e-10', S[:3].max() <= 1e-10), (f'{N} Rz(ψ)Rz(γ)Rz(180) = Rz(ψ+γ+180): 전력 상대차, s 차', f'{S[3]:.1e}, {S[4]:.1e}', '<=1e-12', S[3:].max() <= 1e-12)]
        for r in ROUTES:
            _, _, c = observations(r); z = np.load(bank.CACHE[K]/f"obs_{'loop' if r == 'Loop' else 'bz'}.npz"); i = {f: q for q, f in enumerate(z['trace_file'])}; s0 = np.array([z['s'][i[f], 0, FP] if f else np.nan for f in c.trace_file]); m = inputs(r)['X'][:, 1]; w = np.abs(run(r, 'H2', s0+(m-s0), station(M4, 0))['rmse']-run(r, 'H2')['rmse']).max(); L.append((f'{N} {r} M0 항등식, 원본 H2 와 seed 별 최대차 deg', f'{w:.1e}', '<=1e-9', w <= 1e-9))
    L = pd.DataFrame(L, columns=['check', 'value', 'criterion', 'ok']); L.to_csv(bank.RUN/'out/repro.csv', index=False); print(L.to_string()); sys.exit(int(not L.ok.all()))
