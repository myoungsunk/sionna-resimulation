"""Rules 1a-1g. usage: rot_recheck.py <folder of rotation.py + c6_snapshot> <original triples.csv> <out>. Pair finding is the original rotation.py, imported unchanged."""
import sys, io, contextlib; from pathlib import Path; import numpy as np, pandas as pd
R, ORIG, O = map(Path, sys.argv[1:4]); sys.path.insert(0, str(R)); import rotation
M = {'hold': 'Q', 'one': 'Qonly', 'past': 'past', 'two': 'pred'}; NB = 10000
def triples(d):
    with contextlib.redirect_stdout(io.StringIO()): s, o = rotation.calc(d)
    t = pd.DataFrame(o); return s, t
def add_past(t, d):
    """control f: the past s alone, cosine projection. The gyro angles are recovered exactly as rotation.py builds them."""
    with np.load(rotation.root/'c6_snapshot/inputs'/f'{d}.npz', allow_pickle=False) as f: U, (t0, t1) = f['U'], f['win']
    U = U[(U[:, 0] >= t0) & (U[:, 0] <= t1)]; yaw = np.r_[0, np.cumsum((U[1:, 2]+U[:-1, 2])*.5*np.diff(U[:, 0]))]
    def phi(x): k = np.maximum(np.searchsorted(U[:, 0], x, 'right')-1, 0); return yaw[k]+U[k, 2]*np.maximum(0, x-U[k, 0])
    b = 2*(phi(t.check.values)-phi(t.now.values)); assert np.allclose(t.Q*np.cos(b), t.Qonly, atol=1e-12); a = 2*(phi(t.check.values)-phi(t.previous.values)); t['past'] = t.Qprev*np.cos(a); t['turn_past_deg'] = np.rad2deg(a/2); t['turn_now_deg'] = np.rad2deg(b/2); return t
def episodes(t):
    s = t.sort_values('previous'); e, k, lab = -np.inf, -1, {}
    for i, p, c in zip(s.index, s.previous, s.check):
        if p > e: k += 1
        e = max(e, c); lab[i] = k
    return t.index.map(lab)
rm = lambda e2, w: np.sqrt((e2*w[:, None]).sum(0)/w.sum())
def score(t, w):
    e2 = np.stack([(t[c]-t.Qtest)**2 for c in M.values()], 1); return rm(e2, w)
def boot(t, w, g):
    e2 = np.stack([(t[c]-t.Qtest)**2 for c in M.values()], 1)*w[:, None]; ep = t.ep.values; n = ep.max()+1; S = np.zeros((n, 4)); np.add.at(S, ep, e2); W = np.bincount(ep, w, n); ix = g.integers(0, n, (NB, n)); return np.sqrt(S[ix].sum(1)/W[ix].sum(1)[:, None]), np.sqrt(S/W[:, None])
def verdict(d, lo, hi, ep):
    n = len(ep); p = int((ep > 0).sum()); q = int((ep < 0).sum())
    if n < 6: return 'cannot be judged'
    return 'better' if lo > 0 and p >= 5*n/6 else 'worse' if hi < 0 and q >= 5*n/6 else 'not settled'
