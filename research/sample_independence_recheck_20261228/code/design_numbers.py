"""Numbers behind the draft criteria: spread between blocks on the 48 development routes, and how often the agreed Loop sign rule passes. No held-out route, no new drive. usage: design_numbers.py <palo_policy_kappa_fixed_20261228/out>"""
import sys; import numpy as np, pandas as pd; from itertools import product
S = sys.argv[1]; A = pd.read_csv(S+'/rt48.csv.gz'); F = ['A', 'D', 'S', 'Z', 'P0F', 'P45F', 'P0S', 'P45S']
f = A[(A.policy == 'fixed') & (A.kap == 'all')].groupby(['world', 'block', 'route']).gH1.mean(); b = f.groupby(['world', 'block']).mean()
print('range only minus range+s, 48 routes: block means'); print(b.unstack().round(2).to_string())
for w in 'TP': m, s = b[w].mean(), b[w].std(ddof=1); print(w, 'mean %.2f sd between blocks %.2f, 95%% half width with 24 blocks %.2f' % (m, s, 2.07*s/24**.5), '| blocks > 0:', int((b[w] > 0).sum()))
print('by route type'); print(f.groupby(['world', 'route']).mean().unstack()[F].round(2).to_string())
u = A[(A.policy == 'both') & (A.kap == 'all')].groupby(['world', 'block']).gain.mean()
for w in 'TP': print('fixed - both', w, 'mean %.3f sd %.3f half width 24 blocks %.3f' % (u[w].mean(), u[w].std(ddof=1), 2.07*u[w].std(ddof=1)/24**.5))
# agreed Loop rule: 8 runs = 2 directions x 2 days x 2; median of all > 0 and the medians of forward, reverse, day 1, day 2 all > 0
g = np.random.default_rng(20261228); N = 200000; x = g.standard_normal((N, 2, 2, 2)); md = lambda a: np.median(a.reshape(N, -1), 1)
def rule(y): return (md(y) > 0) & (md(y[:, 0]) > 0) & (md(y[:, 1]) > 0) & (md(y[:, :, 0]) > 0) & (md(y[:, :, 1]) > 0)
print('agreed Loop rule, chance to pass when the true gain is k x the run-to-run sd:', {k: round(float(rule(x+k).mean()), 3) for k in (0, .5, 1, 1.5, 2)})
print('  with a common error per day of the same size as the run error, true gain 0:', round(float(rule((x+g.standard_normal((N, 1, 2, 1)))/2**.5).mean()), 3))
print('  at least 7 of 8 runs > 0, true gain 0: %.3f; 8 of 8: %.4f; both rules together: %.3f' % (((x > 0).reshape(N, -1).sum(1) >= 7).mean(), .5**8, (rule(x) & ((x > 0).reshape(N, -1).sum(1) >= 7)).mean()), {k: round(float((rule(x+k) & ((x+k > 0).reshape(N, -1).sum(1) >= 7)).mean()), 2) for k in (1, 1.5, 2)})
