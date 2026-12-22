"""P8 로더와 감싸개 점검: 옛 GT로 돌린 값이 저장된 기존 결과와 같은지. B·C2는 phase1, 짧은 6개는 phase2b. 저장소 루트에서: python -B check_loader.py"""
import os
for q in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[q] = '1'
from common import *
import multiprocessing as mp
W = {}; F5 = 'A_Bartlett_floor5'
def init(): W['fw'] = forward()
def job(a):
    run, arm, pol = a; d = load(run); tr, _ = replay(W['fw'], d, arm, policy=pol, elev=(.843, .305) if pol != F5 and run in DEV else ELEV); r = E.measured_seed_metrics(tr, d[2]); return *a, r.head_rmse_deg.median(), r.xy_rmse_cm.median(), int(r.n_txn.iloc[0])
if __name__ == '__main__':
    M = Path('meas_ffd_ekf_results'); o = pd.read_csv(M/'phase1_bc2_parallel/stageB_ekf_summary.csv'); o = o[(o.seg == 'full') & ~o.zupt & (o.init_err_deg == 0) & o.model.isin(['H0', 'H1', 'M0'])].set_index(['run', 'arm', 'policy'])
    f = pd.read_csv(M/'phase2b_final_check/phase2b_stageB_summary.csv'); f = f[~f.zupt & (f.init_err_deg == 0) & (f.obs_policy == 'Obs_None') & (f.range_mode == 'H2_AllZones') & (f.aggregation == 'recording')].set_index(['run', 'model'])
    J = [(r, a, p) for r in DEV for a, p in (('H0', 'NONE'), ('H1', 'NONE'), ('H2', 'P0_Fixed'), ('H2', 'A_Bartlett'))]+[(r, a, p) for r in RUNS for a, p in (('H0', F5), ('H2', F5))]; bad = 0
    with mp.Pool(8, init) as p:
        for *k, h, x, n in p.imap(job, J):
            s = (f.loc[(k[0], 'H0' if k[1] == 'H0' else 'M0')] if k[2] == F5 else o.loc[tuple(k)])[['head_rmse_deg', 'xy_rmse_cm', 'n_txn']].to_numpy(float); ok = np.allclose((h, x, n), s, rtol=1e-9, atol=0); bad += not ok; print(*k, h, x, n, 'saved', *s, 'OK' if ok else 'DIFF', flush=True)
    print('불일치', bad)
