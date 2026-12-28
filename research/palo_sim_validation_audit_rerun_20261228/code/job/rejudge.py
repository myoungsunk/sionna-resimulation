"""B4 (old height), B6 speed, B6 body, equal time: one median over all runs (first version) against seed median then noise-set median (written rule)."""
import pandas as pd, numpy as np, sys
D = sys.argv[1]; O = ['Loop', 'Zigzag', 'B', 'b_seam055', 'c2a', 'c2s', 'c2orig', 'c2t']; pd.set_option('display.width', 250, 'display.max_rows', 300)
def med(d, k, v='head'): return {'pooled': d.groupby(k)[v].median(), 'stepwise': d.groupby(k+['set'])[v].median().groupby(k).median()}
def gains(m, key, lab_r, lab_s, base=None):
    o = {}
    for w in ('W1', 'W2'): r = m[(*key, 'W1', lab_r)].loc[O]; s = m[(*key, w, lab_s)].loc[O]; e = r-s; b = m[(*base, w, lab_s)].loc[O] if base else s; o[w] = (e.mean(), int((e > 0).sum()), (s-b).mean())
    return o
R = []
d = pd.read_csv(f'{D}/b6_speed.csv.gz')
for ag, m in med(d, ['speed', 'interval', 'world', 'arm', 'drive']).items():
    for v in sorted(d.speed.unique()):
        for T in sorted(d.interval.unique()): g = gains(m, (v, T), 'DR+range', 'DR+range+s', (.02, .3)); R.append(dict(test='B6 speed (one pass)', cond=f'{v} m/s, {T} s', agg=ag, helps=all(a > 0 and n >= 6 for a, n, _ in g.values()), hurts=all(c > 1 for *_, c in g.values()), W1=g['W1'], W2=g['W2']))
d = pd.read_csv(f'{D}/b7.csv.gz'); d['skew'] = d['skew'].astype(str)
for ag, m in med(d, ['speed', 'interval', 'skew', 'world', 'arm', 'drive']).items():
    for v in sorted(d.speed.unique()):
        for T in sorted(d.interval.unique()):
            g = gains(m, (v, T, '32 ms'), 'DR+range', 'DR+range+s', (.02, T, '32 ms')); sk = all((m[(v, T, '32 ms', w, 'DR+range+s')]-m[(v, T, '0', w, 'DR+range+s')]).mean() > .5 for w in ('W1', 'W2')); R.append(dict(test='B6 equal time', cond=f'{v} m/s, {T} s', agg=ag, helps=all(a > 0 and n >= 6 for a, n, _ in g.values()), hurts=all(c > 1 for *_, c in g.values()), skew=sk, W1=g['W1'], W2=g['W2']))
d = pd.read_csv(f'{D}/b6_body.csv.gz')
for ag, m in med(d, ['dx', 'person', 'world', 'arm', 'drive']).items():
    for x in sorted(d.dx.unique()): g = gains(m, (x, 'person'), 'DR+range', 'DR+range+s', (x, 'no person')); R.append(dict(test='B6 person', cond=f'dx {x} m', agg=ag, helps=all(a > 0 and n >= 6 for a, n, _ in g.values()), hurts=all(c > 1 for *_, c in g.values()), W1=g['W1'], W2=g['W2']))
r = pd.DataFrame(R)
for w in ('W1', 'W2'): r[w] = r[w].map(lambda t: '%+.2f %d/8 rise %+.2f' % t)
r.to_csv(sys.argv[2], index=False); p = r.pivot_table(index=['test', 'cond'], columns='agg', values=['helps', 'hurts', 'W1', 'W2'], aggfunc='first'); p['changed'] = (p['helps', 'pooled'] != p['helps', 'stepwise']) | (p['hurts', 'pooled'] != p['hurts', 'stepwise']); print(p.to_string())
