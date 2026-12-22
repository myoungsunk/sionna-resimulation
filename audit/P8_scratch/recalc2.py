import numpy as np, pandas as pd
from pathlib import Path
D = Path('research/pol_heading_causal_20261221/P8'); RUNS = ['B','C2','A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18']; rng = np.random.default_rng(3)
def U(a, m=2.3):
    o = []
    for r in RUNS:
        z = np.load(D/f'runs/main/{m}/{r}__{a}.npz'); e0 = z['u_e0'].astype(float); ok = np.isfinite(e0[:, 0]); n = len(e0); S = e0.shape[1]; assert len(z['es']) == n and len(z['ts']) == n
        f = lambda k: z['u_'+k].astype(float)[ok].ravel(); rep = lambda v: np.repeat(np.asarray(v)[ok], S)
        g = z['gt_s']; o.append(pd.DataFrame(dict(run=r, blk=rep(((z['ts']-z['ts'][0])//30).astype(int)), es=rep(z['es']), a=f('a'), P0=f('P0'), e0=f('e0'), e1=f('e1'), nis=f('nis'), R=f('R'), K=f('K'), nu=f('nu'), nan_rows=(~ok).sum())))
    x = pd.concat(o, ignore_index=True); x['dE'] = np.degrees(x.e1)**2-np.degrees(x.e0)**2; return x
def ci(y, NB=2000):
    g = y.groupby(['run', 'blk']).dE.agg(['sum', 'count']).to_numpy(); i = rng.integers(0, len(g), (NB, len(g))); v = g[i].sum(1); q = np.quantile(v[:, 0]/v[:, 1], [.025, .975])
    # run 단위: run별 평균의 부호와 run 재표집
    pr = y.groupby('run').dE.agg(['sum', 'count']); rr = pr.to_numpy(); j = rng.integers(0, len(rr), (NB, len(rr))); w = rr[j].sum(1); qr = np.quantile(w[:, 0]/w[:, 1], [.025, .975])
    return f"{y.dE.mean():+.2f} blk[{q[0]:+.2f},{q[1]:+.2f}] run[{qr[0]:+.2f},{qr[1]:+.2f}] worse {np.mean(y.dE > 0):.2f} n {len(y)} nblk {len(g)} runs+ {(pr['sum'] > 0).sum()}/{len(pr)}"
x = U('P1'); print('P1 nan rows', x.nan_rows.max(), 'n', len(x)); aa, ae = x.a.abs(), x.es.abs()
for hi in (True, False):
    for big in (False, True): print(f"|a|{'>=' if hi else '<'}1 |es|{'>=' if big else '<'}.2:", ci(x[((aa >= 1) == hi) & ((ae >= .2) == big)]))
for lo, hi in ((0, .09), (.09, .2), (.2, .4), (.4, 9)): print(f'|es| {lo}~{hi}:', ci(x[(ae >= lo) & (ae < hi)]))
for lo, hi in ((0, .5), (.5, 1), (1, 1.5), (1.5, 9)): print(f'|a| {lo}~{hi}:', ci(x[(aa >= lo) & (aa < hi)]))
sg = np.degrees(np.sqrt(x.P0))
for lo, hi in ((0, 1), (1, 2), (2, 5), (5, 360)):
    y = x[(sg >= lo) & (sg < hi)]
    if len(y): print(f'prior sig {lo}~{hi}:', ci(y))
# 다른 문턱에서도 2x2 부호가 유지되는가 (문턱 민감도)
print('문턱 민감도 (a_thr, es_thr): [ahi_small, ahi_big, alo_small, alo_big] 평균 dE')
for at in (.5, 1, 1.5):
    for et in (.1, .2, .3, .4): print(at, et, [round(x[((aa >= at) == h) & ((ae >= et) == b)].dE.mean(), 2) for h in (True, False) for b in (False, True)])
# es와 a, r 의 상관 (분류 변수 교락)
print('corr(|es|,|a|)', np.corrcoef(ae, aa)[0, 1], 'frac |es|>=.2', (ae >= .2).mean(), 'rej', (x.nis > 10.83).mean())
print('P1 true/believed prior', np.mean(x.e0**2)/x.P0.mean(), 'by run', (x.groupby('run').apply(lambda y: np.mean(y.e0**2)/y.P0.mean())).round(0).to_dict())
for a in ('P1w', 'UNB', 'SEP'):
    y = U(a); print(a, 'rej', round((y.nis > 10.83).mean(), 3), 'by run', y.groupby('run').apply(lambda q: (q.nis > 10.83).mean()).round(2).to_dict(), 'worse', round((y.dE > 0).mean(), 3))
# P7-1 독립 계산
for a in ('P1', 'P1w', 'UNB', 'SEP'):
    y = U(a); y = y[(y.nis <= 10.83) & (y.a.abs() > 1e-3)]
    es = y.es.to_numpy()
    if a == 'UNB': es = None
    if es is not None:
        ks = y.a*y.P0/(y.a**2*y.P0+y.R); pred = np.abs(y.e0+ks*(y.es-y.a*y.e0)) > np.abs(y.e0); print(a, 'P7-1 agree', round((pred == (y.dE > 0)).mean(), 4), 'n', len(y))
# NIS 블록
b = x.groupby(['run', 'blk']).agg(nis=('nis', 'mean'), dE=('dE', 'mean')); print('P1 NIS>2 sens', ((b.nis > 2) & (b.dE > 0)).sum()/(b.dE > 0).sum(), 'spec', ((b.nis <= 2) & (b.dE <= 0)).sum()/(b.dE <= 0).sum(), 'blocks', len(b), 'worse|nis<=2', (b.dE[b.nis <= 2] > 0).mean())
print(pd.read_csv(D/'results/p7_updates.csv').round(3).to_string()); print(pd.read_csv(D/'results/p7_nis_blocks.csv').round(3).to_string())
oc = pd.read_csv(D/'results/p7_overconfidence.csv'); print(oc[oc.arm.isin(['P1', 'UNB', 'SEP'])].round(2).to_string())
c = pd.read_csv(D/'results/p7_cells.csv'); print(c.groupby('arm').agg(cells=('n', 'size'), agree=('dE', lambda v: 0)).T); 
for a, g in c.groupby('arm'): print(a, len(g), round((np.sign(g.pred) == np.sign(g.dE)).mean(), 3), 'min nblk', g.nblk.min())
# 지평
h = pd.read_csv(D/'results/horizon.csv.gz'); e = pd.read_csv(D/'results/horizon_end.csv.gz'); print('horizon n', len(h), len(e), h.groupby('arm').size().to_dict(), e.groupby('arm').size().to_dict())
for q in (h, e): q['blk'] = ((q.t-q.groupby('run').t.transform('min'))//30).astype(int)
def hci(y, c, NB=2000):
    y = y.dropna(subset=[c]); g = y.groupby(['run', 'blk'])[c].agg(['sum', 'count']).to_numpy(); i = rng.integers(0, len(g), (NB, len(g))); v = g[i].sum(1); q = np.quantile(v[:, 0]/v[:, 1], [.025, .975]); pr = y.groupby('run')[c].mean()
    return f"{y[c].mean():+.3f} [{q[0]:+.3f},{q[1]:+.3f}] worse {np.mean(y[c] > 0):.2f} n {len(y)} runs+ {(pr > 0).sum()}/{len(pr)}"
for a in ('P1', 'P1w', 'UNB'):
    for c in ('dE_0', 'dE_1', 'dE_3', 'dE_5', 'dE_10'): print(a, c, hci(h[h.arm == a], c))
    print(a, 'end', hci(e[e.arm == a], 'dE_end'))
p = h[h.arm == 'P1']
for big in (False, True):
    for c in ('dE_0', 'dE_10'): print('P1 |es|', '>=.2' if big else '<.2', c, hci(p[(p.es.abs() >= .2) == big], c))
y = p.dropna(subset=['dE_0', 'dE_10']); print('persist', (np.sign(y.dE_0) == np.sign(y.dE_10)).mean(), 'P1 short picks per run-seed', p.groupby(['run', 'seed']).size().describe()[['min', 'max']].to_dict())
print(pd.read_csv(D/'results/horizon_summary.csv').round(3).to_string())
