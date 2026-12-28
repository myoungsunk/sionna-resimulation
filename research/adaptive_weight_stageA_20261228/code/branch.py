"""A3, A4: copy state and covariance before every valid s update of F, change the variance multiplier of that ONE update, go on with F rules and the same sensor data.
D_H(m) = L_H(1) - L_H(m) in deg^2 (positive: weakening helps); position: L_H(m) - L_H(1) in cm^2 (positive: worse)."""
from feat import *; import pickle, pandas as pd, time
RES = Path(__file__).resolve().parent.parent/'results'; MS = np.array([1., 1.5, 2., 4.])
@njit(parallel=True, cache=True)
def branches(U, X, KS, KR, ix, tick, pre, P, MM, GK, R3, H_):
    n, S, nm = pre.shape[0], pre.shape[1], MM.shape[2]; EH = np.full((n, S, nm, H_+1), np.nan, np.float32); EP = np.full((n, S, nm, H_+1), np.nan, np.float32); CH = np.full((n, S, nm, H_, 3), np.nan, np.float32); PO = np.full((n, S, nm, H_+1, 3), np.nan, np.float64); st = np.zeros((n, S, nm, 5)); 
    for a in prange(n):
        for q in range(S):
            for j in range(nm):
                s = pre[a, q].copy(); C = P[a, q].copy(); xi = ix[a]; pol(s, C, X[xi, 1], KS[xi], MM[a, q, j], 0); st[a, q, j] = s; e = D*wrap(s[2]-R3[a, 0, 2]); EH[a, q, j, 0] = e*e; EP[a, q, j, 0] = (s[0]-R3[a, 0, 0])**2+(s[1]-R3[a, 0, 1])**2; PO[a, q, j, 0, 0] = s[2]; PO[a, q, j, 0, 1] = s[3]; PO[a, q, j, 0, 2] = C[2, 2]
                eh, ep, ch, po = np.full(H_, np.nan), np.full(H_, np.nan), np.full((H_, 3), np.nan), np.full((H_, 3), np.nan); nn = GK[a, H_]
                if nn > 0: roll(U, X, KS, KR, xi+1, tick[a], s, C, 0, GK[a], R3[a, 1:], nn, eh, ep, ch, po)
                EH[a, q, j, 1:] = eh; EP[a, q, j, 1:] = ep; CH[a, q, j] = ch; PO[a, q, j, 1:] = po
    return EH, EP, CH, PO, st
def go(sh, MM, H_, kap='sweep'):
    U, X, T, x0, ks, kr = drive(sh['n'], kap); k, R3, nn = marks(U, T, sh['t'], H_); GK = np.concatenate([k, nn[:, None]], 1).astype(np.int64); t0 = U[sh['tick'], 0]; R0 = np.stack([np.interp(t0, T[:, 0], T[:, j]) for j in (1, 2, 3)], -1); R3 = np.concatenate([R0[:, None], R3], 1); return branches(U, X, ks, kr, sh['ix'], sh['tick'], np.ascontiguousarray(sh['pre']), np.ascontiguousarray(sh['P']), np.ascontiguousarray(MM, float), GK, np.ascontiguousarray(R3), H_), nn
def D_of(EH, EP, H_):
    """gain (deg^2) of every m against m = 1 and position harm (cm^2); H_ = 0 is the moment right after the update"""
    f = (lambda A: A[..., 0]) if H_ == 0 else (lambda A: A[..., 1:H_+1].mean(-1)); h, p = f(EH.astype(float)), f(EP.astype(float)); return h[..., :1]-h, 1e4*(p-p[..., :1])
if __name__ == '__main__':
    SH = pickle.load(open(W/'shadow.pkl', 'rb')); rows, out, t0 = [], {}, time.time(); mx = 0
    for n in DR:
        sh = SH[n]; (EH, EP, CH, PO, st), nn = go(sh, np.concatenate([np.broadcast_to(MS, (*sh['mQ'].shape, 4)), sh['mQ'][..., None]], -1), 15); f = sh['S'][..., None]; m = np.concatenate([np.broadcast_to(MS, (*sh['mQ'].shape, 4)), sh['mQ'][..., None]], -1)
        al = f/(f+(m-1)*sh['R'][..., None]); d = (sh['PH']/sh['S']*sh['nu']*sh['ok'])[..., None]; mx = max(mx, np.abs(st[..., 2]-(sh['pre'][..., 2:3]+al*d)).max()*D); assert np.abs(st[:-1, :, 0, 2]-0).max() > 0
        # the m = 1 branch must run along F itself
        k = marks(sh['U'], sh['T'], sh['t'], 15)[0]; ok = nn == 15; mx1 = np.abs(PO[ok][:, :, 0, 15, 0]-sh['HI'][k[ok, 14], 2]).max()
        o = {H_: D_of(EH, EP, H_) for H_ in (0, 5, 15)}; out[n] = dict(D5=o[5][0], D15=o[15][0], D0=o[0][0], X5=o[5][1], X15=o[15][1], full5=nn >= 5, full15=nn >= 15); w = sh['mQ'] > 1
        for H_, (h, x) in o.items():
            fu = np.broadcast_to((nn >= H_)[:, None], w.shape)
            for j, lab in enumerate(('1', '1.5', '2', '4', 'Qhist')):
                if j == 0: continue
                for sel, c in (('all', fu), ('weakened by Qhist', fu & w)): rows.append(dict(drive=n, H=H_, m=lab, on=sel, N=int(c.sum()), D_deg2=h[..., j][c].mean(), share_better=(h[..., j][c] > 0).mean(), harm_cm2=x[..., j][c].mean(), left_out=int((~fu).sum()//20)))
        print(n, 'm=1 branch against F, rad', mx1, round(time.time()-t0, 1), 's', flush=True)
    print('alpha formula against the filter, max error deg', mx); pickle.dump(out, open(W/'branch.pkl', 'wb')); d = pd.DataFrame(rows); d.to_csv(RES/'a34_drive.csv', index=False, float_format='%.6g'); d['route'] = d.drive.map(GRP)
    g = d.groupby(['on', 'H', 'm', 'route'])[['D_deg2', 'share_better', 'harm_cm2']].mean().reset_index(); g.to_csv(RES/'a34_group.csv', index=False, float_format='%.6g'); t = g.pivot(index=['on', 'H', 'm'], columns='route', values='D_deg2')[GROUPS]; t['groups>0'] = (t > 0).sum(1); print(t.round(5).to_string()); print(g.pivot(index=['on', 'H', 'm'], columns='route', values='harm_cm2')[GROUPS].round(3).to_string())
