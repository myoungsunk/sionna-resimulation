"""독립 점검. 인자: run.py --out 폴더. 1) observations.csv.gz 만으로 지표 1/2/3/5 를 다른 코드로 다시 계산해 metrics.csv 와 비교.
2) trace 폴더를 둘째 인자로 주면 P4 의 별도 합성 코드(p4lib.path_channels, 패턴 보간 구현이 다름)로 48자세 × 13각의 H 를 만들어 s 비교 (중복 제거 전후)."""
import sys, warnings; warnings.filterwarnings('ignore', category=__import__('pandas').errors.PerformanceWarning)
from pathlib import Path
import numpy as np, pandas as pd
o = Path(sys.argv[1]); D = pd.read_csv(o/'observations.csv.gz', keep_default_na=False, na_values=['']); M = pd.read_csv(o/'metrics.csv', keep_default_na=False).set_index(['route', 'proc', 'dup', 'tag_deg']); D = D[D.in_analysis]
w = 0.; Z = D[D.tag_deg == 0].set_index(['route', 'proc', 'dup', 't'])
for key, g in D.groupby(['route', 'proc', 'dup', 'tag_deg']):
    m = M.loc[key]; e = g.s-g.s_direct_model; a = Z.loc[key[:3]].loc[g.t]; J = ((g.s_yaw_plus-g.s_yaw_minus)/np.radians(1)+g.q_model-g.hpsi_model)**2/g.R; b = J.groupby(g.t//60)
    v = dict(rms_e=(e**2).mean()**.5, pull_deg=np.degrees((g.q_model*e/g.R).sum()/(g.q_model**2/g.R).sum()), J_mean=J.mean(), Jdir_mean=(g.q_model**2/g.R).mean(), J_p05=J.quantile(.05), J_min60=b.mean()[b.size() >= 30].min(),
             drop10_either_pct=100*(((g.P_A_dB.values-a.P_A_dB.values) < -10) | ((g.P_B_dB.values-a.P_B_dB.values) < -10)).mean())
    for k, x in v.items(): w = max(w, abs(x-float(m[k]))/max(1e-3, abs(x))); assert abs(x-float(m[k])) <= 2e-4*max(1e-1, abs(x)), (key, k, x, m[k])
print('metrics.csv 재계산: 행', len(M), '최대 상대차', w)
if len(sys.argv) > 2:
    sys.path.insert(0, r'D:\SLAM_bot\research\pol_heading_causal_20261221\P4\code'); import p4lib as P4, paths_core as C; sys.path.insert(0, str(Path(__file__).parent)); from rtpost import fp_obs, duplicates, TAGS
    T = Path(sys.argv[2]); U = D[(D.tag_deg == 0) & (D.proc == 'direct')]; U = U.iloc[np.linspace(0, len(U)-1, 48).astype(int)]; bk = P4.bank(); S = D.set_index(['trace_file', 't', 'proc', 'dup', 'tag_deg']).s; x = 0.
    for r in U.itertuples():
        t = P4.load_trace(T/r.trace_file); h = P4.path_channels(bk, t, r.yaw_deg+np.array(TAGS)); dup = duplicates(t['tau'], t['ev'], t['ob'], t['present'])
        for n, k in (('dup_kept', dup | True), ('dup1_removed', ~(dup & ((t['ev'] != 0).sum(1) == 1))), ('dup_removed', ~dup)):
            a, b, _ = fp_obs(h[k].sum(0)); x = max(x, np.abs((b-a)/(a+b)-np.array([S[r.trace_file, r.t, 'first', n, g] for g in TAGS])).max())
    print('P4 합성 코드와 첫 경로 s 최대 차 (48자세 × 13각 × 3)', x); assert x < 1e-4
