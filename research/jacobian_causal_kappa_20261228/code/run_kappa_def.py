"""Old and new sample definition of the s kappa side by side. Needs nothing but the eight drives."""
from kappa_def import *
PO = ('diag', 'turn', 'both')
def f(n):
    U, X, T = get(n); KO, RM = kappas(n); KN, _ = kappas_new(n); K = dict(old=KO, new=KN); c = {**C22, 'ks': 0, 'kr': 0}; use = np.flatnonzero(np.isfinite(X[:, 1])); z = still(U, 1.); zero = np.zeros((len(X), 20), bool); J, L = [], []
    def add(df, jac, kap, zn='no', pol='fixed', kp='all', **e): J.append(kernj.opt(c, 1, 1, jac, K[df]['s'][kap], K[df]['r'][kap], z if zn != 'no' else None, **e)); L.append(dict(drive=n, definition=df, jac=jac, kap=kap, zupt=zn, pol=pol, kp=kp))
    for df in K:
        for jac, kap in (('table', 'whole'), ('table', 'online'), ('exact', 'online')):
            add(df, jac, kap)
            if jac == 'exact': add(df, jac, kap, 'causal 1 s')
            add(df, jac, kap, pol='none left out', kp='kept', ctl=zero, kept=RM['s']); J[-1]['pol'] = 'ctl'
            for p in PO:
                add(df, jac, kap, pol=p); J[-1]['pol'] = p
                add(df, jac, kap, pol=p, kp='kept', kept=RM['s']); J[-1]['pol'] = p
    o = kernj.run(U, X, T, J); W, wi = [], []
    for i, l in enumerate(L):       # new definition, whole-drive kappa of the kept packets
        if (l['definition'], l['kap'], l['kp']) == ('new', 'whole', 'kept'):
            m = zero if l['pol'] == 'none left out' else o['drop'][:, next(j for j, q in enumerate(L) if q['definition'] == 'new' and q['kap'] == 'whole' and q['pol'] == l['pol'] and q['kp'] == 'all')]
            W.append(kernj.opt(c, 1, 1, l['jac'], kappa_kept_whole(U, X, RM['s'], m), KN['r']['whole'], pol=J[i]['pol'], ctl=J[i]['ctl'])); wi.append(i)
    w = kernj.run(U, X, T, W)
    for a, i in enumerate(wi):
        for k in ('head', 'xy', 'nees'): o[k][i] = w[k][a]
    r = [dict(**l, head=np.median(o['head'][i]), xy=np.median(o['xy'][i]), nees=np.median(o['nees'][i])) for i, l in enumerate(L)]; key = lambda l: (l['definition'], l['jac'], l['kap']); base = {key(l): o['head'][i] for i, l in enumerate(L) if l['pol'] == 'fixed' and l['zupt'] == 'no'}
    for i, l in enumerate(L):
        if l['pol'] != 'fixed': r[i]['gain'] = np.median(base[key(l)]-o['head'][i]); r[i]['max_seed_diff'] = np.abs(base[key(l)]-o['head'][i]).max()
    st = pd.read_csv(RES/'policy_runs.csv', keep_default_na=False, na_values=['']); st = st[st.drive == n]
    for i, l in enumerate(L):
        if l['definition'] == 'old' and l['pol'] in PO: r[i]['c_shift'] = st[(st.jac == l['jac']) & (st.kap == l['kap']) & (st.pol == l['pol']) & (st.kp == l['kp'])].c_shift.iloc[0]; r[i]['stored_diff'] = abs(st[(st.jac == l['jac']) & (st.kap == l['kap']) & (st.pol == l['pol']) & (st.kp == l['kp'])]['head'].iloc[0]-r[i]['head'])
    for df in ('new',):      # rolls: generator and order of run_all.py
        g = np.random.default_rng([20261228, O.index(n)])
        for jac, kap in (('table', 'online'), ('exact', 'online')):
            J2, tag = [], []
            for i, l in enumerate(L):
                if key(l) != (df, jac, kap) or l['pol'] not in PO: continue
                for _ in range(20): m = np.zeros((len(X), 20), bool); m[use] = np.roll(o['drop'][:, i][use], int(g.integers(1, len(use))), axis=0); J2.append(kernj.opt(c, 1, 1, jac, K[df]['s'][kap], K[df]['r'][kap], pol='ctl', ctl=m, kept=RM['s'] if l['kp'] == 'kept' else None)); tag.append(i)
            w = kernj.run(U, X, T, J2); d = np.array([np.median(w['head'][j]-o['head'][i]) for j, i in enumerate(tag)]); tag = np.array(tag)
            for i in np.unique(tag): r[i]['c_shift'] = np.median(d[tag == i])
    miss = np.flatnonzero(~np.isfinite(X[:, 1])); return r, dict(drive=n, packets=len(X), missing_s=len(miss), missing_at_s=' '.join('%.1f' % v for v in X[miss, 0]-X[0, 0]), whole_old=KO['s']['whole'][0], whole_new=KN['s']['whole'][0], online_end_old=KO['s']['online'][-1], online_end_new=KN['s']['online'][-1], online_max_rel_diff=np.abs(KO['s']['online']/KN['s']['online']-1)[use].max())
