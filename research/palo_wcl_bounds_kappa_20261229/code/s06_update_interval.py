"""Update-interval study: keep one transaction pair in q (all q offsets), kappa recomputed for the retained updates; optional fixed-kappa runs."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sys; from common import *; import ekf
FIXED = '--fixed' in sys.argv; SEEDS = ekf.SEEDS
def run(route, arm, ks, kr, q=1, off=0): ekf.COV['kappa_s'] = ks; return ekf.run(route, arm, stride=q, offset=off, kr=kr)[0]
rows, det = [], []
for route in ('Loop', 'Zigzag'):
    h0 = run(route, 'H0', 1, 1); dh, dp = h0.head_rmse.median(), 100*h0.xy_rmse.median(); kfix = (kap_lag(route, FS, 100, False), kap_lag(route, FR, 50, True))
    for q in ((2, 4, 7, 10) if FIXED else range(1, 11)):
        for off in range(q):
            (ks, ns), (kr, nr) = (kap_time(route, FS, False, q, off), kap_time(route, FR, True, q, off)) if not FIXED else ((kfix[0], kap_time(route, FS, False, q, off)[1]), (kfix[1], 0)); res = run(route, 'H2', ks, kr, q, off)
            det.append(dict(route=route, q=q, offset=off, kappa_s=ks, kappa_r=kr, n_s=ns, head=res.head_rmse.median(), pos=100*res.xy_rmse.median(), nees3=res.nees3.median(), mirror=int(res.mirror.sum()), seeds_both=int(((res.head_rmse.values < h0.head_rmse.values) & (res.xy_rmse.values < h0.xy_rmse.values)).sum())))
        g = pd.DataFrame([d for d in det if d['route'] == route and d['q'] == q])
        rows.append(dict(route=route, q=q, interval_s=.6*q, s_updates=int(g.n_s.mean()), kappa_s=g.kappa_s.mean(), kappa_r=g.kappa_r.mean(), head_min=g['head'].min(), head_med=g['head'].median(), head_max=g['head'].max(), pos_min=g.pos.min(), pos_med=g.pos.median(), pos_max=g.pos.max(), nees_med=g.nees3.median(), offsets_below_DR=int(((g['head'] < dh) & (g.pos < dp)).sum()), offsets=q, seeds_both_lower=int(g.seeds_both.sum()), seed_runs=20*q))
    print(route, 'DR: %.2f deg %.1f cm' % (dh, dp), flush=True)
tag = 'fixed' if FIXED else 'recomputed'; T = pd.DataFrame(rows); T.to_csv(RES/f's06_update_interval_{tag}.csv', index=False); pd.DataFrame(det).to_csv(RES/f's06_update_interval_{tag}_detail.csv', index=False)
print('kappa policy:', 'fixed at the full-rate value' if FIXED else 'recomputed for the retained updates'); print(T.round(2).to_string(index=False))
