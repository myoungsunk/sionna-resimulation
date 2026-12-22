"""P8 보조 무대(BLOCK_C 시뮬, 높이차 2.20 m). 새 필터 실행 없음: P0에서 바이트 재현한 EKF 결과와 Track B v3 배포 FG 결과를 다시 집계. 단위는 조건(기하). 저장소 루트에서: python -B analyze_sim.py"""
import numpy as np, pandas as pd
from pathlib import Path
D = Path('research/pol_heading_causal_20261221'); O = D/'P8/results'; rng = np.random.default_rng(20261221); NB = 4000
def ci(v): v = np.asarray(v, float); i = rng.integers(0, len(v), (NB, len(v))); return v.mean(), *np.quantile(v[i].mean(1), [.025, .975])
# EKF: 3-상태, 7조건 x seed 3. los = 다중경로 없음 = 무편향 기준
e = pd.read_csv(D/'P0/runs/huber_rf_full/RF_COMPONENT_METRICS.csv'); e = e[(e.range_model == 'B_OLD')]; N = {('M0', 'D0'): 'B0', ('M0', 'B'): 'B1', ('M0', 'C'): 'P1', ('M0', 'A'): 'P1s', ('RF_HUBER_ONLY', 'C'): 'P3', ('RF_HUBER_ONLY', 'B'): 'B1_huber', ('RF_MEAN_ONLY', 'C'): '평균보정', ('RF_VAR_ONLY', 'C'): '분산보정'}
e['id'] = [N.get(k) for k in zip(e.model, e.arm)]; e = e.dropna(subset=['id']); g = e.groupby(['id', 'channel', 'case'])[['heading_rmse_deg', 'xy_rmse_m', 'mean_heading_NEES', 'heading95']].mean().reset_index(); g.to_csv(O/'sim_ekf_cells.csv', index=False); w = g.pivot(index='case', columns=['id', 'channel'], values='heading_rmse_deg'); r = []
def add(st, nm, v): m, l, h = ci(v); r.append(dict(stage=st, contrast=nm, mean=m, lo=l, hi=h, n_case=len(v), n_gain=int((np.asarray(v) < 0).sum()), n_loss=int((np.asarray(v) > 0).sum()), worst=float(np.max(v))))
for i in dict.fromkeys(N.values()):
    for c in ('los', 'full'): add('EKF', f'{i}/{c} RMSE', w[i, c])
for a, b in (('B1', 'B0'), ('P1', 'B1'), ('P1', 'B0'), ('P1s', 'B0'), ('P3', 'P1'), ('P3', 'B1')):
    for c in ('los', 'full'): add('EKF', f'{a}-{b}/{c}', w[a, c]-w[b, c])
for a in ('B1', 'P1', 'P1s', 'P3'): add('EKF', f'{a}: full-los', w[a, 'full']-w[a, 'los'])
# 갱신 단위 (P1, P1s)
t = pd.read_csv(D/'P0/runs/huber_rf_full/RF_COMPONENT_TRACE.csv.gz', usecols=['case', 'channel', 'range_model', 'seed', 'arm', 'model', 'sample_index', 't_s', 'heading_error_deg', 'prior_heading_error_deg', 'heading_squared_error_change', 'Ppsi', 'prior_Ppsi', 'NIS', 'status']); t = t[(t.range_model == 'B_OLD') & (t.model == 'M0')]; u = []
Z = {(c, h): np.load(f'artifacts/EKF3_ROBUST_FUSION_20261013/M0/{c}_{h}.npz') for c in t.case.unique() for h in ('los', 'full')}
for (a, h), x in t[t.arm.isin(['A', 'B', 'C'])].groupby(['arm', 'channel']):
    x = x.copy(); x['es'] = 0. if h == 'los' else np.concatenate([(Z[c, 'full']['s']-Z[c, 'los']['s'])[y.sample_index.to_numpy()] for c, y in x.groupby('case', sort=False)]) if x.case.is_monotonic_increasing else np.nan
    for nm, s in {'all': x.NIS.notna(), 'accepted': x.status.eq('applied'), '|des|<.05': x.es.abs() < .05, '|des|.05~.2': x.es.abs().between(.05, .2), '|des|>.2': x.es.abs() > .2, 'prior|e|<1deg': x.prior_heading_error_deg.abs() < 1, 'prior|e|>=1deg': x.prior_heading_error_deg.abs() >= 1}.items():
        y = x[s]
        if len(y) < 200: continue
        v = y.groupby('case').heading_squared_error_change.mean(); m, l, hi = ci(v); u.append(dict(arm={'A': 'P1s', 'B': 'B1', 'C': 'P1'}[a], channel=h, bin=nm, n=len(y), n_case=len(v), mean_dE_deg2=m, lo=l, hi=hi, frac_worse=(y.heading_squared_error_change > 0).mean(), nis=y.NIS.mean(), ratio_head=np.mean(np.radians(y.heading_error_deg)**2)/y.Ppsi.mean()))
pd.DataFrame(u).to_csv(O/'sim_ekf_updates.csv', index=False)
# FG: Track B v3, 12기하 x 자이로 편향 수준 4, seed 0, t>=30 s
f = pd.read_csv('artifacts/RA_SWFG_TRACK_B_V3_20261211/deliverables_track_b_v3/ablation_summary.csv'); f = f[f.start_s == 30]; FA = {'DR': 'DR(B0)', 'A2': 'EKF A2', 'A1': 'EKF A1', 'BB_ORIG': 'EKF 원본', 'R0': 'EKF 원본', 'B1_v3': 'FG 고정 분산', 'B2_v3': 'FG 상관 보정', 'B3_v3': 'FG 상관+GNC'}; f = f[f.arm.isin(FA)]; q = f.assign(id=f.arm.map(FA))[['id', 'channel', 'bias', 'case', 'heading_rmse_deg', 'pose_nees', 'pose_coverage95']]; q.to_csv(O/'sim_fg_cells.csv', index=False)
for b in ('B0', 'L0', 'L1', 'L2'):
    v = q[q.bias == b].pivot(index='case', columns=['id', 'channel'], values='heading_rmse_deg')
    for i in dict.fromkeys(FA.values()):
        for c in ('Native LoS', 'Full'):
            add(f'FG/{b}', f'{i}/{c} RMSE', v[i, c])
            if i != 'DR(B0)': add(f'FG/{b}', f'{i}-DR/{c}', v[i, c]-v['DR(B0)', c])
r = pd.DataFrame(r); r.to_csv(O/'sim_contrasts.csv', index=False); print(r.round(2).to_string()); print(pd.DataFrame(u).round(3).to_string())