if __name__ == '__main__':
    with Pool(4) as p: R = p.map(f, O, chunksize=1)
    d = pd.DataFrame(sum([r[0] for r in R], [])); d.to_csv(RES/'kappa_def_runs.csv', index=False); m = pd.DataFrame([r[1] for r in R]); m.to_csv(RES/'kappa_def_samples.csv', index=False); pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_rows', 200, 'display.max_colwidth', 60); print(m.round(4).to_string()); print('missing s in all', m.missing_s.sum(), 'of', m.packets.sum())
    print('\nTEST nothing left out against no policy, largest difference over seeds [deg]'); t = d[d.pol == 'none left out'].pivot_table(index=['definition', 'jac', 'kap'], columns='drive', values='max_seed_diff', sort=False)[O]; print(t.map(lambda v: '%.1e' % v).to_string()); assert t.loc['new'].to_numpy().max() < 1e-9 and t.loc['old'].to_numpy().max() > 1e-6; print('PASS: equal under the new definition, not under the old one')
    q = d[(d.pol == 'fixed')]
    for v, nd in (('head', 3), ('xy', 2), ('nees', 2)): t = q.pivot_table(index=['jac', 'kap', 'zupt', 'definition'], columns='drive', values=v, sort=False)[O].sort_index(level=[0, 1, 2], sort_remaining=False); t['mean'] = t.mean(axis=1); print(v); print(t.round(nd).to_string())
    e = pd.read_csv(RES/'ekf_runs.csv', dtype={'step': str}, keep_default_na=False, na_values=['']); e = e[e.arm == 'DR+range+s']; g = lambda **k: e[np.logical_and.reduce([e[a] == b for a, b in k.items()])].set_index('drive')['head'][O].to_numpy(); h = lambda **k: q[np.logical_and.reduce([q[a] == b for a, b in dict(definition='old', **k).items()])].set_index('drive')['head'][O].to_numpy()
    print('old policy rows repeat policy_runs.csv, max diff %.1e' % d.stored_diff.max()); print('old definition repeats the stored results, max diff %.1e' % max(np.abs(g(step='4', kap='online')-h(jac='table', kap='online', zupt='no')).max(), np.abs(g(step='4', kap='whole')-h(jac='table', kap='whole', zupt='no')).max(), np.abs(g(step='5', zupt='no', offset=3)-h(jac='exact', kap='online', zupt='no')).max(), np.abs(g(step='5', zupt='causal 1 s', offset=3)-h(jac='exact', kap='online', zupt='causal 1 s')).max()))
    print('\npolicies'); V = {}
    for (jac, kap, po, kp, df), z in d[d.pol.isin(PO)].groupby(['jac', 'kap', 'pol', 'kp', 'definition'], sort=False): z = z.set_index('drive').loc[O]; c = z.c_shift; V[jac, kap, po, kp, df] = (z['head'].mean(), z.gain.mean(), z.gain.drop('Loop').mean(), int((z.gain > 0).sum()), z.gain.min(), int((c > 0).sum()) if c.notna().any() else -1)
    t = pd.DataFrame(V, index=['mean', 'gain', 'gain_no_Loop', 'better', 'worst', 'beats_shift']).T; t['M1'] = (t.gain > 0) & (t.gain_no_Loop > 0); t['M2'] = t.better >= 6; t['M3'] = t.worst >= -.5; t['M4'] = np.where(t.beats_shift < 0, 'not run', (t.beats_shift >= 6).astype(str)); t['all_pass'] = t.M1 & t.M2 & t.M3 & (t.M4 == 'True'); print(t.sort_index(level=[0, 1, 2, 3], sort_remaining=False).round(3).to_string())
