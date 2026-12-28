"""A6: the 5 s gain model, leave one route group out. See rules.py. usage: u5.py"""
from branch import *; from scipy.interpolate import PchipInterpolator
from rules import LAM; LM = np.log(MS); GM = np.arange(100, 401)/100.; LGM = np.log(GM); LEN = 5
def inputs(sh, rf): return np.concatenate([sh['B'], sh['E']]+([np.broadcast_to(sh['RF'][:, None], (*sh['V'].shape, sh['RF'].shape[1]))] if rf else []), -1)
def data(SH, BR, names, rf):
    w_ = {}; gr = [GRP(n) for n in names]; A, Y, w = [], [], []
    for n in names: k = BR[n]['full5']; A.append(inputs(SH[n], rf)[k].reshape(k.sum()*20, -1)); Y.append(np.concatenate([BR[n]['D5'][k][..., 1:4], BR[n]['X5'][k][..., 1:4]], -1).reshape(-1, 6)); w.append(np.full(len(Y[-1]), 1/len(Y[-1])/gr.count(GRP(n))/len(set(gr))))
    return A, Y, w, gr
def ridge(A, Y, w, lam):
    A, Y, w = np.concatenate(A), np.concatenate(Y), np.concatenate(w); mu = w@A; sd = np.sqrt(w@(A-mu)**2).clip(1e-9); my = w@Y; sy = np.sqrt(w@(Y-my)**2).clip(1e-12); Q = (A-mu)/sd; G = (Q*w[:, None]).T@Q; r = (Q*w[:, None]).T@((Y-my)/sy); return [dict(mu=mu, sd=sd, my=my, sy=sy, b=np.linalg.solve(G+l*np.eye(len(G)), r)) for l in lam]
def pred(f, A): return ((A-f['mu'])/f['sd'])@f['b']*f['sy']+f['my']
def train(SH, BR, names, rf):
    A, Y, w, gr = data(SH, BR, names, rf); err = np.zeros(len(LAM)); ug = list(dict.fromkeys(gr))
    if len(ug) > 1:
        for g in ug:
            i = [j for j, q in enumerate(gr) if q != g]; o = [j for j, q in enumerate(gr) if q == g]; W_ = [np.full(len(Y[j]), 1/len(Y[j])/sum(gr[a] == gr[j] for a in i)/(len(ug)-1)) for j in i]; F_ = ridge([A[j] for j in i], [Y[j] for j in i], W_, LAM); sy = F_[0]['sy'][:3]
            for a, f in enumerate(F_): err[a] += np.mean([(((pred(f, A[j])-Y[j])[:, :3]/sy)**2).mean() for j in o])/len(ug)
    a = int(np.argmin(err)); f = ridge(A, Y, w, [LAM[a]])[0]; f.update(lam=LAM[a], inner=err); m = [choose(f, x) for x in A]; f['cbar'] = 1/sum((q*(1/v)).sum() for q, v in zip(w, m)); return f
def choose(f, A):
    p = pred(f, A); z = np.zeros((len(p), 1)); d, x = np.concatenate([z, p[:, :3]], 1), np.concatenate([z, p[:, 3:]], 1); gd, gx = PchipInterpolator(LM, d.T)(LGM), PchipInterpolator(LM, x.T)(LGM); gd = np.where(gx <= 1e-12, gd, -np.inf); j = np.argmax(gd > gd.max(0)-1e-12, 0); m = GM[j]; m = np.where(gd.max(0) > 0, m, 1.); return np.where((np.abs((A-f['mu'])/f['sd']) > 4).any(1), 1., m)
def shuffled(sh, m, g):
    r = np.digitize(sh['r'], (.8, 2.))*2+(sh['rate'] >= 2); o = m.copy()
    for c in np.unique(r): i = np.flatnonzero(r == c); o[i] = m[g.permutation(i)]
    return o
