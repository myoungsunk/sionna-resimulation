"""0도 관측(변형 7개) 계산: PALO_BANK=old|new python -B obs.py -> cache/<해시>/obs_{loop,bz}.npz"""
import bank
from rtpost import *
R1 = REPO/'research/pol_heading_causal_20261221/P4/server_trace'
def poses(k):
    lp = k == 'loop'; t = V/'stage2/loop_rt/trace' if lp else R1/'rt1/trace'; p = pd.read_csv(t/'LOOP_POSES.csv' if lp else R1/'DYNAMIC_8RUNS_POSES.csv')
    if 'trace_file' not in p: p['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(p))]
    return t, pd.concat([p[p.run == r] for r in (['Loop'] if lp else ['B', 'C2'])], ignore_index=True)      # stage2 run.py 의 저장 순서
if __name__ == '__main__':
    bank.verify(bank.NAME); want = s1.BANK
    for k in ('bz', 'loop'):
        t, d = poses(k); z = synth(t, d, tags=[0], workers=12); np.savez_compressed(bank.CACHE[bank.NAME]/f'obs_{k}.npz', trace_file=d.trace_file.values.astype(str), run=d.run.values.astype(str), t=d.t_mono_s.values, bank=str(want), sha=bank.SHA[bank.NAME], **z); print(bank.NAME, want, k, len(d), 'fail', {f: int((z['fail'][:, 0, 3] == f).sum()) for f in np.unique(z['fail'][:, 0, 3])}, flush=True)
