"""Verdicts of rules.py from the stored tables. usage: summary.py KIT_TABLES"""
from feat import *; import pandas as pd, pickle, glob, hashlib
from rules import CRIT, MAIN
RES = Path(__file__).resolve().parent.parent/'results'; ok = lambda g, h: dict(mean=np.mean(g), median=np.median(g), better=int((np.array(g) > 0).sum()), harm_median=np.median(h), passes=bool(np.median(g) >= CRIT['gain_median_deg'] and (np.array(g) > 0).sum() >= CRIT['groups_better'] and np.median(h) <= CRIT['harm_median_cm']))
SH, M = (pickle.load(open(W/f'{q}.pkl', 'rb')) for q in ('shadow', 'm')); rows = []
b = pd.read_csv(sys.argv[1]+'/paired_seed.csv').query("baseline=='F' and candidate=='both'"); g1, h1 = {}, {}
for n in DR: f, v = (value(SH[n], sched(SH[n], M[a][n])) for a in ('F', 'U5')); q = b[b.drive == n]; g1[n] = np.median((f[0]-v[0])-q.gain_deg.to_numpy()); h1[n] = np.median((v[1]-f[1])-q.harm_cm.to_numpy())
g = pd.read_csv(RES/'a6_group.csv'); g = g[~g.candidate.str.startswith('U5 order')]
for (x, y), q in g.groupby(['baseline', 'candidate'], sort=False): rows.append(dict(comparison=f'{y} against {x}', **q.set_index('route').gain_deg[GROUPS].round(3), **ok(q.gain_deg, q.harm_cm)))
rows.append(dict(comparison='U5 against both', **pd.Series(groups(g1)).round(3), **ok(list(groups(g1).values()), list(groups(h1).values()))))
for p in sorted(glob.glob(str(RES/'ceiling_*.csv'))): d = pd.read_csv(p).set_index('drive'); q = d[['gain_deg', 'harm_cm']].groupby(GRP).mean().loc[GROUPS]; rows.append(dict(comparison='CEILING '+d.ceiling.iloc[0], **q.gain_deg.round(3), **ok(q.gain_deg, q.harm_cm)))
d = pd.DataFrame(rows); d.to_csv(RES/'VERDICTS.csv', index=False, float_format='%.4g'); print(d.round(3).to_string())
print('rules.py', hashlib.sha256((Path(__file__).parent/'rules.py').read_bytes()).hexdigest())
