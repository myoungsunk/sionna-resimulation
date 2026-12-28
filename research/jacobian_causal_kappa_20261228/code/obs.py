"""Step 2, observability and information: the B1/B5 code of sim_validation_20261228 run twice, with the derivative the filter used (table) and with the slope of
the evaluated model (exact). Nothing else in those scripts changes. python3 obs.py table|exact b1|full|ref|rank|info"""
import sys, contextlib, io; sys.path[:0] = ['/home/user/w/job', str(__import__('pathlib').Path(__file__).parent)]
from common import *; import b1full, b1, kernb
JAC, WHAT = sys.argv[1], sys.argv[2]; TMP = Path('/home/user/w/jac_'+JAC); TMP.mkdir(exist_ok=True); STEP = {}
class Prof(np.ndarray): pass
def slope_rows(prof, dx): SL = np.diff(prof[:3], axis=1)/np.diff(KNOT); i, _ = kern.seg(np.clip(dx, KNOT[0], KNOT[-1]), KNOT); return SL[:, i]
_rows, _gram = b1full.rows, b1.gram
def rows(dx, dy, p, ms, mr, c, use):
    o = _rows(dx, dy, p, ms, mr, c, use)
    if JAC == 'exact' and 's' in use: h, m = o[-1]; g = slope_rows(c['prof'], dx); inr = (dx > KNOT[0]) & (dx < KNOT[-1]); h = h.copy(); h[:, 0] = (g[0]+g[1]*np.cos(2*p)+g[2]*np.sin(2*p))*inr/np.sqrt(np.interp(np.hypot(dx, dy), kern.VK, C22['vs'])*c['ks']); o[-1] = (h, m)
    return o
def gram(tx, x, y, p, ms, mr, prof, c, use):
    o = _gram(tx, x, y, p, ms, mr, prof, c, use)
    if JAC == 'exact' and 's' in use: h, m = o[-1]; g = slope_rows(prof, x); h = h.copy(); h[:, 0] = (g[0]+g[1]*np.cos(2*p)+g[2]*np.sin(2*p))*((x > KNOT[0]) & (x < KNOT[-1]))/np.sqrt(np.interp(np.hypot(x, y), kern.VK, c['vs'])); o[-1] = (h, m)
    return o
b1full.rows, b1.gram = rows, gram
def patched(mod, path=None, extra=()):
    """source of an old script with its output folder moved and, for the filter, the slope of the segment"""
    s = open(f'/home/user/w/job/{mod}.py').read().replace('/home/user/w/res/', str(TMP)+'/')
    for a, b in extra: assert s.count(a) == 1, (a, s.count(a)); s = s.replace(a, b)
    return s
def kernb_exact():
    s = patched('kernb', extra=[('q = TB[:, i]*(1-w)+TB[:, i+1]*w;', 'q = np.concatenate([(TB[:3, i]*(1-w)+TB[:3, i+1]*w), SLP[:, i]]);'), ("st = [start[i]", "SLP = np.diff(TB[:3], axis=1)/np.diff(KNOT); st = [start[i]")]); g = {'__name__': 'kernb'}; exec(compile(s, 'kernb_exact', 'exec'), g); return g['run']
if JAC == 'exact': kernb.run = kernb_exact()
def main(mod):
    g = globals(); s = patched(mod); s = s.replace('from b1full import *', '').replace('from worlds import *; import kernb', ''); g.update({k: getattr(b1full, k) for k in dir(b1full) if not k.startswith('__')}); g.update(rows=rows)
    s = s.replace('def gram(', 'def gram_old_(').replace('def rows(', 'def rows_old_(')     # keep the versions of this file
    exec(compile(s, mod, 'exec'), g)
def info(n):
    """5-state information of the whole drive with the EKF prior, standard deviation of heading and position along the drive start state; no process noise"""
    U, X, T = get(n); dx, dy, p = (np.interp(X[:, 0], T[:, 0], T[:, k]) for k in (1, 2, 3)); dx, dy = dx-kern.AX, dy-kern.AY; ks, kr = Path_(U, X[:, 0], 100).kappa(FS), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(FR); t = X[:, 0]; ms, mr = np.isfinite(X[:, 1]), np.isfinite(X[:, 2]); c = {**C22, 'ks': ks, 'kr': kr}; P = np.zeros((len(t), 5, 5)); P[:, range(5), range(5)] = 1; P[:, 0, 2] = -(dy-dy[0]); P[:, 1, 2] = dx-dx[0]; s = t-t[0]; P[:, 2, 3] = -s; d = .5*(s[1:]+s[:-1]); P[1:, 0, 3] = np.cumsum(d*np.diff(dy)); P[1:, 1, 3] = -np.cumsum(d*np.diff(dx)); W0 = np.diag(1/np.array([.1, .1, np.deg2rad(3), np.deg2rad(.03), .1])**2); o = []
    for arm in ('r', 'rs'):
        W_ = W0.copy()
        for q, (h, m) in enumerate(rows(dx, dy, p, ms, mr, c, arm)):
            G = np.einsum('ni,nij->nj', h, P[:, :3]) if h.shape[1] == 3 else h
            if q == 0: G[:, 4] = 1/np.sqrt(np.interp(np.hypot(dx, dy), kern.VK, C22['vr'])*kr)
            W_ += G[m].T@G[m]
        C = np.linalg.inv(W_); PE = P[-1]@C@P[-1].T; o.append((np.rad2deg(np.sqrt(C[2, 2])), np.rad2deg(np.sqrt(PE[2, 2])), 100*np.sqrt(PE[0, 0]+PE[1, 1])))
    return dict(drive=n, jac=JAC, r_start=o[0][0], r_end=o[0][1], rs_start=o[1][0], rs_end=o[1][1], r_pos_end=o[0][2], rs_pos_end=o[1][2])
if __name__ == '__main__':
    if WHAT == 'b1': main('b1')
    elif WHAT == 'full': main('b1full'); main('b1post')
    elif WHAT == 'ref': main('b1ref')
    elif WHAT == 'rank': main('b5rank')
    elif WHAT == 'info': d = pd.DataFrame([info(n) for n in O]); d.to_csv(TMP/'info.csv', index=False); print(d.round(3).to_string())
