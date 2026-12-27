"""사후: 다른 주행의 dB 잔차를 가장 가까운 자세로 옮겨 RT 전력에 더한 s + 실측 거리로 H2. 판정에 쓰지 않는다."""
from evalg import *
import shutil
from scipy.spatial import cKDTree
from concurrent.futures import ProcessPoolExecutor
def feat(q): return np.c_[q.x, q.y, np.cos(q.yaw)*.6, np.sin(q.yaw)*.6]
def one(j):
    r, o, k = j; q = slots(r); a, b, _, _ = power(r, 0); e = meas(o); x, y, _, _ = power(o, 0); e = e.assign(d=e.P_A-x-e.P_B+y)[e.s.notna().values]; d, i = cKDTree(feat(e)).query(feat(q)); m = 10**((a-b+k*e.d.values[i])/10); s = np.where(q.s.notna(), (m-1)/(m+1), np.nan)
    root = G/f'cache/roots/map_{r}_{k}'; shutil.rmtree(root, ignore_errors=True); (root/'inputs').mkdir(parents=True); shutil.copytree(A/'c6_snapshot/calibration', root/'calibration'); np.savez(root/f'inputs/{r}.npz', **{**inputs(r), 'X': np.c_[q.t, s, q.rng], 'txn': q.txn.values}); ekf.ROOT = root; ekf.CONFIG['filter']['routes']['B'] = {}
    v = ekf.run(r, 'H2')[0].head_rmse.median(); shutil.rmtree(root); return dict(route=r, source=o, what='다른 주행 잔차 이식' if k else 'RT 그대로', H2=v, s_resid_sd=np.nanstd(q.s-s), nearest_p90=np.percentile(d, 90))
if __name__ == '__main__':
    f0 = pd.read_csv(G/'out/f0.csv').set_index(['route', 'arm']).median_rmse_deg
    with ProcessPoolExecutor(4) as ex: T = pd.DataFrame(ex.map(one, [(r, o, k) for r, o in (('Loop', 'B'), ('B', 'Loop')) for k in (1, 0)]))
    T['real'] = [f0[r, 'H2'] for r in T.route]; T['tol'] = np.maximum(.5, .15*T.real); T.to_csv(G/'out/posthoc_map.csv', index=False, float_format='%.5g'); print(T.round(3).to_string())
