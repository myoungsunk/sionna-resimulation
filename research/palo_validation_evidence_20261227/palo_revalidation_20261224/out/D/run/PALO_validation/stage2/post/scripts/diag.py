"""진단 (사전 기준 밖, 판정에 쓰지 않음). 인자: run.py 의 --out 폴더.
1) 직접파만의 s 를 첫 샘플 대신 대역 평균 전력으로 만들면 직접파 모델과 맞는가 -> 회전 구현과 처리 차이를 분리
2) 회전 끌림 = 처리 몫(직접파만의 첫 샘플 - 모델) + 다중경로 몫(모든 경로 - 직접파만). 같은 q, R 이라 정확히 더해진다."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
o = Path(sys.argv[1]); z = np.load(o/'obs.npz'); d = pd.read_csv(o/'observations.csv.gz', usecols=['route', 'R', 'in_analysis', 'tag_deg', 'proc', 't'], nrows=len(z['s']))
assert d.tag_deg.eq(0).all() and d.proc.eq('direct').all(); g = z['tags']; P = z['Pdir_tot']; st = (P[..., 1]-P[..., 0])/(P[..., 1]+P[..., 0]); rows = []; rms = lambda v: np.sqrt((v**2).mean(0))
for r in dict.fromkeys(d.route):
    a = (d.route == r).values; k = a & d.in_analysis.values; q, R = z['q_mod'][k], d.R.values[k][:, None]; pull = lambda e: np.degrees((q*e/R).sum(0)/(q*q/R).sum(0)); s, m = z['s'][k], z['s_mod'][k]
    t = pd.DataFrame(dict(route=r, tag_deg=g, rms_direct_total_vs_model=rms(st[a]-z['s_mod'][a]), max_direct_total_vs_model=np.abs(st[a]-z['s_mod'][a]).max(0), rms_direct_first_vs_model=rms(s[:, :, 0]-m), pull_processing=pull(s[:, :, 0]-m)))
    for v, n in ((1, 'dup_kept'), (2, 'dup1_removed'), (3, 'dup_removed')): t['pull_first_'+n] = pull(s[:, :, v]-m); t['pull_multipath_'+n] = pull(s[:, :, v]-s[:, :, 0]); t['rms_multipath_'+n] = rms(s[:, :, v]-s[:, :, 0])
    assert np.allclose(t.pull_first_dup_kept, t.pull_processing+t.pull_multipath_dup_kept); rows.append(t)
T = pd.concat(rows); T.to_csv(o/'diag_decomposition.csv', index=False, float_format='%.6g'); pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); print(T.round(5).to_string())
