"""Applies the criteria written in two_station.py."""
import pandas as pd
d = pd.read_csv('../results/two_station_all.csv'); pd.set_option('display.width', 250, 'display.max_columns', 40); T = []
for (n, s), g in d.groupby(['drive', 'start'], sort=False):
    v = lambda k: g[(g.set == k) & (g.variant == 'full')].iloc[0]; bh, bx = min(v('H0')['head'], v('H1')['head']), min(v('H0').xy, v('H1').xy)
    for var, k in [('full', k) for k in ('nominal22', 'ends3', 'both_ends', 'nadir_end', 'nadir_other', 'opposite_other', 'same_side', 'nominal1')]+[('S+range22', 'both_ends'), ('S+range22', 'nadir_end')]:
        e = g[(g.set == k) & (g.variant == var)]; w = (e['head'] < bh) & (e.xy < bx); m = e['head'].median() < bh and e.xy.median() < bx
        T.append(dict(drive=n, start=s, variant=var, set=k, n=len(e), H0=v('H0')['head'], H1=v('H1')['head'], head_med=e['head'].median(), head_max=e['head'].max(), H0_xy=v('H0').xy, H1_xy=v('H1').xy, xy_med=e.xy.median(), xy_max=e.xy.max(), wins=int(w.sum()), mirror_pairs=int((e.mirror > 0).sum()), static=e.static.median(), verdict='pass' if w.all() else 'partial' if m else 'fail'))
T = pd.DataFrame(T); T.round(3).to_csv('../results/two_station_summary.csv', index=False)
for q, lab in ((T[T.start == 'data'], 'eight, data start'), (T[(T.start == 'data') & ~T.drive.isin(['Loop', 'Zigzag'])], 'six others')):
    a = q.groupby(['variant', 'set'], sort=False).agg(head=('head_med', 'mean'), xy=('xy_med', 'mean'), worst=('head_max', 'max'), wins=('wins', 'sum'), n=('n', 'sum'), p=('verdict', lambda x: (x == 'pass').sum()), part=('verdict', lambda x: (x == 'partial').sum()), fail=('verdict', lambda x: (x == 'fail').sum()), static=('static', 'median')); print(lab, q.drop_duplicates('drive')[['H0', 'H1', 'H0_xy', 'H1_xy']].mean().round(2).to_dict()); print(a.round(3).to_string())
print(T[T.set.isin(['ends3', 'both_ends', 'nadir_end'])].round(2).drop(columns=['H0_xy', 'H1_xy', 'static']).to_string())
