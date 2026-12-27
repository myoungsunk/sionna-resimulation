"""Tables from results/all_runs.csv.gz."""
import numpy as np, pandas as pd, sys
R = '../results/'; d = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else R+'all_runs.csv.gz', dtype={'empty': str})
ref = {}
for r in ('Loop', 'Zigzag'):
    q = d[d.route == r]; h0 = q[q.variant == 'H0'].iloc[0]; h1 = q[(q.variant == 'H1') & (q.kind == 'nominal') & (q.n == 22)].iloc[0]; c6 = q[q.variant == 'C6'].iloc[0]
    ref[r] = dict(H0=(h0['head'], h0.xy), H1=(h1['head'], h1.xy), H2_C6=(c6['head'], c6.xy))
print(ref)
f = d[(d.model == 'K3') & d.variant.isin(['full', 'H1', 'S+R22', 'S+range22', 'aug'])]; T = []
for (r, v, n), g in f.groupby(['route', 'variant', 'n']):
    a, q = g[g.kind == 'nominal'].iloc[0], g[g.kind == 'random']; o = ref[r]
    row = dict(route=r, variant=v, n=n, head=a['head'], head_seed_q25=a.head_q25, head_seed_q75=a.head_q75, xy=a.xy, mirror=a.mirror, nees3=a.nees3, nis_s=a.nis_s, rej_s=a.rej_s, static_heldout=a.static_heldout, sqrt_Vs='/'.join('%.2f' % np.sqrt(a[f'vs{j}']) for j in range(3)), kappa_s=a.ks, b1=a.b1)
    if len(q): row |= dict(n_sub=len(q), head_med=q['head'].median(), head_p05=q['head'].quantile(.05), head_p95=q['head'].quantile(.95), head_worst=q['head'].max(), xy_med=q.xy.median(), xy_p95=q.xy.quantile(.95),
        sub_with_mirror=(q.mirror > 0).mean(), win_both=((q['head'] < min(o['H0'][0], o['H1'][0])) & (q.xy < min(o['H0'][1], o['H1'][1]))).mean())
    T.append(row)
T = pd.DataFrame(T); T.round(4).to_csv(R+'k3_by_station_count.csv', index=False)
pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_rows', 300)
print(T.round(3).sort_values(['variant', 'route', 'n'], ascending=[1, 1, 0]).to_string(index=False))
# models
q = d[d.variant == 'full']; M = []
for (r, m, n), g in q.groupby(['route', 'model', 'n']):
    a = g[g.kind == 'nominal']; s = g[g.kind == 'random']; s = s if len(s) and n > 1 else a
    k = q[(q.route == r) & (q.model == 'K3') & (q.n == n)].set_index(['kind', 'stations'])['head']; p = s.set_index(['kind', 'stations'])['head']; dd = (p-k.reindex(p.index))
    M.append(dict(route=r, model=m, n=n, head_nom=a['head'].iloc[0], xy_nom=a.xy.iloc[0], mir_nom=a.mirror.iloc[0], head_med=s['head'].median(), head_p95=s['head'].quantile(.95), xy_med=s.xy.median(), static_med=s.static_heldout.median(), nees=s.nees3.median(), d_vs_K3=dd.median(), share_better=(dd < 0).mean()))
M = pd.DataFrame(M); M.round(4).to_csv(R+'models_by_station_count.csv', index=False)
for v in ('head_nom', 'head_med', 'd_vs_K3', 'share_better', 'xy_med'): print(v); print(M.pivot(index='model', columns=['route', 'n'], values=v).round(2).to_string())
print(M[M.route == 'Loop'].pivot(index='model', columns='n', values='static_med').round(3).to_string())
