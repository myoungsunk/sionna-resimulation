import numpy as np, pandas as pd
from pathlib import Path
D = Path('research/pol_heading_causal_20261221')
e = pd.read_csv(D/'P0/runs/huber_rf_full/RF_COMPONENT_METRICS.csv'); print(e.columns.tolist()); print({c: e[c].unique().tolist() for c in ('range_model', 'model', 'arm', 'channel', 'case', 'seed') if c in e}); 
if 't_start' in e or 'start_s' in e: print(e.filter(like='start').drop_duplicates())
e = e[e.range_model == 'B_OLD']; g = e.groupby(['model', 'arm', 'channel', 'case']).heading_rmse_deg.mean().unstack('case'); print(g.shape)
m = g.mean(1); f = lambda mo, a, c: g.loc[(mo, a, c)]
for c in ('los', 'full'): print(c, 'B0', round(f('M0','D0',c).mean(), 2), 'B1', round(f('M0','B',c).mean(), 2), 'P1', round(f('M0','C',c).mean(), 2), 'P1s', round(f('M0','A',c).mean(), 2), 'P3', round(f('RF_HUBER_ONLY','C',c).mean(), 2), 'P1-B1', round((f('M0','C',c)-f('M0','B',c)).mean(), 2), 'gain', int(((f('M0','C',c)-f('M0','B',c)) < 0).sum()), 'P1-B0', round((f('M0','C',c)-f('M0','D0',c)).mean(), 2), int(((f('M0','C',c)-f('M0','D0',c)) < 0).sum()))
print('full-los B1', round((f('M0','B','full')-f('M0','B','los')).mean(), 2), 'P1', round((f('M0','C','full')-f('M0','C','los')).mean(), 2), 'P3-P1 full', round((f('RF_HUBER_ONLY','C','full')-f('M0','C','full')).mean(), 2), int(((f('RF_HUBER_ONLY','C','full')-f('M0','C','full')) < 0).sum()))
q = pd.read_csv('artifacts/RA_SWFG_TRACK_B_V3_20261211/deliverables_track_b_v3/ablation_summary.csv'); print(q.columns.tolist()); print({c: q[c].unique().tolist() for c in ('arm', 'channel', 'bias', 'start_s', 'seed') if c in q}); q = q[q.start_s == 30]
print(q.groupby(['arm', 'channel', 'bias']).size().unique())
v = q.pivot_table(index=['bias', 'case'], columns=['arm', 'channel'], values='heading_rmse_deg')
for b in ('B0', 'L0', 'L1', 'L2'):
    w = v.loc[b]; dr = w[('DR', 'Full')]; print(b, 'DR', round(dr.mean(), 2), {a: round((w[(a, 'Full')]-dr).mean(), 2) for a in ('BB_ORIG', 'R0', 'B1_v3', 'B2_v3', 'B3_v3') if (a, 'Full') in w and w[(a, 'Full')].notna().any()}, 'B1_v3 worst', round(w[('B1_v3', 'Full')].max(), 1), 'LoS:', {a: round((w[(a, 'Native LoS')]-w[('DR', 'Native LoS')]).mean(), 2) for a in ('B1_v3', 'B2_v3', 'B3_v3', 'BB_ORIG', 'R0') if (a, 'Native LoS') in w and w[(a, 'Native LoS')].notna().any()})
s = pd.read_csv(D/'P8/results/sim_contrasts.csv'); print(s[s.contrast.isin(['P1-B1/full', 'P1-B1/los', 'P1: full-los', 'B1: full-los', 'P1-B0/full', 'P3-P1/full', 'FG 고정 분산-DR/Full'])].round(2).to_string())
