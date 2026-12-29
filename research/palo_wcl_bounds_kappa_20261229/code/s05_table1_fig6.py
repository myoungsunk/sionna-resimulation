"""Table I and Fig. 6 series: draft kappas reproduced, then kappa_s only and both kappas from the fixed correlation parameters."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *; import ekf
SEEDS = ekf.SEEDS; KS = {r: kap_lag(r, FS, 100, False) for r in ('Loop', 'Zigzag')}; KR = {r: kap_lag(r, FR, 50, True) for r in ('Loop', 'Zigzag')}
print('kappa along the odometry path (100 lags s, 50 lags range): kappa_s', {k: round(v, 2) for k, v in KS.items()}, 'kappa_r', {k: round(v, 2) for k, v in KR.items()})
def run(route, arm, ks, kr): ekf.COV['kappa_s'] = ks; return ekf.run(route, arm, kr=kr)
rows = []; per = {}; ser = {}
for route in ('Loop', 'Zigzag'):
    for case, ks, kr, arms in [('draft', 8.76, 7.16, ('H0', 'H1', 'H2')), ('new kappa_s only', KS[route], 7.16, ('H2',)), ('new kappa_s and kappa_r', KS[route], KR[route], ('H0', 'H1', 'H2'))]:
        for arm in arms:
            res, tr, chk = run(route, arm, ks, kr); per[(route, case, arm)] = res; ser[(route, case, arm)] = tr
            rows.append(dict(route=route, case=case, arm=arm, method=ekf.CONFIG['filter']['arms'][arm], kappa_s=ks, kappa_r=kr, heading_deg=res.head_rmse.median(), head_q25=res.head_rmse.quantile(.25), head_q75=res.head_rmse.quantile(.75), position_cm=100*res.xy_rmse.median(), nees3=res.nees3.median(), mirror_seeds=int(res.mirror.sum()), updates_s=chk['updates']['s']//len(SEEDS), updates_r=chk['updates']['r']//len(SEEDS)))
T = pd.DataFrame(rows); T.to_csv(RES/'s05_table1.csv', index=False); print(T.round(3).to_string(index=False))
for route in ('Loop', 'Zigzag'):
    for case in ('draft', 'new kappa_s and kappa_r'):
        h0, h1, h2 = (per[(route, case, a)] for a in ('H0', 'H1', 'H2')); g = lambda a, b, c: 100*(1-a[c].median()/b[c].median())
        print('%s, %s: vs DR heading %.1f%% position %.1f%% ; vs DR+range heading %.1f%% position %.1f%% ; seeds below both baselines in heading and position %d/20' % (route, case, g(h2, h0, 'head_rmse'), g(h2, h0, 'xy_rmse'), g(h2, h1, 'head_rmse'), g(h2, h1, 'xy_rmse'), ((h2.head_rmse.values < np.minimum(h0.head_rmse.values, h1.head_rmse.values)) & (h2.xy_rmse.values < np.minimum(h0.xy_rmse.values, h1.xy_rmse.values))).sum()))
    old = pd.read_csv(ROOT/'inputs/draft'/f'Fig6_{route}.csv'); seed = int(old.seed.iloc[0]); j = SEEDS.index(seed); c = 'new kappa_s and kappa_r'; t = ser[(route, c, 'H0')]['t']
    f6 = pd.DataFrame({'time_s': t-t[0], 'seed': seed, 'DR': ser[(route, c, 'H0')]['h'][:, j], 'DR + range': ser[(route, c, 'H1')]['h'][:, j], 'Proposed': ser[(route, c, 'H2')]['h'][:, j]}); f6.to_csv(RES/f's05_Fig6_{route}.csv', index=False)
    print('Fig. 6 %s seed %d: RMS heading error (DR, DR+range, Proposed) new %.2f %.2f %.2f ; draft %.2f %.2f %.2f' % (route, seed, *[np.sqrt((f6[k]**2).mean()) for k in ('DR', 'DR + range', 'Proposed')], *[np.sqrt((old[k]**2).mean()) for k in ('DR', 'DR + range', 'Proposed')]))
