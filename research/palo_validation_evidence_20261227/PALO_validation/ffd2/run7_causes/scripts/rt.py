"""후보 8. 저장된 RT 추적 8개 주행으로 직접파·전체 채널(중복 제거). -> cache/rt_<ffd>_<fix>.npz  H (자세, [직접파, 전체], 65 주파수, 포트)"""
import bank, rtpost, numpy as np, pandas as pd, time
from concurrent.futures import ProcessPoolExecutor
D = bank.V.parent/'research/pol_heading_causal_20261221/P4/server_trace'
def init(k): bank.use(k); rtpost.init(257)
def one(j): g = rtpost.G; return rtpost.channel(rtpost.segments(D/'rt1/trace'/j[0], g['bins']), g['banks'], [rtpost.rz(j[1]+bank.TURN[j[2]])], 257)[0][[0, 3], ::4, :, 0].astype(np.complex64)
if __name__ == '__main__':
    T = pd.read_csv(D/'DYNAMIC_8RUNS_POSES.csv')
    for k, n in (('old', 'old_0'), ('new', 'new_0'), ('oldH', 'old_1'), ('newH', 'new_1')):
        t = time.time(); bank.verify(k)
        with ProcessPoolExecutor(14, initializer=init, initargs=(k,)) as ex: H = np.array(list(ex.map(one, [(f'position_{i:05d}.npz', y, k) for i, y in enumerate(T.yaw_deg)], chunksize=20)))
        np.savez(bank.RUN/f'cache/rt_{n}.npz', H=H, run=T.run.values.astype(str), txn=T.txn.values); print(k, H.shape, round(time.time()-t), flush=True)
