"""영점 오차용 RT 첫 경로 전력: 기존 trace 를 각도+z 로 후처리한다(새 RT 없음). 인자: 일꾼수 [자세 수 제한]"""
import sys; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[2]/'gen/scripts'))
from gen import *; import rtpost as R; from g7rt import table
GAM = [0, 22.5, -22.5, 45]; ZETA = [-2, -1, -.5, .5, 1, 2]; TG = [0, -22.5]+[g+z for g in GAM for z in ZETA]
def one(j):
    path, yaw = j; seg = R.segments(path, R.G['bins']); H = R.channel(seg, R.G['banks'], [R.rz(yaw)@R.rz(g) for g in TG], 257)[:, 3, :, :, 0]; return R.fp_obs(H)      # (LP+45, LP-45, tap)
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else None
    with ProcessPoolExecutor(int(sys.argv[1]), initializer=R.init, initargs=(257,)) as ex:
        for r in ('Zigzag', 'B', 'Loop'):
            T, d = table(r); d = d[:lim]; o = list(ex.map(one, [(T/f, y) for f, y in zip(d.trace_file, d.yaw_deg)], chunksize=5)); a, b, t = (np.stack([v[k] for v in o]) for k in range(3))
            if lim is None: np.savez(G.parent/f'explore/cache/z_{r}.npz', t=d.t_mono_s.values, PA=a, PB=b, tap=t, tags=TG)
            lp = r == 'Loop'; z = np.load(V/f"stage2/post/out/{'loop' if lp else 'bz'}/obs.npz"); n = np.isin(z['trace_file'], d.trace_file.values.astype(str)); assert (z['trace_file'][n] == d.trace_file.values).all()
            e = max(np.nanmax(np.abs(db(x[:, :2])-db(z[k][n][:, [0, TAGS.index(-22.5)], FP]))) for x, k in ((a, 'PA'), (b, 'PB'))); print(r, len(d), a.shape, '0, -22.5도 재계산 차이 dB', e, 'tap', t.shape, flush=True); assert e < 1e-9
