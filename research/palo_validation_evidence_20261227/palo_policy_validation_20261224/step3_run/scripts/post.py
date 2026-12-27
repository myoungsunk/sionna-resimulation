"""회수한 trace -> 0° 포트 전력 -> R0/R1 관측 -> 정책 5종 재생과 1초 격자 채점.
python -B post.py <경로 ...> [--trace 폴더] [--train Loop B --plevel 4 --rlevel 2] . PALO_validation 아래에는 쓰지 않는다."""
import argparse, json, platform, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.dont_write_bytecode = True
B = Path(__file__).resolve().parents[1]; V = B.parents[2]/'PALO_validation'; sys.path[:0] = [str(B.parent/'step1/scripts'), str(V/'stage4/gen/scripts')]
import hashlib
import policy, gen
import numpy as np, pandas as pd
R0_RANGE_SD, NSET = .06, 20        # 07쪽 간이 시험의 거리 잡음, 05쪽·10쪽의 관측 20벌
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

def r0(route, src, i):
    """R0: 검출된 RT 쌍의 s를 그대로, 거리는 C6 모델 + 고정 백색 잡음. 벌마다 거리 잡음만 다르다."""
    q = gen.slots(route, src[2]); a, b, tap0, filled = gen.power(route, 0, *src); ok = np.isfinite(a) & np.isfinite(b) & ~tap0; m = 10**(np.stack([a, b])/10)
    r = gen.M4.hr(q.x.values, q.y.values)[0]+np.random.default_rng([i, 20261224]).standard_normal(len(q))*R0_RANGE_SD
    return pd.DataFrame(dict(txn=q.txn, t=q.t, x=q.x, y=q.y, yaw=q.yaw, pA_dbm=np.where(ok, a, np.nan), pB_dbm=np.where(ok, b, np.nan), s=np.where(ok, (m[0]-m[1])/(m[0]+m[1]), np.nan), range_m=np.where(q.txn % 2 == 0, r, np.nan), missing_code=np.where(ok, '', 'FIRST_TAP_UNDETECTED'), range_code=np.where(q.txn % 2 == 0, '', 'NOT_A_LEG'), rt_filled=filled))

def job(j):
    key, inp, X, pol = j
    with np.load(inp) as f: z = {k: f[k] for k in f.files}
    r = policy.replay(z, pol, X); m, g = policy.grid_score(r, z); assert r['n_empty'] == 0
    return [dict(**key, policy=pol, seed=s, **{k: v[n] for k, v in m.items()}, **{k: int(v[n]) for k, v in r['counts'].items()}, n_range=r['n_r'], scored=g['scored']) for n, s in enumerate(policy.base.SEEDS)]

def prepare(route, poses, trace, inputs, c, work, out):
    """새 경로 하나의 전력과 관측. 캐시는 자세 표와 trace 내용의 해시로 나눠 명세가 바뀌면 다시 계산한다."""
    P = pd.read_csv(poses, float_precision='round_trip'); P = P[P.run == route]; assert len(P); T = {f: sha(Path(trace)/f) for f in sorted(P.trace_file.unique())}
    with np.load(inputs) as f: Tr, X, txn, U, win = (f[k] for k in ('Tr', 'X', 'txn', 'U', 'win'))
    assert np.array_equal(txn, P.txn) and np.array_equal(X[:, 0], P.t_mono_s) and np.isnan(X[:, 1:]).all()
    for c_, v, o in ((1, P.x_map_m, 2.0476936631970295), (2, P.y_map_m, .00571432716697462), (3, P.yaw_rad, 0)): assert np.abs(np.interp(P.t_mono_s, Tr[:, 0], Tr[:, c_])-(v-o)).max() < 1e-6, 'Tr 와 자세 표가 다르다'
    h = hashlib.sha256((P.to_csv()+json.dumps(T)).encode()).hexdigest()[:12]; g = work/f'{route}_{h}'; (g/'cache').mkdir(parents=True, exist_ok=True); pc = g/'poses.csv'; P.to_csv(pc, index=False, float_format='%.17g')
    gen.G = g; src = (str(pc), str(trace), str(inputs)); a, b, tap0, filled = gen.power(route, 0, *src); assert not filled.any()
    out.mkdir(parents=True, exist_ok=True); pd.DataFrame(dict(txn=txn, t=X[:, 0], x_map_m=P.x_map_m.values, y_map_m=P.y_map_m.values, yaw_deg=P.yaw_deg.values, trace_file=P.trace_file.values, rt_pA_db=a, rt_pB_db=b, first_tap_undetected=tap0)).to_csv(out/f'{route}_port_power.csv', index=False)
    S = {('R0', i): r0(route, src, i) for i in range(NSET)} | {('R1', i): gen.generate(route, 0, i, c, gen.BASE, src) for i in range(NSET)}
    for (k, i), o in S.items(): assert np.array_equal(o.t, X[:, 0]) and np.array_equal(o.txn, txn); o.to_csv(out/f'{route}_{k}_{i:02d}.csv.gz', index=False, float_format='%.17g')
    return [(dict(route=route, condition=k, set=i), str(inputs), gen.xrows(o), p) for (k, i), o in S.items() for p in policy.POLICIES], dict(trace=T, poses=sha(poses), inputs=sha(inputs), missing={f'{k}_{i:02d}': o.missing_code[o.missing_code != ''].value_counts().to_dict() for (k, i), o in S.items()})

def main(routes, trace, poses, plans, train, plevel, rlevel, work, out):
    c = gen.fit(tuple(train), plevel, rlevel); J, qa = [], {}
    for r in routes: j, qa[r] = prepare(r, poses, trace, Path(plans)/f'{r}_inputs.npz', c, Path(work), Path(out)); J += j
    with ProcessPoolExecutor(6) as ex: D = pd.DataFrame([x for r in ex.map(job, J, chunksize=8) for x in r])
    D.to_csv(Path(out)/'by_seed.csv', index=False); K = D.pivot_table(index=['route', 'condition', 'set', 'seed'], columns='policy', values='head_rmse'); L = []
    for a, b in (('fixed', 'both'), ('fixed', 'turn'), ('turn', 'both')): L.append((K[a]-K[b]).groupby(['route', 'condition', 'set']).median().rename(f'{a}-{b}'))
    pd.concat(L, axis=1).to_csv(Path(out)/'paired_by_set.csv')
    qa = dict(routes=qa, fit=dict(train=list(train), plevel=plevel, rlevel=rlevel), python=platform.python_version(), numpy=np.__version__, code={p.name: sha(p) for p in (Path(__file__), Path(policy.__file__), Path(gen.__file__), V/'stage2/post/scripts/rtpost.py', V/'stage4/gen/out/meas_txn.csv')}, banks={n: sha(V.parent/f'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/{n}_bank.npz') for n in ('LP_plus45', 'LP_minus45')})
    (Path(out)/'qa.json').write_text(json.dumps(qa, indent=1, ensure_ascii=False), encoding='utf-8'); return D

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('routes', nargs='+'); p.add_argument('--trace', default=str(B/'rt/C0/trace')); p.add_argument('--train', nargs=2, default=['Loop', 'B']); p.add_argument('--plevel', type=int, default=4); p.add_argument('--rlevel', type=int, default=2); p.add_argument('--out', default=str(B/'out/run'))
    a = p.parse_args(); D = main(a.routes, a.trace, B/'server/ALL_POSES.csv', B/'plans', a.train, a.plevel, a.rlevel, B/'work', a.out); print(D.groupby(['route', 'condition']).size().to_string())
