"""P1(a): 태그 회전 Rz(yaw)@Rz(gamma) 와, 자세 yaw 를 yaw+gamma 로 준 것의 H·s 비교. B·C2 전 자세 × 13각."""
from rtpost import *
T = REPO/'research/pol_heading_causal_20261221/P4/server_trace'
def f(j):
    p, y = j; H = channel(segments(p, G['bins']), G['banks'], [rz(y)@rz(g) for g in TAGS]+[rz(y+g) for g in TAGS], 257)[..., 0]; a, b = H[:13], H[13:]
    s = [(lambda A, B, i: (B-A)/(A+B))(*fp_obs(h)) for h in (a, b)]
    return np.r_[(np.linalg.norm(a-b, axis=(2, 3))/np.linalg.norm(b, axis=(2, 3))).max(1), abs(s[0]-s[1]).max(1)]
if __name__ == '__main__':
    d = pd.read_csv(T/'DYNAMIC_8RUNS_POSES.csv'); k = np.flatnonzero(d.run.isin(['B', 'C2']))
    with ProcessPoolExecutor(8, initializer=init, initargs=(257,)) as ex: X = np.array(list(ex.map(f, [(T/f'rt1/trace/position_{i:05d}.npz', d.yaw_deg[i]) for i in k], chunksize=10)))
    o = pd.DataFrame(dict(tag_deg=TAGS, relH_max=X[:, :13].max(0), ds_max=X[:, 13:].max(0))); o.to_csv(POST/'out/p1a.csv', index=False); print(len(k), 'poses'); print(o.to_string()); sys.exit(0 if X.max() <= 1e-12 else 1)
