"""이전 step2 정책 재생(합성 60벌, 시드별 짝 차의 중앙값)과 이번 C6|C6 의 이득을 벌마다 대조."""
import os; from pathlib import Path; import pandas as pd
O = Path(__file__).parents[1]/'out'; EV = Path(os.environ.get('PALO_EV', '/home/user/ev/research/palo_validation_evidence_20261227/palo_policy_validation_20261224')); a = pd.read_csv(O/'three_per_set.csv'); g = pd.read_csv(EV/'step2/out/paired_by_set.csv')
for w, c in (('4A+synrange', 'syn'), ('4A+realrange', 'real_range')):
    for p in ('diag', 'turn', 'both'):
        j = a[(a.world == w) & (a.model == 'C6|C6') & (a.policy == p)].merge(g[(g.combo == c) & (g.contrast == f'fixed-{p}')], on=['route', 'set']); print(w, p, len(j), '벌별 이득 최대차', f'{abs(j.gain-j.d_head_med).max():.1e}')
