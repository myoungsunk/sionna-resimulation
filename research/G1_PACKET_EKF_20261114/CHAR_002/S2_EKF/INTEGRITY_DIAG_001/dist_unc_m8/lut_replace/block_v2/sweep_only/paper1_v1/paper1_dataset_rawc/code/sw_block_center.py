"""SWB-RAW-C: SWB-RAW built from the centre line (y = 0) only; the other four y lines are not used anywhere.
 - per centre station: rfft of the measured 36-yaw curve, all 19 harmonics (no chi rotation, no averaging, no smoothing)
 - continuous in x: cubic spline of the coefficients over the 40 centre columns; no y dependence (ds/dy = 0)
 - psi analytic; Jacobian [ds/dx, 0, ds/dpsi]
 - variance table: x-column-out residual at the centre stations only -> simple mean-square per rho bin [0,3),[3,6),[6,10)
"""
import numpy as np, pandas as pd
from scipy.interpolate import CubicSpline

K = 19; EDG = np.array([0., 3., 6., 10.]); AX = 10.0
SW = pd.read_csv("/home/claude/m8cal/SWEEP_FEATURES.csv.gz")
SW = SW[SW.y_eval.round(3) == 0.0]                          # centre line only
XS = np.sort(SW.x_eval.round(3).unique()); PS = np.sort(SW.yaw_deg.unique()); PSI = np.radians(PS)
assert len(XS) == 40 and len(PS) == 36 and PS[0] == -180
F = np.full((len(XS), 36), np.nan)
F[np.searchsorted(XS, SW.x_eval.round(3)), np.searchsorted(PS, SW.yaw_deg)] = SW.s_fp.values
assert np.isfinite(F).all()
RHO = np.abs(XS - AX); kk = np.arange(K); W = np.r_[1., 2 * np.ones(K - 2), 1.] / 36


class SWBC:
    def __init__(self, drop_col=None):
        keep = np.ones(len(XS), bool)
        if drop_col is not None: keep[drop_col] = False
        C = np.fft.rfft(F[keep], axis=1)[:, :K]
        self.sp = CubicSpline(XS[keep], np.concatenate([C.real, C.imag], 1), axis=0); self.dsp = self.sp.derivative()

    def eval(self, x, y, psi):
        x, psi = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(psi, float))
        V, dV = self.sp(x), self.dsp(x); c = V[:, :K] + 1j * V[:, K:]; cx = dV[:, :K] + 1j * dV[:, K:]
        e = np.exp(1j * kk[None] * (psi[:, None] + np.pi))
        s = np.sum(W * np.real(c * e), 1); sx = np.sum(W * np.real(cx * e), 1); sp = np.sum(W * np.real(1j * kk[None] * c * e), 1)
        return s, sx, np.zeros_like(s), sp

    def s_fn(self):
        def fn(states, case):
            st = np.asarray(states, float); s, sx, sy, sp = self.eval(st[:, 0], st[:, 1], st[:, 2]); return s, np.c_[sx, sy, sp]
        return fn


def column_out_table():
    E = np.zeros_like(F)
    for i in range(len(XS)):
        s, _, _, _ = SWBC(drop_col=i).eval(np.full(36, XS[i]), 0., PSI); E[i] = F[i] - s
    b = np.clip(np.searchsorted(EDG, RHO, side="right") - 1, 0, 2)
    Rss = [float(np.mean(E[b == q]**2)) for q in range(3)]
    return Rss, E


if __name__ == "__main__":
    B = SWBC(); s, *_ = B.eval(np.full(36, XS[19]), 0., PSI); print("interp exact at station:", np.abs(s - F[19]).max())
    Rss, E = column_out_table(); print("Rss", Rss, "sd", np.sqrt(Rss))
