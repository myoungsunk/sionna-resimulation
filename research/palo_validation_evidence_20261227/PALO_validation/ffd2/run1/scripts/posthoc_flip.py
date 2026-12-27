"""사후 진단(판정에 쓰지 않음): 앵커·태그 안테나를 각각 180도 돌린 네 조합의 0도 잔차. 중복 전부 제거. -> out/posthoc_flip*.csv"""
import os; os.environ.setdefault('PALO_COND', 'A')
import bank, rtpost
from rtpost import rz, segments, channel, fp_obs
import obs as O, numpy as np, pandas as pd, sys
from concurrent.futures import ProcessPoolExecutor
TURN = [0, 180]
def init(k): bank.use(k); rtpost.init(257)
def one(j):
    f, y = j; g = rtpost.G; s = segments(f, g['bins']); o = []; A0 = np.diag([1., -1., -1.])
    for a in TURN: rtpost.ANCHOR_ROT = A0@rz(a); h = channel(s, g['banks'], [rz(y+b) for b in TURN], 257)[:, 3, :, :, 0]; p, m, i = fp_obs(h); o.append((m-p)/(m+p))
    rtpost.ANCHOR_ROT = A0; return np.array(o)      # (앵커 회전, 태그 회전)
if __name__ == '__main__':
    R = pd.read_csv(bank.RUN/'out/resid_slots.csv.gz'); L, Zn = [], []
    for k in ('old', 'new'):
        for w in ('loop', 'bz'):
            t, d = O.poses(w); z = np.load(bank.CACHE[k]/f'obs_{w}.npz')
            with ProcessPoolExecutor(6, initializer=init, initargs=(k,)) as ex: S = np.array(list(ex.map(one, [(t/f, y) for f, y in zip(d.trace_file, d.yaw_deg)], chunksize=10)))
            np.savez(bank.CACHE[k]/f'flip_{w}.npz', S=S, trace_file=d.trace_file.values.astype(str))
            assert np.abs(S[:, 0, 0]-z['s'][:, 0, 3]).max() < 1e-12
            for r in (['Loop'] if w == 'loop' else ['Zigzag', 'B']):
                q = R[(R.route == r) & R.both]; i = np.flatnonzero(d.run == {'Zigzag': 'C2'}.get(r, r)); T = d.t_mono_s.values[i]; j = i[np.abs(T[None]-q.t.values[:, None]).argmin(1)]
                for a in (0, 1):
                    for b in (0, 1):
                        e = q.s_meas.values-S[j, a, b]; L.append(dict(bank=k, route=r, anchor_turn=TURN[a], tag_turn=TURN[b], n=len(e), mean=e.mean(), rmse=np.sqrt((e**2).mean()), mae=np.abs(e).mean())); Zn += [dict(L[-1], zone=n, n=int(c.sum()), mean=e[c].mean(), rmse=np.sqrt((e[c]**2).mean()), mae=np.abs(e[c]).mean()) for n in ('near', 'mid', 'far') for c in [(q.zone == n).values]]
    T = pd.DataFrame(L); T.to_csv(bank.RUN/'out/posthoc_flip.csv', index=False, float_format='%.5g'); pd.DataFrame(Zn).to_csv(bank.RUN/'out/posthoc_flip_zone.csv', index=False, float_format='%.5g'); print(T.pivot(index=['bank', 'anchor_turn', 'tag_turn'], columns='route', values=['rmse', 'mae', 'mean']).round(3).to_string()); print(pd.DataFrame(Zn).pivot(index=['bank', 'anchor_turn', 'tag_turn'], columns=['route', 'zone'], values='rmse').round(3).to_string())