rows, eps, T = [], [], {}; ref = pd.read_csv(ORIG)
for d in ['Loop', 'Zigzag', 'B', 'b_seam055', 'c2a', 'c2s', 'c2t', 'c2orig']:
    new = d not in ('Loop', 'Zigzag', 'B'); s, t = triples(d)
    if not len(t): print(d, 'no prediction'); continue
    if not new: r = ref[ref.drive == d].reset_index(drop=True); print(d, 'original reproduced, max diff', np.abs(t.iloc[:, 1:].values-r.iloc[:, 1:].values).max())
    t = add_past(t, d); t['ep'] = episodes(t); assert t.groupby('check').ep.nunique().max() == 1; T[d] = t; g = np.random.default_rng(20261228); one = np.ones(len(t)); vc = t.check.value_counts()
    for how in ('original', 'latest', 'earliest', 'equal weight'):
        q, w = (t, one) if how == 'original' else (t, 1/t.check.map(vc).values) if how == 'equal weight' else (lambda z: (z, np.ones(len(z))))(t.sort_values('now').drop_duplicates('check', keep='last' if how == 'latest' else 'first').sort_index())
        a = score(q, w); b, E = boot(q, w, np.random.default_rng(20261228)); r = dict(drive=d, extra=new, how=how, n=len(q), scoring_obs=q.check.nunique(), episodes=int(t.ep.max()+1), max_reuse=int(q.check.value_counts().max()), **{'rmse_'+k: v for k, v in zip(M, a)})
        for nm, j in (('one', 1), ('hold', 0), ('past', 2)):
            lo, hi = np.quantile(b[:, j]-b[:, 3], [.025, .975]); r.update({f'd_{nm}': a[j]-a[3], f'lo_{nm}': lo, f'hi_{nm}': hi, f'eppos_{nm}': int((E[:, j] > E[:, 3]).sum()), f'v_{nm}': verdict(a[j]-a[3], lo, hi, E[:, j]-E[:, 3])})
        lo, hi = np.quantile(np.minimum(b[:, 1], b[:, 2])-b[:, 3], [.025, .975]); r.update(d_best1=min(a[1], a[2])-a[3], lo_best1=lo, hi_best1=hi); rows.append(r)
        if how == 'latest': eps += [dict(drive=d, episode=k, start=z.previous.min(), end=z.check.max(), n_predictions=int((t.ep == k).sum()), n_scoring=len(z), **{'rmse_'+m: v for m, v in zip(M, E[k])}) for k, z in q.groupby('ep')]
    G = np.random.default_rng(20261228); L = [z.values for _, z in t.reset_index().groupby('check')['index']]; D = []
    for _ in range(1000): q = t.loc[[z[G.integers(len(z))] for z in L]]; a = score(q, np.ones(len(q))); D.append((a[1]-a[3], a[3]))
    D = np.array(D); print(d, '1000 random picks: one-two %.3f..%.3f, two %.3f..%.3f' % (*np.quantile(D[:, 0], [.025, .975]), *np.quantile(D[:, 1], [.025, .975])))
A = pd.DataFrame(rows); A.to_csv(O/'rotation_rescored.csv', index=False, float_format='%.6g'); pd.DataFrame(eps).to_csv(O/'rotation_episodes.csv', index=False, float_format='%.6g'); pd.concat(T.values()).to_csv(O/'rotation_predictions.csv', index=False, float_format='%.6g')
pd.set_option('display.width', 250, 'display.max_columns', 50); f = lambda c: A[['drive', 'how']+c].round(3).to_string(index=False)
print(f(['n', 'scoring_obs', 'episodes', 'max_reuse', 'rmse_hold', 'rmse_one', 'rmse_past', 'rmse_two'])); print(f(['d_one', 'lo_one', 'hi_one', 'eppos_one', 'v_one', 'd_hold', 'lo_hold', 'hi_hold', 'eppos_hold', 'v_hold'])); print(f(['d_past', 'lo_past', 'hi_past', 'eppos_past', 'v_past', 'd_best1', 'lo_best1', 'hi_best1']))
print(pd.DataFrame(eps).round(3).to_string(index=False))
# pooled, episodes resampled inside drives; prints only
for nm, S in (('Loop+Zigzag+B', ['Loop', 'Zigzag', 'B']), ('all eight', list(T))):
    g = np.random.default_rng(20261228); s = 0.; w = 0.; a = 0; b = 0
    for d in S: q = T[d].sort_values('now').drop_duplicates('check', keep='last'); e2 = np.stack([(q[c]-q.Qtest)**2 for c in M.values()], 1); n = T[d].ep.max()+1; U = np.zeros((n, 4)); np.add.at(U, q.ep.values, e2); W = np.bincount(q.ep, minlength=n); ix = g.integers(0, n, (NB, n)); s = s+U[ix].sum(1); w = w+W[ix].sum(1); a = a+U.sum(0); b += W.sum()
    r = np.sqrt(a/b); z = np.sqrt(s/w[:, None]); print('pooled', nm, 'n', b, dict(zip(M, r.round(3))), 'one-two %.3f [%.3f, %.3f]' % (r[1]-r[3], *np.quantile(z[:, 1]-z[:, 3], [.025, .975])), 'past-two %.3f [%.3f, %.3f]' % (r[2]-r[3], *np.quantile(z[:, 2]-z[:, 3], [.025, .975])))
