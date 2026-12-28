"""Why did a better forecast of the s error not improve the heading? Exploratory, same eight drives, all definitions written before this script was first run. Truth = reference pose.
Update of the heading by one s: d = K nu, nu = s - h(state) = e + g, e = s error at the true pose, g = h(true) - h(state) = the part that comes from the filter's own pose error. d = K e + K g.
(1) where: change of the squared heading error (F minus arm) per second, summed in 30 s blocks.  (2) what was wrong at the weakened updates: |e| against |g|, and heading error before the update.
(3) what the choice made with the truth uses.  Runs: m from the TRUE e^2 (a perfect forecast of the s error, cap 4 and no cap); m = 4 only when the update moves the heading away from the truth (sign of the present heading error known, nothing else);
    the same sign rule when s has no error at all; ideal s, ideal range, no start error one by one.  (4) chain of the 5 s model fitted on all drives: forecast, one update, whole drive; the TRUE 5 s gain used as the forecast; a flexible model."""
from u5 import *; from sklearn.ensemble import HistGradientBoostingRegressor as HR, HistGradientBoostingClassifier as HC; from sklearn.metrics import roc_auc_score as AUC
@njit(parallel=True, cache=True)
def signrun(U, X, KS, KR, x0, P0, rt, thr, big):
    """m = big if d*eps > 0 and |eps| > thr (rad); rt = reference heading per tick"""
    n, N, S = len(U), len(X), len(x0); HI = np.empty((n, 5, S)); M = np.ones((N, S))
    for q in prange(S):
        s = np.zeros(5); s[:3] = x0[q]; P = P0.copy(); xi = 0; HI[0, :, q] = s
        for k in range(1, n):
            dt = U[k, 0]-U[k-1, 0]; prop(s, P, dt, U[k, 1], .5*(U[k, 2]+U[k-1, 2])*dt)
            while xi < N and X[xi, 0] <= U[k, 0]:
                if np.isfinite(X[xi, 2]): rng(s, P, X[xi, 2], KR[xi])
                if np.isfinite(X[xi, 1]):
                    a, B = s.copy(), P.copy(); o = pol(a, B, X[xi, 1], KS[xi], 1., 0); d = a[2]-s[2]; e = wrap(s[2]-rt[k]); m = big if d*e > 0 and abs(e) > thr else 1.; M[xi, q] = m; pol(s, P, X[xi, 1], KS[xi], m, 0)
                xi += 1
            HI[k, :, q] = s
    return HI, M
def sr(n, X=None, thr=0., big=4., x0=None):
    U, X_, T, x_, ks, kr = drive(n); X = X_ if X is None else X; HI, M = signrun(U, X, ks, kr, x_ if x0 is None else x0, P0, np.interp(U[:, 0], T[:, 0], T[:, 3]), thr, big); g = grid(U, T, HI); return g, M
def fr(n, X=None, x0=None):
    U, X_, T, x_, ks, kr = drive(n); X = X_ if X is None else X; o = full(U, X, ks, kr, x_ if x0 is None else x0, np.ones((len(X), 20)), 0, P0); return grid(U, T, o[0])
def show(d, v, k=('arm',)):
    d = d.copy(); d['route'] = d.drive.map(GRP); t = d.groupby([*k, 'route'], sort=False)[v].mean().unstack()[GROUPS]; t['mean'], t['median'], t['better'] = t.mean(1), t[GROUPS].median(1), (t[GROUPS] > 0).sum(1); return t