if __name__ == '__main__':
    SH, BR = (pickle.load(open(W/f'{q}.pkl', 'rb')) for q in ('shadow', 'branch')); m = {a: {} for a in ('U5', 'C(U5)', 'U5-RF', 'C(U5-RF)', 'U5in', 'U5RFin')}; fit, r2 = [], []
    for g in GROUPS+['none']:
        tr = [n for n in DR if GRP(n) != g]; te = [n for n in DR if GRP(n) == g] or DR
        for lab, rf in (('U5', 0), ('U5-RF', 1)):
            f = train(SH, BR, tr, rf); fit.append(dict(left_out=g, model=lab, lam=f['lam'], const=f['cbar'], **{f'inner_{l}': e for l, e in zip(LAM, f['inner'])}, **{f'b4_{i}': v for i, v in enumerate(f['b'][:, 2])}))
            for n in te:
                A = inputs(SH[n], rf); q = choose(f, A.reshape(-1, A.shape[-1])).reshape(A.shape[:2])
                if g == 'none': m['U5RFin' if rf else 'U5in'][n] = q; continue
                m[lab][n] = q; m[f'C({lab})'][n] = np.full(A.shape[:2], f['cbar']); k = BR[n]['full5']; p = pred(f, A[k].reshape(-1, A.shape[-1]))[:, 2]; y = BR[n]['D5'][k][..., 3].ravel(); r2.append(dict(model=lab, drive=n, corr=np.corrcoef(p, y)[0, 1], R2=1-((p-y)**2).mean()/y.var(), sign_right=(np.sign(p) == np.sign(y)).mean(), base_rate=max((y > 0).mean(), (y < 0).mean()), pred_gain_chosen=np.nan, weakened=(q > 1).mean(), mean_m=q.mean(), at4=(q >= 4).mean()))
    m['Qhist'] = {n: SH[n]['mQ'] for n in DR}; m['Chist'] = {n: np.full(SH[n]['mQ'].shape, SH[n]['cQ']) for n in DR}; m['F'] = {n: np.ones(SH[n]['mQ'].shape) for n in DR}; pickle.dump(m, open(W/'m.pkl', 'wb')); pd.DataFrame(fit).to_csv(RES/'a6_fit.csv', index=False, float_format='%.6g'); R = pd.DataFrame(r2); R.to_csv(RES/'a6_prediction.csv', index=False, float_format='%.6g'); print(pd.DataFrame(fit).iloc[:, :7].round(4).to_string()); print(R.round(3).to_string())
    V = {}; big = 1e9
    for n in DR:
        for a in m: V[a, n] = value(SH[n], sched(SH[n], m[a][n]))
        (U, X, T), o, _ = run(n); drop = SH[n]['both']                           # 'both' needs the current state of its own filter: taken from the kit (score1s arm), see below
    K = pd.read_csv(sys.argv[1]+'/paired_drive.csv').query("baseline=='F' and candidate=='both'").set_index('drive'); rows = []
    for a, b in [('F', x) for x in ('U5', 'U5-RF', 'C(U5)', 'C(U5-RF)', 'Qhist', 'Chist', 'U5in', 'U5RFin')]+[('C(U5)', 'U5'), ('Qhist', 'U5'), ('U5', 'U5-RF'), ('Chist', 'Qhist')]:
        for n in DR: rows.append(dict(baseline=a, candidate=b, drive=n, gain_deg=np.median(V[a, n][0]-V[b, n][0]), harm_cm=np.median(V[b, n][1]-V[a, n][1]), head=np.median(V[b, n][0])))
    for n in DR: rows.append(dict(baseline='F', candidate='both', drive=n, gain_deg=K.gain_deg[n], harm_cm=K.harm_cm[n]))
    for s in range(20):
        g = np.random.default_rng(1000+s)
        for n in DR: v = value(SH[n], sched(SH[n], shuffled(SH[n], m['U5'][n], g))); rows.append(dict(baseline='F', candidate=f'U5 order {s}', drive=n, gain_deg=np.median(V['F', n][0]-v[0]), harm_cm=np.median(v[1]-V['F', n][1])))
    d = pd.DataFrame(rows); d.to_csv(RES/'a6_drive.csv', index=False, float_format='%.6g'); d['route'] = d.drive.map(GRP); g = d.groupby(['baseline', 'candidate', 'route'], sort=False)[['gain_deg', 'harm_cm']].mean().reset_index(); g.to_csv(RES/'a6_group.csv', index=False, float_format='%.6g'); t = g.pivot(index=['baseline', 'candidate'], columns='route', values='gain_deg')[GROUPS]; h = g.pivot(index=['baseline', 'candidate'], columns='route', values='harm_cm')[GROUPS]; t['mean'], t['median'], t['better'], t['harm_med'] = t[GROUPS].mean(1), t[GROUPS].median(1), (t[GROUPS] > 0).sum(1), h.median(1); q = t.index.get_level_values(1).str.startswith('U5 order'); print(t[~q].round(3).to_string()); print('order control: mean over groups', np.sort(t[q]['mean'].to_numpy()).round(3)); print('U5 mean', t.loc[('F', 'U5'), 'mean'])
