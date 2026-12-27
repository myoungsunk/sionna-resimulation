"""Markdown tables for summary_07.md, all rows of every suite (nothing filtered by outcome)."""
from pathlib import Path
import pandas as pd, numpy as np
O = Path(__file__).resolve().parents[1]; A = pd.read_csv(O / 'paired_07.csv'); L = []
f = lambda v, n=2: '' if pd.isna(v) else f'{v:.{n}f}'
def tab(title, q, lead):
    L.append(f'\n### {title}\n\n| ' + ' | '.join(lead) + ' | H2 / R heading ° | diff ° [min, max] | H2 / R pos m | H2 / R fail % median (mean) | H2 wins heading | H2 wins both | R wins both | P95 both H2 : R | extrap. |\n|' + '---|' * (len(lead) + 9))
    for r in q.itertuples():
        n = r.n_pairs; pn = f' ({r.win_both_rmse_per_noise} of 8 per noise)' if r.family == 'rnd' and n == 64 else ''
        L.append('| ' + ' | '.join(str(getattr(r, c)) for c in lead) + f' | {f(r.H2_head_rmse)} / {f(r.R_head_rmse)} | {r.diff_head_rmse_med:+.2f} [{r.diff_head_rmse_min:+.2f}, {r.diff_head_rmse_max:+.2f}] | {f(r.H2_pos_rmse,3)} / {f(r.R_pos_rmse,3)} | {100*r.H2_fail:.0f} ({100*r.H2_fail_mean:.0f}) / {100*r.R_fail:.0f} ({100*r.R_fail_mean:.0f}) | {r.win_head_rmse}/{n} | {r.win_both_rmse}/{n}{pn} | {r.win_R_both_rmse}/{n} | {r.win_both_p95} : {r.win_R_both_p95} | {100*r.extrapolated_frac:.0f}% |')
C = A[A.suite == 'cross']; fam = pd.CategoricalDtype(['rnd', 'line', 'stagger', 'c4in', 'c4out'], ordered=True)
srt = lambda q: q.assign(family=q.family.astype(fam)).sort_values(['route', 'env', 'degradation', 'family', 'method'])
for m, t in (('equal_1slot', 'T1. Equal slots, 1 per 0.6 s (H2 s_rng vs round-robin): main analysis'), ('equal_2slots', 'T2. Equal slots, 2 per 0.6 s (H2 s_all vs R at 2 slots)')):
    tab(t, srt(C[C.resource_mode == m]), ['route', 'env', 'family', 'method'])
q = C[C.resource_mode == 'extra_per_link_rate']; tab('T3. Extra resource: every link at 1.67 Hz (R3 = 3x, R4 = 4x slots; H2 = 1x or 2x)', srt(q[q.family == 'rnd']), ['route', 'env', 'h2_s_mode', 'method'])
if 'degrade' in set(A.suite): tab('T4. Added degradation on E0, 1 slot per 0.6 s, crossed noise. Magnitudes are assumptions', srt(A[A.suite == 'degrade']), ['route', 'degradation', 'family', 'method'])
if 'tuned' in set(A.suite): tab('T5. Same development budget (10 settings per method, chosen on the other route)', srt(A[A.suite == 'tuned']), ['route', 'method'])
if 'designs' in set(A.suite): tab('T6. Reduced designs, diagonal noise', srt(A[A.suite == 'designs']).sort_values(['route', 'design', 'method']), ['route', 'design', 'method'])
(O / 'tables_07.md').write_text('\n'.join(L), encoding='utf-8'); print(len(L))
