"""G7 용 RT 첫 경로 전력: 0도와 45도 둘레 ±2.5, ±5도. 태그 제자리 회전 = 태그 각도 변경이라 기하 trace 를 그대로 쓴다. 인자: 경로 조각번호 조각수 일꾼수"""
import sys; from gen import *; import rtpost as R
GA = [-5, -2.5, 2.5, 5, 40, 42.5, 47.5, 50]
def table(r):
    lp = r == 'Loop'; T = V/'stage2/loop_rt/trace' if lp else V.parent/'research/pol_heading_causal_20261221/P4/server_trace/rt1/trace'; P_ = pd.read_csv(T/'LOOP_POSES.csv' if lp else T.parents[1]/'DYNAMIC_8RUNS_POSES.csv')
    if 'trace_file' not in P_: P_['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(P_))]
    return T, P_[P_.run == {'Zigzag': 'C2'}.get(r, r)].reset_index(drop=True)
def one(j):
    path, yaw = j; seg = R.segments(path, R.G['bins']); H = R.channel(seg, R.G['banks'], [R.rz(yaw)@R.rz(g) for g in GA], 257)[:, 3, :, :, 0]; pa, pb, _ = R.fp_obs(H); return pb, pa
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    r, k, n, w = sys.argv[1], *map(int, sys.argv[2:]); T, d = table(r); i = np.array_split(np.arange(len(d)), n)[k]
    with ProcessPoolExecutor(w, initializer=R.init, initargs=(257,)) as ex: o = list(ex.map(one, [(T/f, y) for f, y in zip(d.trace_file[i], d.yaw_deg[i])], chunksize=5))
    np.savez(G/f'cache/g7_{r}_{k}.npz', i=i, t=d.t_mono_s.values[i], A=np.stack([a for a, _ in o]), B=np.stack([b for _, b in o]), ga=GA)
