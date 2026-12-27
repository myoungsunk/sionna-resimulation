"""포트 확인. 뱅크를 맞바꾸지 않고 네 전력 P(수신|송신)를 이름대로 꺼내 s 를 계산한다. -> cache/ports_{old,new}_{loop,bz}.npz, out/port_check.csv, out/port_sign.csv
q[t, r]: t = 송신 포트, r = 수신 포트, 0 = LP+45, 1 = LP-45."""
import os; os.environ.setdefault('PALO_COND', 'H')
import bank, rtpost, obs as O, sys, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
CO = [('+45', 'A=-45'), ('+45', 'A=+45'), ('-45', 'A=-45'), ('-45', 'A=+45')]      # (앵커 송신, 로그 A 의 태그 포트). 첫째 = F, 넷째 = H
def init(k): bank.use(k); rtpost.init(257)
def one(j):
    f, y = j; g = rtpost.G; H = rtpost.channel(rtpost.segments(f, g['bins']), g['banks'], [rtpost.rz(y+180)], 257, tx=(0, 1))[0, 3]; q = np.array([rtpost.fp_obs(H[..., t])[:2] for t in (0, 1)])
    s = []
    for tx, a in CO: t = 0 if tx == '+45' else 1; A = 0 if a == 'A=+45' else 1; s.append((q[t, A]-q[t, 1-A])/(q[t, A]+q[t, 1-A]))
    return s
if __name__ == '__main__':
    C, L = [], []
    for k in ('new', 'old'):
        bank.use(k+'F'); assert bank.s1.sub is bank._sub      # 맞바꾸지 않은 상태
        for w in ('loop', 'bz'):
            t, d = O.poses(w)
            with ProcessPoolExecutor(12, initializer=init, initargs=(k+'F',)) as ex: S = np.array(list(ex.map(one, [(t/f, y) for f, y in zip(d.trace_file, d.yaw_deg)], chunksize=10)))
            np.savez(bank.RUN/f'cache/ports_{k}_{w}.npz', S=S, trace_file=d.trace_file.values.astype(str), run=d.run.values.astype(str), t=d.t_mono_s.values)
            zF, zH = (np.load(bank.CACHE[k+c]/f'obs_{w}.npz') for c in 'FH'); sF, sH = zF['s'][:, 0, 3], zH['s'][:, 0, 3]
            for r in dict.fromkeys(d.run):
                i = (d.run == r).values; m = lambda v: np.abs(v[i]).max(); f, h = S[i, 0], S[i, 3]; C.append(dict(bank=k, run=r, n=int(i.sum()), H_vs_named=m(sH-S[:, 3]), F_vs_named=m(sF-S[:, 0]), tag_swap_antisym=max(m(S[:, 0]+S[:, 1]), m(S[:, 2]+S[:, 3])), H_vs_F_max=m(sH-sF)))
                L.append(dict(bank=k, run=r, n=int(i.sum()), corr=np.corrcoef(f, h)[0, 1], mean_F=f.mean(), mean_H=h.mean(), rms_F=np.sqrt((f**2).mean()), rms_H=np.sqrt((h**2).mean()), same_sign=np.mean(np.sign(f) == np.sign(h)), rms_diff=np.sqrt(((f-h)**2).mean())))
    C, L = pd.DataFrame(C), pd.DataFrame(L); C.to_csv(bank.RUN/'out/port_check.csv', index=False); L.to_csv(bank.RUN/'out/port_sign.csv', index=False, float_format='%.5g'); print(C.T.to_string()); print(L.round(3).to_string()); sys.exit(int(C[['H_vs_named', 'F_vs_named', 'tag_swap_antisym']].max().max() > 1e-12))
