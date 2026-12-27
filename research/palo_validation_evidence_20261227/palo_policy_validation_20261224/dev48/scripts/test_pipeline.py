"""RT 없는 연결 시험: dev00_P0F r00/r01 을 이미 추적된 Loop 위치로 옮겨 gen -> bridge -> replay, R0 까지 실행. 정책 성능은 출력하지 않는다. 명령행 gen.py 와 함수 호출이 같은지도 본다."""
import os, sys, tempfile, time
from pathlib import Path
import numpy as np, pandas as pd
H = Path(__file__).resolve().parents[1]; V = Path('D:/SLAM_bot/PALO_validation'); d = Path(tempfile.mkdtemp(dir=H/'work')); os.environ['PALO_DEV48'] = str(d); os.environ['PALO_TRACE'] = str(V/'stage2/loop_rt/trace')
import pipeline as p
if __name__ == '__main__':
    L = pd.read_csv(V/'stage2/loop_rt/trace/LOOP_POSES.csv', float_precision='round_trip').iloc[2400]; (d/'work/poses').mkdir(parents=True); (d/'obs/R1').mkdir(parents=True); (d/'obs/R0').mkdir()
    a = pd.read_csv(H/'work/poses/dev00_P0F.csv', float_precision='round_trip').assign(x_map_m=L.x_map_m, y_map_m=L.y_map_m, trace_file=L.trace_file); a.to_csv(d/'work/poses/dev00_P0F.csv', index=False, float_format='%.17g')
    for r in (0, 1):
        with np.load(H/f'work/routes/dev_r{r:02d}/dev00_P0F/input.npz') as f: z = {k: f[k].copy() for k in f.files}
        z['Tr'][:, 1], z['Tr'][:, 2] = L.x_map_m-2.0476936631970295, L.y_map_m-.00571432716697462; q = d/f'work/routes/dev_r{r:02d}/dev00_P0F'; q.mkdir(parents=True); np.savez_compressed(q/'input.npz', **z)
    cache = p.GEN/'cache/pw_dev00_P0F_0.npz'; assert not cache.exists(); p.JOBS = [(0, 'P0F', 0), (0, 'P0F', 1)]
    try:
        for f, j in ((p.r1, p.JOBS[0]), (p.r1, p.JOBS[1])): t = time.time(); f(j); print('gen', round(time.time()-t, 1))
        for j in p.JOBS: t = time.time(); p.replay('R1', j); print('bridge+replay', round(time.time()-t, 1))
        p.r0_all(); [p.replay('R0', j) for j in p.JOBS]; import gen
        o = gen.generate('dev00_P0F', 0, p.seed(0, 'P0F', 1), gen.fit(('Loop', 'B'), 4, 2), gen.BASE, (str(d/'work/poses/dev00_P0F.csv'), os.environ['PALO_TRACE'], str(p.inp(0, 'P0F', 1)))); c = pd.read_csv(d/'obs/R1/dev00_P0F_r01.csv', float_precision='round_trip'); assert np.array_equal(o.s, c.s, equal_nan=True) and np.array_equal(o.range_m, c.range_m, equal_nan=True)
        for k in ('R0', 'R1'): assert len(pd.read_csv(d/f'scores/{k}/dev00_P0F/r00/controls.csv')) == 60 and not (d/f'scores/{k}/dev00_P0F/r01/controls.csv').exists()
        print('PASS', p.seed(5, 'Z', 19))
    finally: cache.unlink(missing_ok=True)
