"""이전 G5 벌별 값(stage4/gen/out/holdout_G5_per_set.csv, 시드 중앙값)과 이번 C6|C6 의 RF 시점 RMSE 를 벌마다 대조."""
import sys, os; from pathlib import Path; import pandas as pd, numpy as np
O = Path(__file__).parents[1]/'out'; V = Path(os.environ.get('PALO_V', '/home/user/pv/research/palo_validation_20261222')); a = pd.read_csv(O/'three_per_set.csv'); g = pd.read_csv(V/'stage4/gen/out/holdout_G5_per_set.csv')
for w, m in (('4A+synrange', 'syn'), ('4A+realrange', 'real_range')):
    for arm, p in (('H1', 'H1'), ('H2', 'fixed')):
        x = a[(a.world == w) & (a.policy == p) & a.model.isin(['-', 'C6|C6'])][['route', 'set', 'L_rf']]; y = g[(g.mix == m) & (g.arm == arm)]; j = x.merge(y, left_on=['route', 'set'], right_on=['held', 'set'])
        if len(j): print(w, arm, len(j), '벌별 최대차', abs(j.L_rf-j.L).max(), j.groupby('route')[['L_rf', 'L']].median().round(3).to_dict('index'))
