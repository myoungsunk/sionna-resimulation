"""H3 STAGE2의 원 함수(cell, prepare_priors)를 호출해 noise_pair L1 42셀만 다시 계산하고 원 셀 CSV와 비교한다.
원 main()은 git rev-parse를 요구하므로 부르지 않는다. 사용: python -B run_h3_noise_pair.py <H3 폴더> <새 출력 폴더>"""
import sys, json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
SRC, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(SRC))
import run_stage2 as s2
def main():
    h, r = s2.h, s2.r
    (OUT/'cells').mkdir(parents=True)
    p0 = h.c.check_inputs(); caches, _ = r.load_caches(p0)
    priors, _ = r.prepare_priors(p0, caches, OUT)
    tasks = [(c, 'noise_pair', 1, s, ch, *priors[(c['id'], 'noise_pair', 1, s)], caches[(c['id'], ch)]['s'], caches[(c['id'], ch)]['pose_ids'])
             for c in p0['cases'] for s in h.C['seeds'] for ch in ('los', 'full')]
    with ProcessPoolExecutor(4, initializer=s2.initialize, initargs=(p0, str(OUT))) as pool:
        res = list(pool.map(s2.cell, tasks))
    assert len(res) == 42 and all(x['status'] == 'PASS' for x in res), res
    rows = []
    for x in res:
        a, b = (pd.read_csv(d/'cells'/x['output']) for d in (OUT, SRC/'STAGE2_01'))
        diff = max(float(np.nanmax(np.abs(a[k]-b[k]))) for k in ('MAP_error_deg', 'prior_heading_error_deg'))
        rows.append(dict(case=x['case'], seed=x['seed'], channel=x['channel'], n=len(a), max_abs_diff_deg=diff,
                         DR=np.sqrt(np.mean(a.prior_heading_error_deg**2)), MAP=np.sqrt(np.mean(a.MAP_error_deg**2))))
    d = pd.DataFrame(rows); d.to_csv(OUT/'cell_rmse.csv', index=False)
    m = d.groupby('channel')[['DR', 'MAP']].mean()
    print(m); print('원 결과와 최대 차이(deg):', d.max_abs_diff_deg.max())
    print('LoS MAP<DR / MAP>DR 셀 수:', [(int((g.MAP < g.DR).sum()), int((g.MAP > g.DR).sum()), c) for c, g in d.groupby('channel')])
if __name__ == '__main__': main()
