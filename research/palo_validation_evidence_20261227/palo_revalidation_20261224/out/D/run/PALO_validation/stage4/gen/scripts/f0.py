"""0도 기준 재현: 고치지 않은 ekf.run + 실측 입력. stage3/scripts/f0.py 의 one() 을 그대로 부르고 stage4 아래에만 쓴다."""
import sys, json
from pathlib import Path
V = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(V/'stage3/scripts'))
from f0 import one, A, GUIDE
from concurrent.futures import ProcessPoolExecutor
if __name__ == '__main__':
    ref = json.loads((A/'results/receipt.json').read_text())['runs']; bad = 0; L = ['route,arm,median_rmse_deg,guide,diff_vs_original,gates_equal,ok']
    with ProcessPoolExecutor(6) as ex:
        for r, a, p, tr, c in ex.map(one, [(r, a) for r in GUIDE for a in ('H1', 'H2')]):
            m = p.head_rmse.median(); g = GUIDE[r][int(a[1])]; R = ref[f'{r}_{a}']; ok = round(m, 2) == g and c['gates'] == R['gates_sha256']; bad += not ok
            L.append(f"{r},{a},{m:.12f},{g},{m-R['median_heading_rmse_deg']:.1e},{c['gates'] == R['gates_sha256']},{ok}"); print(L[-1], flush=True)
    (V/'stage4/gen/out/f0.csv').write_text('\n'.join(L)); sys.exit(bad)
