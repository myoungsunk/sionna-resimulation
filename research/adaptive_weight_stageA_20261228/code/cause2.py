"""Second half of cause.py: (3) can the real-time inputs tell the situations apart, (4) the chain of the 5 s model, the stretches where Zigzag and c2t lost, and the gyro. usage: cause2.py detect|chain|detail"""
from cause import *; from scipy.stats import spearmanr
def tab(A, w=None): return A.reshape(-1, A.shape[-1])
if __name__ == '__main__':
    SH, BR, M_ = (pickle.load(open(W/f'{q}.pkl', 'rb')) for q in ('shadow', 'branch', 'm')); part = sys.argv[1]
    if part == 'detect':
        # labels on the states of F: A = weakening (m = 4) helps over 5 s; B = the update moves the heading away from the truth; C = s wrong by more than 2 sigma
        rows = []; J = {}; g_ = np.mean([(SH[q]['e']**2/np.interp(SH[q]['r'], VK, VS)).mean() for q in DR])
        for n in DR:
            sh = SH[n]; d = sh['PH']/sh['S']*sh['nu']; e = np.repeat(sh['e'][:, None], 20, 1); V = np.interp(sh['r'], VK, VS)[:, None]; now = np.stack([sh['nu'], np.abs(sh['nu']), D*d, sh['nis'], np.sign(sh['nu']*sh['hp'])], -1)
            J[n] = dict(past=inputs(sh, 1), now=np.concatenate([inputs(sh, 1), now], -1), e2=np.concatenate([inputs(sh, 1), now, np.abs(e)[..., None]], -1), eps=np.concatenate([inputs(sh, 1), now, np.sign(sh['eps'])[..., None]], -1), A=BR[n]['D5'][..., 3] > 0, B=d*sh['eps'] > 0, C=e**2 > 4*V*g_, ok=BR[n]['full5'])
            q = sh['mQ'] > 1; big = J[n]['C']; rows.append(dict(what='Qhist forecast', drive=n, large_errors=big.mean(), caught=q[big].mean(), hits_among_weakened=big[q].mean(), rank_corr=spearmanr(sh['mQ'].ravel()[::7], (e**2/V).ravel()[::7])[0]))
        print(pd.DataFrame(rows).round(3).to_string()); pd.DataFrame(rows).to_csv(RES/'cause_forecast_quality.csv', index=False, float_format='%.6g'); rows = []
        for lab in 'ABC':
            for k in ('past', 'now', 'e2', 'eps'):
                if (lab == 'C' and k in ('e2', 'eps')): continue
                for g in GROUPS:
                    tr = [n for n in DR if GRP(n) != g]; X_ = np.concatenate([tab(J[n][k][J[n]['ok']])[::3] for n in tr]); y = np.concatenate([J[n][lab][J[n]['ok']].ravel()[::3] for n in tr]); w = np.concatenate([np.full(len(J[n][lab][J[n]['ok']].ravel()[::3]), 1/J[n]['ok'].sum()/sum(GRP(a) == GRP(n) for a in tr)) for n in tr]); h = HC(max_iter=100, learning_rate=.08, max_leaf_nodes=15, min_samples_leaf=1000, l2_regularization=1., early_stopping=False, random_state=0).fit(X_, y, w/w.mean())
                    for n in [q for q in DR if GRP(q) == g]: rows.append(dict(label=lab, inputs=k, drive=n, auc=AUC(J[n][lab][J[n]['ok']].ravel(), h.predict_proba(tab(J[n][k][J[n]['ok']]))[:, 1])))
        d = pd.DataFrame(rows); d.to_csv(RES/'cause_auc.csv', index=False, float_format='%.6g'); print(show(d, 'auc', ('label', 'inputs')).drop(columns='better').round(3).to_string())
    if part == 'chain':
        rows = []; TR = {}; pol_ = lambda p: MS[np.argmax(np.concatenate([np.zeros((*p.shape[:-1], 1)), p], -1), -1)]
        A, Y, w, _ = data(SH, BR, DR, 0); hs = []
        for j in range(3): y = np.concatenate(Y)[:, j]; L = np.quantile(np.abs(y), .995); w_ = np.concatenate(w); hs.append(HR(max_iter=300, learning_rate=.1, max_leaf_nodes=63, min_samples_leaf=200, early_stopping=False, random_state=0).fit(np.concatenate(A)[::2], np.clip(y, -L, L)[::2], (w_/w_.mean())[::2]))
        for n in DR:
            sh = SH[n]; f = sh['grid']; I = inputs(sh, 0); k = BR[n]['full5']; y = BR[n]['D5'][..., 1:4]; p = np.stack([h.predict(tab(I)).reshape(I.shape[:2]) for h in hs], -1); true = np.where(np.isfinite(y), y, 0)
            for lab, m in (('linear model, seen all drives', M_['U5in'][n]), ('flexible model, seen all drives', pol_(p)), ('TRUE 5 s gain at the states of F', pol_(true)), ('TRUE 15 s gain at the states of F', pol_(np.where(np.isfinite(BR[n]['D15'][..., 1:4]), BR[n]['D15'][..., 1:4], 0)))):
                v = value(sh, sched(sh, m)); near = np.abs(np.log(m)[..., None]-LM).argmin(-1); one = np.take_along_axis(np.concatenate([np.zeros((*true.shape[:2], 1)), true], -1), near[..., None], -1)[..., 0][k].mean(); best = np.maximum(true, 0).max(-1)[k].mean(); r2 = 1-((p-y)[k][..., 2]**2).mean()/y[k][..., 2].var() if 'flex' in lab else np.nan
                rows.append(dict(arm=lab, drive=n, gain=np.median(f[0]-v[0]), one_update_5s=one, share_of_possible=one/best, R2=r2, weakened=(m > 1).mean()))
        d = pd.DataFrame(rows); d.to_csv(RES/'cause_chain.csv', index=False, float_format='%.6g'); [print(c, '\n', show(d, c).round(4).to_string()) for c in ('gain', 'one_update_5s', 'share_of_possible', 'weakened')]; print(d[d.arm.str.startswith('flex')][['drive', 'R2']].round(3).to_string())
    if part == 'detail':
        rows = []
        for n in ('Zigzag', 'c2orig', 'c2t'):
            sh = SH[n]; f = sh['grid']; m = M_['U5'][n]; (U, X, T), o, v = run(n, sched(sh, m)); ix = sh['ix']; inf, pre = o[3][ix], o[1][ix]; K = inf[..., 2]/(inf[..., 1]+inf[..., 5]*(m-1)); K1 = inf[..., 2]/inf[..., 1]; lost = D*(K1-K)*inf[..., 3]; e = sh['e'][:, None]; g = inf[..., 4]-e; b = ((sh['t']-U[0, 0])//30).astype(int); gb = ((f[2]-U[0, 0])//30).astype(int); tot = (f[3]**2-v[3]**2).mean(1)
            for i in range(gb.max()+1): j = b == i; rows.append(dict(drive=n, from_s=30*i, x=(sh['ref'][j, 0]-AX).mean(), rate=sh['rate'][j].mean(), weakened=(m[j] > 1).mean(), F_err=f[3][gb == i].mean(), U5_err=v[3][gb == i].mean(), lost_from_s_error=(lost*e)[j].sum(0).mean(), lost_from_pose_error=(lost*g)[j].sum(0).mean(), gain_deg2=tot[gb == i].sum()/len(tot)))
        d = pd.DataFrame(rows); d.to_csv(RES/'cause_stretches.csv', index=False, float_format='%.6g'); print(d.round(2).to_string())
        rows = []
        for n in DR:                                                                                              # gyro: constant bias of the drive (from the reference) taken out of the gyro
            U, X, T, x0, ks, kr = drive(n); sh = SH[n]; f = sh['grid']; dt = np.diff(U[:, 0]); y = np.r_[0, np.cumsum(.5*(U[1:, 2]+U[:-1, 2])*dt)]; bias = np.polyfit(U[:, 0], y-np.interp(U[:, 0], T[:, 0], T[:, 3]), 1)[0]; Ug = U.copy(); Ug[:, 2] -= bias; Xi = X.copy(); Xi[sh['ix'], 1] -= sh['e']
            for lab, a, b in (('gyro without constant bias', Ug, X), ('s without error', U, Xi), ('both', Ug, Xi)): v = grid(U, T, full(a, b, ks, kr, x0, np.ones((len(X), 20)), 0, P0)[0]); rows.append(dict(arm=lab, drive=n, gain=np.median(f[0]-v[0]), head=np.median(v[0]), mse=(v[0]**2).mean()))
        d = pd.DataFrame(rows); d.to_csv(RES/'cause_gyro.csv', index=False, float_format='%.6g'); t = show(d, 'gain'); t['head'] = show(d, 'head')['mean']; t['mse'] = show(d, 'mse')['mean']; print(t.round(3).to_string())