if __name__ == '__main__':
    SH, BR, M_ = (pickle.load(open(W/f'{q}.pkl', 'rb')) for q in ('shadow', 'branch', 'm')); part = sys.argv[1]; sgn = {}
    if part == 'where':
        rows, blk = [], []
        for n in DR:
            sh = SH[n]; f = sh['grid']; e = sh['e'][:, None]; g = sh['nu']-e; w0 = np.ones_like(g)
            for a in ('Qhist', 'U5'):
                m = M_[a][n]; v = run(n, sched(sh, m))[2]; d = (f[3]**2-v[3]**2).mean(1); b = ((f[2]-f[2][0])//30).astype(int); s = np.array([d[b == i].sum() for i in range(b.max()+1)])/len(d); o = np.argsort(-np.abs(s)); tot = s.sum(); k = np.minimum(np.searchsorted(np.cumsum(np.abs(s[o])), .5*np.abs(s).sum())+1, len(s))
                for i in o[:3]: j = (sh['t'] >= f[2][0]+30*i) & (sh['t'] < f[2][0]+30*(i+1)); blk.append(dict(arm=a, drive=n, from_s=30*i, gain_deg2=s[i], x=(sh['ref'][j, 0]-AX).mean(), y=(sh['ref'][j, 1]-AY).mean(), rate=sh['rate'][j].mean(), weakened=(m[j] > 1).mean(), F_err=f[3][b == i].mean(), arm_err=v[3][b == i].mean()))
                for lab, w in (('weakened', m > 1), ('not weakened', m == 1)):
                    if not w.any(): continue
                    hp = np.abs(sh['hp']); D15 = BR[n]['D15'][..., 3]; D0 = BR[n]['D0'][..., 3]; fs = np.abs(e*w0)[w] > np.abs(g)[w]; away = (sh['PH']/sh['S']*sh['nu']*sh['eps'])[w] > 0; x = D0[w]
                    rows.append(dict(arm=a, drive=n, on=lab, share=w.mean(), rms_e=np.sqrt(((e*w0)[w]**2).mean()), rms_g=np.sqrt((g[w]**2).mean()), e_share_of_nu2=((e*w0)[w]**2).mean()/(((e*w0)[w]**2).mean()+(g[w]**2).mean()), corr_e_g=np.corrcoef((e*w0)[w], g[w])[0, 1], s_error_larger=fs.mean(), rms_heading_error=np.sqrt((sh['eps'][w]**2).mean()), update_moves_away=away.mean(), D0_when_s_larger=x[fs].mean(), D0_when_pose_larger=x[~fs].mean(), blocks_for_half=k, blocks=len(s), total_deg2=tot))
        d = pd.DataFrame(rows); d.to_csv(RES/'cause_updates.csv', index=False, float_format='%.6g'); b = pd.DataFrame(blk); b.to_csv(RES/'cause_blocks.csv', index=False, float_format='%.6g'); print(d[d.on == 'weakened'].round(3).T.to_string()); print(d[d.on != 'weakened'].iloc[:, 1:14].round(3).to_string()); print(b.round(2).to_string())
    if part == 'truth':
        rows = []; lab = []
        for n in DR:
            sh = SH[n]; f = sh['grid']; U, X, T, x0, ks, kr = drive(n); e2 = sh['e']**2; V = np.interp(sh['r'], VK, VS); g_ = np.mean([(SH[q]['e']**2/np.interp(SH[q]['r'], VK, VS)).mean() for q in DR]); Xi = X.copy(); Xi[sh['ix'], 1] -= sh['e']; R3 = np.stack([np.interp(X[:, 0], T[:, 0], T[:, j]) for j in (1, 2, 3)], 1); L2 = (R3[:, 0]-AX)**2+(R3[:, 1]-AY)**2+H*H; Xr = X.copy(); Xr[:, 2] = np.where(np.isfinite(X[:, 2]), np.sqrt(L2)+b0+b1*(L2-H*H)/L2, np.nan); Xb = Xi.copy(); Xb[:, 2] = Xr[:, 2]; xt = np.tile([np.interp(U[0, 0], T[:, 0], T[:, j]) for j in (1, 2, 3)], (20, 1)); add = lambda a, v, w=np.nan: rows.append(dict(arm=a, drive=n, head=np.median(v[0]), gain=np.median(f[0]-v[0]), weakened=w, mse=(v[0]**2).mean()))
            add('F', f); c = np.repeat(np.clip(e2/V/g_, 1, 4)[:, None], 20, 1); add('true s error size, m 1..4', run(n, sched(sh, c))[2], (c > 1).mean()); c = np.repeat(np.clip(e2/V/g_, 1, 1e4)[:, None], 20, 1); add('true s error size, no cap', run(n, sched(sh, c))[2], (c > 1).mean()); c = np.repeat(np.where(e2 > 4*V*g_, 1e6, 1.)[:, None], 20, 1); add('drop s with true error > 2 sigma', run(n, sched(sh, c))[2], (c > 1).mean())
            v, m = sr(n); sgn[n] = m; add('sign of heading error known', v, (m[sh['ix']] > 1).mean()); v, m = sr(n, thr=np.deg2rad(2)); add('sign known only above 2 deg', v, (m[sh['ix']] > 1).mean()); fi = fr(n, Xi); add('s without error', fi); v, m = sr(n, Xi); add('s without error + sign known', v, (m[sh['ix']] > 1).mean()); add('range without error', fr(n, Xr)); add('no start error', fr(n, None, xt)); add('s and range without error', fr(n, Xb)); add('s, range, start without error', fr(n, Xb, xt))
            O = np.load(W/'m_O5_own.npz')[n]; (_, _, _), o, _ = run(n, O); ix = sh['ix']; inf = o[3][ix]; pre = o[1][ix]; eps = D*wrap(pre[..., 2]-np.interp(U[sh['tick'], 0], T[:, 0], T[:, 3])[:, None]); away = inf[..., 2]*inf[..., 4]*eps > 0; w = O[ix] > 1; ae = np.repeat(np.abs(sh['e'])[:, None], 20, 1); gg = np.abs(inf[..., 4]-sh['e'][:, None]); lab.append(dict(drive=n, weakened=w.mean(), away_when_weakened=away[w].mean(), away_when_not=away[~w].mean(), agree_with_sign_rule=(away == w).mean(), auc_sign=AUC(w.ravel(), away.ravel()), auc_abs_e=AUC(w.ravel(), ae.ravel()), median_abs_e_weakened=np.median(ae[w]), median_abs_e_not=np.median(ae[~w])))
        d = pd.DataFrame(rows); d.to_csv(RES/'cause_truth.csv', index=False, float_format='%.6g'); t = show(d, 'gain'); t['head'] = show(d, 'head')['mean']; t['mse'] = show(d, 'mse')['mean']; print(t.round(3).to_string()); l = pd.DataFrame(lab); l.to_csv(RES/'cause_oracle_choice.csv', index=False, float_format='%.6g'); l.loc['mean'] = l.drop(columns='drive').mean(); print(l.round(3).to_string())
