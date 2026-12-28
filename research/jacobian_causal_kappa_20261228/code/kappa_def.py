"""One definition of the sample of the s kappa: packets with a finite s (RULES_kappa_sample_before_results.md). kappas() of common.py also counted packets
without s; it is kept as it was so that the first results can be repeated."""
from common import *
def kappa_s(U, X, R=None, K=100):
    """(online kappa per packet row, whole-drive kappa); uses only packets with a finite s, lag = packet slot"""
    R = rho(U, X[:, 0], FS, K) if R is None else R; v = np.isfinite(X[:, 1]); n = len(X); a = np.zeros(n)
    for i in np.flatnonzero(v): m = min(i, K); a[i] = (R[i, :m]*v[i-m:i][::-1]).sum()
    on = 1+2*np.cumsum(a)/np.maximum(np.cumsum(v), 1); return on, on[X[:, 0] <= U[-1, 0]][-1]
def kappa_kept_whole(U, X, R, drop):
    """whole-drive kappa over the packets that a policy keeps; drop (packets, seeds); mean over the seeds"""
    ok = np.isfinite(X[:, 1]) & (X[:, 0] <= U[-1, 0]); keep = ok[:, None] & ~drop; s = np.zeros(drop.shape[1])
    for k in range(1, R.shape[1]+1): s += (R[k:, k-1, None]*(keep[k:] & keep[:-k])).sum(0)
    return float(np.mean(1+2*s/keep.sum(0)))
def kappas_new(n):
    U, X, T = get(n); K, RM = kappas(n); on, wh = kappa_s(U, X, RM['s']); K['s'].update(online=on, whole=np.full(len(X), wh)); return K, RM
