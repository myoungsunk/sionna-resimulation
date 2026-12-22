"""감사 표본 재실행: run_main.job을 그대로 부르되 출력만 scratch로."""
import os, sys
for q in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[q] = '1'
sys.path.insert(0, 'research/pol_heading_causal_20261221/P8/code')
import run_main as M, numpy as np, multiprocessing as mp
from pathlib import Path
SC = Path('research/pol_heading_causal_20261221/audit/P8_scratch/rerun'); SAVED = M.OUT
J = [(1.8,'A1_R19B','JTAPw'), (1.8,'A1_R19B','JTAP'), (1.8,'A1_R19B','UNB'), (2.3,'S2_R18','P1'), (2.3,'A2_R19B','SEP'), (2.3,'C2S_R20','SHUF'), (2.3,'A2_R20','B1'), (2.3,'C2','P2_1.5'), (2.3,'S1_R18','P4c'),
     (1.8,'A1_R19B','ORA_G'), (0.0,'S2_R18','P4'), (0.0,'A2_R19B','P5'), (1.8,'S2_R18','UNBs'), (0.0,'A1_R19B','B0'), (2.3,'B','B1'), (2.3,'S1_R18','P3')]
def init(): M.OUT = SC; M.init()
def job(a):
    M.job(a); m, r, arm = a; x = np.load(SC/f'{m}'/f'{r}__{arm}.npz'); y = np.load(SAVED/f'{m}'/f'{r}__{arm}.npz')
    bad = [k for k in set(x.files) | set(y.files) if k not in x.files or k not in y.files or not np.array_equal(x[k], y[k], equal_nan=x[k].dtype.kind == 'f')]
    return a, len(y.files), bad, float(np.sqrt(np.mean(x['head'].astype(float)**2)))
if __name__ == '__main__':
    with mp.Pool(4, init) as p:
        for r in p.imap_unordered(job, J): print(*r, flush=True)
    # UNB 합성 모델과 필터 모델이 같은 함수인지
    from common import *
    fw = forward(); d = load('S2_R18', 2.3); X, T = d[1], d[2]; g = gt(T, X.t.to_numpy()); a = fw.bank.q_map(to_map(g), V4_ANCHOR); b = model_cb(fw)(g[:, 0], g[:, 1], g[:, 2])[0]; print('q_map vs model_cb max|diff|', np.nanmax(np.abs(a-b)))
