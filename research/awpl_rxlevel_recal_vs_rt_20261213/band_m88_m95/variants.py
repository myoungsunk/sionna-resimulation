"""Bench-only curve variants for the RX-level FP correction (fit exactly as fit_bench_curves.py)."""
import numpy as np, pandas as pd
from scipy.optimize import least_squares
GRID = np.linspace(-140.0, 20.0, 16001)
def fwd(x, x0, w, s): return x - (1 - s) * w * np.logaddexp(0, (x - x0) / w)
def fit(M, sr, sf, step=2.0):
    """M: DataFrame index P, columns rxA rxB fpA fpB (bench raw medians). Returns (x0r,wr,x0f,wf,k,sr,sf), rms."""
    Pn = M.index.values.astype(float)
    def res(q):
        x0r, wr, x0f, wf, c, dr, df, k = q; xa = c - step * Pn
        r = np.r_[fwd(xa, x0r, wr, sr) - M.rxA, fwd(xa - dr, x0r, wr, sr) - M.rxB, fwd(xa - k, x0f, wf, sf) - M.fpA, fwd(xa - k - df, x0f, wf, sf) - M.fpB]
        return r[np.isfinite(r)]
    best = None
    for x0 in (-92, -86, -82):
        f = least_squares(res, [x0, 3, x0 - 3, 3, -70, 8, 7, 3], bounds=([-105, 0.3, -105, 0.3, -95, 0, 0, -5], [-70, 12, -70, 12, -40, 25, 25, 12]))
        if best is None or f.cost < best.cost: best = f
    q = best.x; return (q[0], q[1], q[2], q[3], q[7], sr, sf), float(np.sqrt(np.mean(best.fun ** 2)))
def corr_rx(fp, rx, p):
    x0r, wr, x0f, wf, k, sr, sf = p
    x = np.interp(rx, fwd(GRID, x0r, wr, sr), GRID); u = x - k
    return fp + (u - fwd(u, x0f, wf, sf))
def corr_fp(fp, rx, p):
    x0r, wr, x0f, wf, k, sr, sf = p
    return np.interp(fp, fwd(GRID, x0f, wf, sf), GRID)
