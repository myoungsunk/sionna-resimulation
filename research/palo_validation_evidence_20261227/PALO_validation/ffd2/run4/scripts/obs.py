"""실물 방향·포트의 관측. PALO_BANK = newH | oldH. -> cache/<해시>_tag180_anchor180_ports/obs_{loop,bz}.npz"""
import bank
from rtpost import *
R1 = REPO/'research/pol_heading_causal_20261221/P4/server_trace'
def poses(k):
    lp = k == 'loop'; t = V/'stage2/loop_rt/trace' if lp else R1/'rt1/trace'; p = pd.read_csv(t/'LOOP_POSES.csv' if lp else R1/'DYNAMIC_8RUNS_POSES.csv')
    if 'trace_file' not in p: p['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(p))]
    return t, pd.concat([p[p.run == r] for r in (['Loop'] if lp else ['B', 'C2'])], ignore_index=True)
if __name__ == '__main__':
    K = bank.NAME; B = K[:3]; assert K in ('newH', 'oldH'); bank.verify(K); L = []; ex = bank.ANCHOR[K]@np.array([1., 0, 0]), bank.ANCHOR[K]@np.array([0, 0, 1.]); print('앵커 커넥터(+x) 방향', ex[0], '패치 면(+z) 방향', ex[1], 'det', np.linalg.det(bank.ANCHOR[K])); assert (ex[0] == [-1, 0, 0]).all() and (ex[1] == [0, 0, -1]).all()
    Z = {}
    for k in ('bz', 'loop'):
        t, d = poses(k); z = Z[k] = synth(t, d, tags=[180], workers=12); np.savez_compressed(bank.CACHE[K]/f'obs_{k}.npz', trace_file=d.trace_file.values.astype(str), run=d.run.values.astype(str), t=d.t_mono_s.values, bank=str(s1.BANK), sha=bank.SHA[K], tag_turn=180, anchor_rot=bank.ANCHOR[K], first='LP_minus45', second='LP_plus45', **z)
