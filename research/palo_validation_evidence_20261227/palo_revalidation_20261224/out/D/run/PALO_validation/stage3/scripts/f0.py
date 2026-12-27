"""F0: 수정하지 않은 ekf.run 으로 H0/H1/H2 를 실행하고 원본 결과(중앙값, seed 배열, 게이트 해시)와 대조. B 는 심볼릭 링크 대신 stage3/cache/rootB 사본을 ROOT 로 쓴다."""
import sys, json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
V = Path(__file__).resolve().parents[2]; A = V/'stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'
sys.dont_write_bytecode = True; sys.path.insert(0, str(A/'c6_snapshot/code'))
import numpy as np, ekf
GUIDE = dict(Loop=(12.67, 40.35, 5.36), Zigzag=(6.51, 5.33, 2.03), B=(5.57, 11.68, 3.79))
def one(j):
    r, a = j
    if r == 'B': ekf.ROOT = V/'stage3/cache/rootB'; ekf.CONFIG['filter']['routes']['B'] = {}
    p, tr, c = ekf.run(r, a); return r, a, p, tr, c
if __name__ == '__main__':
    J = [(r, a) for r in GUIDE for a in ('H0', 'H1', 'H2')]; ref = json.loads((A/'results/receipt.json').read_text())['runs']; bad = 0
    with ProcessPoolExecutor(9) as ex:
        for r, a, p, tr, c in ex.map(one, J):
            m = p.head_rmse.median(); g = GUIDE[r]['H0 H1 H2'.split().index(a)]; R = ref[f'{r}_{a}']; ok = round(m, 2) == g; bad += not ok
            print(r, a, f'{m:.12f}', 'guide', g, 'OK' if ok else 'FAIL', 'vs original', f"{m-R['median_heading_rmse_deg']:.1e}", 'epochs', len(tr['t']) == R['epochs'], 'gates', c['gates'] == R['gates_sha256'], 'reject', c['rejected'], c['updates'])
            np.savez(V/f'stage3/cache/f0_{r}_{a}.npz', t=tr['t'], h=tr['h'], p=tr['p'], rmse=p.head_rmse.values)
    sys.exit(bad)
