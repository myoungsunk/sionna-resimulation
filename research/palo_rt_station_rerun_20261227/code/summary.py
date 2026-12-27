"""요약 표: out/three_summary.csv, dev48_summary.csv, dev48_by_family.csv"""
import sys; from pathlib import Path; import pandas as pd, numpy as np
pd.set_option('display.width', 260); pd.set_option('display.max_columns', 40); O = Path(__file__).parents[1]/'out'; P = ['fixed', 'diag', 'turn', 'both']; FAM = ['A', 'D', 'P0F', 'P45F', 'P0S', 'P45S', 'S', 'Z']; GR = {'빠른 회전·곡선': ['P0F', 'P45F', 'S'], '대각선 혼합': ['D', 'Z'], '8종': FAM}
def three():
    a = pd.read_csv(O/'three_per_set.csv'); L = []
    for (w, r), g in a.groupby(['world', 'route'], sort=False):
        h = g if (g.model == '-').any() else a[(a.world == '4A+synrange') & (a.route == r)]; H = {p: h[(h.model == '-') & (h.policy == p)].L.median() for p in ('H0', 'H1')}
        for m, k in g[g.model != '-'].groupby('model', sort=False):
            v = {p: k[k.policy == p].set_index('set') for p in P}; f = v['fixed']; L.append(dict(world=w, route=r, model=m, n=len(f), **H, **{p: v[p].L.median() for p in P}, fixed_rf=f.L_rf.median(), fixed_worse_than_H1=int((f.gain_H1 < 0).sum()), gain_H1=f.gain_H1.median(), **{f'gain_{p}': v[p].gain.median() for p in P[1:]}, **{f'n_better_{p}': int((v[p].gain > 0).sum()) for p in P[1:]}))
    S = pd.DataFrame(L); S.to_csv(O/'three_summary.csv', index=False, float_format='%.5g'); return S
def dev48():
    a = pd.read_csv(O/'dev48_per_input.csv.gz'); b = a.groupby(['world', 'model', 'policy', 'family', 'block'])[['L', 'gain', 'gain_H1']].mean(); fb = b.reset_index(); H = fb[fb.model == '-'].pivot_table(index=['world', 'family', 'block'], columns='policy', values='L'); L = []; F = []
    for (w, m), k in fb[fb.model != '-'].groupby(['world', 'model'], sort=False):
        for gn, fs in {**{f: [f] for f in FAM}, **GR}.items():
            q = k[k.family.isin(fs)]; lv = q.pivot_table(index='policy', columns='block', values='L'); ga = q.pivot_table(index='policy', columns='block', values='gain'); gh = q[q.policy == 'fixed'].groupby('block').gain_H1.mean(); h = H.loc[w].loc[fs].groupby('block').mean()
            d = dict(world=w, model=m, group=gn, H0=h.H0.mean(), H1=h.H1.mean(), **{p: lv.loc[p].mean() for p in P}, gain_H1=gh.mean(), blocks_H1=int((gh > 0).sum()), **{f'gain_{p}': ga.loc[p].mean() for p in P[1:]}, **{f'blocks_{p}': int((ga.loc[p] > 0).sum()) for p in P[1:]}); L.append(d)
    S = pd.DataFrame(L); S.to_csv(O/'dev48_summary.csv', index=False, float_format='%.5g'); return S
if __name__ == '__main__':
    if 'three' in sys.argv: print(three().round(2).to_string(index=False)); m = pd.read_csv(O/'three_mismatch.csv'); print(m.groupby(['world', 'model', 'route']).rms.median().unstack().round(3))
    if 'dev48' in sys.argv: S = dev48(); print(S[S.group.isin(GR)].round(2).to_string(index=False)); print(S[S.model.isin(['C6|C6', 'RTgen|refit', 'RTraw|refit', 'RTgen|C6', 'RTraw|C6']) & S.group.isin(FAM)].round(2).to_string(index=False)); m = pd.read_csv(O/'dev48_mismatch.csv'); print(m.groupby(['world', 'model']).rms.agg(['mean', 'median', 'min', 'max']).round(3)); print(m.groupby(['world', 'model', 'family']).rms.mean().unstack().round(3))
