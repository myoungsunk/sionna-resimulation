"""후보 앵커 trace -> 태그 0, +22.5도의 첫 경로 포트 전력과 초과거리. 인자: 앵커 trace폴더 일꾼수. 결과: ../cache/pw_<앵커>.npz (행 = position_idx)"""
import hashlib, sys
from pathlib import Path
import numpy as np, pandas as pd
V = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(V/'stage2/post/scripts')); import rtpost as R
src = Path(R.__file__).read_text(encoding='utf-8'); old = "assert los.sum() == 1 and pr[:, los].all()"; assert src.count(old) == 1
i, j = src.index('def segments('), src.index('def channel('); exec(src[i:j].replace(old, "assert los.sum() <= 1 and pr[:, los].all()"), R.__dict__)      # 가린 자세에는 직접파가 없다
TG = [0, 22.5]
def one(a):
    path, want, yaws, dist = a; b = path.read_bytes(); assert hashlib.sha256(b).hexdigest() == want, path; seg = R.segments(path, R.G['bins']); H = R.channel(seg, R.G['banks'], [R.rz(y)@R.rz(g) for y in yaws for g in TG], 257)[:, 3, :, :, 0]; pa, pb, tap = R.fp_obs(H)
    return pa.reshape(-1, 2), pb.reshape(-1, 2), tap.reshape(-1, 2), min(s[1].min() for s in seg)*R.C0-dist, bool((seg[0][4][:, 0] > 0).any())
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    c, T, n = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]); d = pd.read_csv(V/'stage5/rt/ALL_POSES.csv'); A = pd.read_csv(V/'stage5/rt/placement_log.csv').set_index('anchor_id').loc[c, ['x_m', 'y_m', 'z_m']].astype(float).values
    want = {l.split()[1].split('/')[-1]: l.split()[0] for l in (V/f'stage5/rt/out/{c}_SERVER_SHA256SUMS').read_text().splitlines()}; g = d.groupby('position_idx'); J = [(T/f'position_{k:05d}.npz', want[f'position_{k:05d}.npz'], q.yaw_deg.values, float(np.linalg.norm(q[['x_map_m', 'y_map_m', 'z_m']].values[0]-A))) for k, q in g]; ix = np.concatenate([q.index.values for _, q in g])
    with ProcessPoolExecutor(n, initializer=R.init, initargs=(257,)) as ex: o = list(ex.map(one, J, chunksize=10))
    m = [len(v[0]) for v in o]; f = lambda k: np.concatenate([v[k] for v in o])[np.argsort(ix)]; h = lambda k: np.repeat([v[k] for v in o], m)[np.argsort(ix)]
    np.savez(V/f'stage5/est/cache/pw_{c}.npz', LPp=f(0), LPm=f(1), tap=f(2), excess=h(3), los=h(4), run=d.run.values.astype(str), t=d.t_mono_s.values, tags=TG); print(c, len(d), '가시선', h(4).sum(), '초과거리 최대', h(3).max(), '최소', h(3).min(), flush=True)
