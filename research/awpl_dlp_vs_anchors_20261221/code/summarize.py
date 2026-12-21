"""Equivalent anchor count of Dual-LP and summary tables from results/runs.csv.

Curve m(K), K = 1..4 range anchors (K = 1 is A1 alone; K >= 2 = A1 + K-1 added anchors).
  rnd family:   m(K) = median over the 8 random layouts (E1/E2: realisation i paired with layout rnd_i);
                m(1) and m_DLP = median over the same 8 realisations (E0: single deterministic run).
  line/stagger: single layout, realisation 0.
N_eq = first K at which m(K) <= m_DLP, linearly interpolated between K-1 and K ('>4' if no K reaches it,
'<1' if DR+1R already does). Added anchors equivalent = N_eq - 1.
Pairs compared at equal air time: s_rng vs budget (one ranging transaction per 0.6 s);
s_all vs rate (Dual-LP as measured uses 2 transactions per 0.6 s, the same as rate K = 2).
"""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent.parent
R = pd.read_csv(HERE / 'results' / 'runs.csv')
R['family'] = np.where(R.layout.str.startswith('rnd'), 'rnd', R.layout)
METRICS = {'heading': 'head_rmse_med', 'position': 'xy_rmse_med'}
PAIRS = [('s_rng', 'budget'), ('s_rng', 'rate'), ('s_all', 'rate'), ('s_all', 'budget')]


def curve(drive, env, sched, fam, col):
    e = R[(R.drive == drive) & (R.env == env)]
    one = e[(e.config == 'DR+1R')]
    k = e[(e.n_anchors >= 2) & (e.schedule == sched) & (e.family == fam)]
    if fam != 'rnd':
        one = one[one.realisation == 0]
    m = {1: one[col].median()}
    for K in (2, 3, 4):
        m[K] = k[k.n_anchors == K][col].median()
    return m


def dlp(drive, env, smode, fam, col):
    e = R[(R.drive == drive) & (R.env == env) & (R.config == 'DR+1R+DLP') & (R.s_mode == smode)]
    if fam != 'rnd':
        e = e[e.realisation == 0]
    return e[col].median()


def n_eq(m, v):
    if m[1] <= v:
        return 1.0, '<=1'
    for K in (2, 3, 4):
        if m[K] <= v:
            return (K - 1) + (m[K - 1] - v) / (m[K - 1] - m[K]), f'{K - 1}-{K}'
    return np.inf, '>4'


rows = []
for drive in ('Loop', 'Zigzag'):
    dr = R[(R.drive == drive) & (R.config == 'DR')]
    for env in ('E0', 'E1', 'E2'):
        for metric, col in METRICS.items():
            for smode, sched in PAIRS:
                for fam in ('rnd', 'line', 'stagger'):
                    m = curve(drive, env, sched, fam, col); v = dlp(drive, env, smode, fam, col)
                    ne, bracket = n_eq(m, v)
                    rows.append(dict(drive=drive, env=env, metric=metric, dlp_s_mode=smode, anchor_schedule=sched,
                                     layout_family=fam, DR=dr[col].iloc[0], DR_1R=m[1], DR_1R_DLP=v, DR_2R=m[2],
                                     DR_3R=m[3], DR_4R=m[4], N_eq=ne, N_eq_bracket=bracket,
                                     added_anchors_eq=ne - 1 if np.isfinite(ne) else np.inf))
EQ = pd.DataFrame(rows)
EQ.to_csv(HERE / 'results' / 'equivalence.csv', index=False, float_format='%.4g')

# paired per-layout comparison (random layouts): fraction of layouts in which DR+1R+DLP <= DR+KR
pr = []
for drive in ('Loop', 'Zigzag'):
    for env in ('E0', 'E1', 'E2'):
        for metric, col in METRICS.items():
            for smode, sched in PAIRS:
                e = R[(R.drive == drive) & (R.env == env)]
                for K in (2, 3, 4):
                    wins = []
                    for i in range(8):
                        k = e[(e.layout == f'rnd{i}') & (e.n_anchors == K) & (e.schedule == sched)][col].iloc[0]
                        rr = 0 if env == 'E0' else i
                        d = e[(e.config == 'DR+1R+DLP') & (e.s_mode == smode) & (e.realisation == rr)][col].iloc[0]
                        wins.append(d <= k)
                    pr.append(dict(drive=drive, env=env, metric=metric, dlp_s_mode=smode, anchor_schedule=sched,
                                   n_anchors=K, dlp_better_or_equal_frac=np.mean(wins), n_layouts=8))
pd.DataFrame(pr).to_csv(HERE / 'results' / 'paired_layout_wins.csv', index=False, float_format='%.4g')

if __name__ == '__main__':
    show = EQ[(EQ.layout_family == 'rnd') & (((EQ.dlp_s_mode == 's_rng') & (EQ.anchor_schedule == 'budget')) |
                                             ((EQ.dlp_s_mode == 's_all') & (EQ.anchor_schedule == 'rate')))]
    with pd.option_context('display.width', 250, 'display.max_columns', 30):
        print(show.round(3).to_string(index=False))
