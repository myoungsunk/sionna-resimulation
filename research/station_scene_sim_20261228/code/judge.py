"""Gates 2 and verdicts A-D exactly as in RULES_before_results.md. usage: judge.py gate | all"""
import sys, glob; import numpy as np, pandas as pd; from scenes import *
D = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(OUT/'results/raw_*.csv.gz')))]); b = D[(D.scene == BASE) & (D.cond == 'angle')].assign(cond='place'); D = pd.concat([D, b])
assert not D.duplicated(['scene', 'cond', 'drive', 'noise', 'set', 'arm']).any(); assert (D.groupby(['scene', 'cond', 'drive', 'set', 'arm']).size() == 20).all()
V = D.groupby(['scene', 'cond', 'drive', 'set', 'arm'])[['head', 'xy']].median(); IN, OU = [f'sym{j}' for j in (1, 2, 3)], [f'sym{j}' for j in range(6, 11)]
def table(sc, cond, arm, drop=(), col='head'):
    q = V.loc[sc, cond][col].unstack('set'); dr = [d for d in DRV if d not in drop]; a = q.xs(arm, level='arm').loc[dr]; o = pd.DataFrame({'DR': q.xs('-', level='arm')['DR'].loc[dr], 'DR+range': q.xs('full', level='arm')['DR+range'].loc[dr]}); o['inner'] = a[IN].mean(axis=1); o['mid'] = a[['sym4', 'sym5']].mean(axis=1); o['outer'] = a[OU].mean(axis=1); o['n22'] = a.nominal22
    for j in range(1, 11): o[f'sym{j}'] = a[f'sym{j}']
    return o
def verdict(sc, cond, arm, drop=()):
    t = table(sc, cond, arm, drop); p = table(sc, cond, arm, drop, 'xy'); m = t.mean(); d = t.inner-t.outer; z, k = SC[sc]; H = z-TAGZ; h = m[[f'sym{j}' for j in range(1, 11)]].to_numpy(); js = next((j+1 for j in range(9) if h[j]-h[j+1:].min() <= .5), 10); ds = .3*k*js; f = lambda q: int((q > 0).sum())
    return dict(scene=sc, cond=cond, arm=arm, n=len(t), DR=m.DR, DRr=m['DR+range'], n22=m.n22, inner=m.inner, mid=m.mid, outer=m.outer, diff=d.mean(), wins=f(d), A=d.mean() >= .5 and f(d) >= 6, vsDR=f(t.DR-t.outer), vsDRr=f(t['DR+range']-t.outer), B=m.outer < m.DR and m.outer < m['DR+range'] and f(t.DR-t.outer) >= 6 and f(t['DR+range']-t.outer) >= 6, to22=m.outer-m.n22, jstar=js, dstar=ds, ang=np.rad2deg(np.arctan(ds/H)), share=js/11, xyDR=p.DR.mean(), xyDRr=p['DR+range'].mean(), xy22=p.n22.mean(), xyin=p.inner.mean(), xyout=p.outer.mean(), xywinsDR=f(p.DR-p.outer), xywinsDRr=f(p['DR+range']-p.outer))
pd.set_option('display.width', 260, 'display.max_columns', 40, 'display.max_rows', 200)
if sys.argv[1] == 'gate':
    G = pd.DataFrame([verdict(BASE, c, a, d) for d in ((), ('b_seam055',)) for c in ('rt', 'angle') for a in ('full', 'own')]); print(G.round(2)[['n', 'cond', 'arm', 'DR', 'DRr', 'n22', 'inner', 'mid', 'outer', 'diff', 'wins']].to_string()); g = G[G.n == 8]; print('GATE 2', 'PASS' if (g.wins >= 7).all() else 'FAIL')
    for c in ('rt', 'angle'): print(c, (lambda t: (t.inner-t.outer).round(2).to_dict())(table(BASE, c, 'full')), (lambda t: (t.inner-t.outer).round(2).to_dict())(table(BASE, c, 'own')))
else:
    for lab, dr in (('8 drives', ()), ('without b_seam055', ('b_seam055',))):
        G = pd.DataFrame([verdict(s, c, a, dr) for s in SC for c in CONDS for a in ('full', 'own')]); G.to_csv(OUT/f'results/verdicts_{len(DRV)-len(dr)}drives.csv', index=False); print('=====', lab); print(G.round(2).to_string()); S = G.groupby('scene', sort=False)[['A', 'B']].all(); S['A_cells'] = G.groupby('scene', sort=False).A.sum(); S['B_cells'] = G.groupby('scene', sort=False).B.sum(); S['min_diff'] = G.groupby('scene', sort=False)['diff'].min(); print(S.round(2).to_string())
        ok = [s for s in SC if S.A[s]]; W_ = []
        for c in CONDS:
            for a in ('full', 'own'): q = G[(G.cond == c) & (G.arm == a) & G.scene.isin(ok)]; cv = {k: q[k].std()/q[k].mean() for k in ('dstar', 'ang', 'share')} if len(q) > 1 else {}; W_.append((c, a, {k: round(v, 3) for k, v in cv.items()}, min(cv, key=cv.get) if cv else None, q.jstar.tolist()))
        for w in W_: print(w)
        few = len(ok) < 4 or len({SC[s][0] for s in ok}) < 2 or len({SC[s][1] for s in ok}) < 2; one = any(np.mean(np.array(w[4]) == 1) > .5 for w in W_ if w[4]); w = {w[3] for w in W_}; print('C:', 'cannot tell' if few or one or len(w) != 1 else w, dict(scenes=len(ok), few=few, floor=one, winners=w))
