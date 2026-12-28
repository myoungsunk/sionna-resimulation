"""Ceilings: the multiplier of every s update chosen with the true future and the reference. usage: oracle.py 5|15|rest own|shared"""
from feat import *; import pickle, pandas as pd, time
RES = Path(__file__).resolve().parent.parent/'results'; MS = np.array([1., 1.5, 2., 4.])
@njit(cache=True)
def cost(U, X, KS, KR, xi, k, s, P, gk, R3, nn):
    if nn <= 0: return 0.
    eh, ep, ch, po = np.empty(nn), np.empty(nn), np.empty((nn, 3)), np.empty((nn, 3)); j = roll(U, X, KS, KR, xi, k, s.copy(), P.copy(), 0, gk, R3, nn, eh, ep, ch, po); return eh[:j].sum()
@njit(parallel=True, cache=True)
def walk(U, X, KS, KR, x0, P0, MS, GA, GB, gk, R3, shared):
    """GA, GB: first and last+1 mark of the window of every packet (marks gk, R3)"""
    n, N, S, nm = len(U), len(X), len(x0), len(MS); st = np.zeros((S, 5)); st[:, :3] = x0; PP = np.zeros((S, 5, 5)); M = np.ones((N, S)); L = np.zeros((S, nm)); A = np.zeros((S, nm, 5)); B = np.zeros((S, nm, 5, 5)); xi = 0
    for q in range(S): PP[q] = P0
    for k in range(1, n):
        dt = U[k, 0]-U[k-1, 0]
        for q in range(S): prop(st[q], PP[q], dt, U[k, 1], .5*(U[k, 2]+U[k-1, 2])*dt)
        while xi < N and X[xi, 0] <= U[k, 0]:
            if np.isfinite(X[xi, 2]):
                for q in range(S): rng(st[q], PP[q], X[xi, 2], KR[xi])
            if np.isfinite(X[xi, 1]):
                a, b = GA[xi], GB[xi]
                for z in prange(S*nm):
                    q, j = z//nm, z % nm; s = st[q].copy(); P = PP[q].copy(); pol(s, P, X[xi, 1], KS[xi], MS[j], 0); A[q, j] = s; B[q, j] = P; L[q, j] = cost(U, X, KS, KR, xi+1, k, s, P, gk[xi] if gk.shape[0] == N else gk[0, a:b], R3[xi] if gk.shape[0] == N else R3[0, a:b], b-a)
                if shared:
                    v = np.zeros(nm)
                    for j in range(nm): v[j] = L[:, j].sum()
                    J = 0
                    for j in range(1, nm):
                        if v[j] < v[J]: J = j
                for q in range(S):
                    if not shared:
                        J = 0
                        for j in range(1, nm):
                            if L[q, j] < L[q, J]: J = j
                    st[q] = A[q, J]; PP[q] = B[q, J]; M[xi, q] = MS[J]
            xi += 1
    return M
def oracle(n, H_, shared):
    U, X, T, x0, ks, kr = drive(n); t = X[:, 0]
    if H_ == 'rest':
        g = U[0, 0]+np.arange(1, int(np.floor(U[-1, 0]-U[0, 0]))+1); g = g[(g >= T[0, 0]) & (g <= T[-1, 0])]; gk = (np.searchsorted(U[:, 0], g, 'right')-1)[None].astype(np.int64); R3 = np.stack([np.interp(g, T[:, 0], T[:, j]) for j in (1, 2, 3)], -1)[None]; tk = np.searchsorted(U[:, 0], t); GA = np.searchsorted(gk[0], tk).astype(np.int64); GB = np.full(len(t), len(g), np.int64)
    else: k, R3, nn = marks(U, T, t, H_); gk = k.astype(np.int64); GA = np.zeros(len(t), np.int64); GB = np.where(nn >= H_, H_, 0).astype(np.int64)
    return walk(U, X, ks, kr, x0, P0, MS, GA, GB, np.ascontiguousarray(gk), np.ascontiguousarray(R3), shared)
if __name__ == '__main__':
    H_ = sys.argv[1] if sys.argv[1] == 'rest' else int(sys.argv[1]); sh = sys.argv[2] == 'shared'; tag = f'O{sys.argv[1]}_{sys.argv[2]}'; rows = []; t0 = time.time(); MM = {}
    for n in ('c2t', 'Zigzag', 'c2orig', 'b_seam055', 'c2s', 'c2a', 'B', 'Loop'):
        m = oracle(n, H_, sh); MM[n] = m; (U, X, T), o, g = run(n, m); f = run(n)[2]; u = np.isfinite(o[3][:, 0, 0]); rows.append(dict(ceiling=tag, drive=n, F=np.median(f[0]), head=np.median(g[0]), gain_deg=np.median(f[0]-g[0]), harm_cm=np.median(g[1]-f[1]), weakened=(m[u] > 1).mean(), at4=(m[u] == 4).mean())); print(rows[-1], round(time.time()-t0), 's', flush=True)
    pd.DataFrame(rows).to_csv(RES/f'ceiling_{tag}.csv', index=False, float_format='%.6g'); np.savez_compressed(W/f'm_{tag}.npz', **MM); d = pd.DataFrame(rows).set_index('drive'); g = d.groupby(GRP)[['gain_deg', 'harm_cm', 'weakened']].mean(); print(tag, g.round(3).T.to_string(), 'median gain', g.gain_deg.median().round(3), 'mean', g.gain_deg.mean().round(3))
