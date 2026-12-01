"""Initial-heading handling tests (after VERIFY-HC-001): (1) an in-place rotation at the start, (3) innovation-triggered
heading-covariance inflation. Estimators are copies of fgv.ekf / fgv.fg with one hook; fgv.py is left untouched.

(3) adaptive rule, fixed before any result (ADAPT):
  over the last m packets that used s, with g_k = dh_s/dpsi at the predicted pose, nu_k = s innovation, r_k = R_s (kappa inflated),
      A = sum g^2 / r,  b = sum g nu / r,  delta = b / A        (the heading correction the recent s packets ask for)
  if k < W and delta^2 / (P_psi,pred + 1/A) > gate: add min(delta^2, cap^2) to the heading process noise of this step
      (EKF: to P_pred[psi, psi]; FG: to the heading variance of the odometry factor k-1 -> k), then clear the window.
  m = 20, gate = 10.83 (chi2_1 0.999), W = 400, cap = 30 deg.
"""
import math, time
from collections import deque
from functools import partial
import numpy as np
import gtsam
import fgx, fgu, fgv

ADAPT = dict(m=20, gate=10.827566170662733, W=400, cap=math.radians(30.))


class Monitor:
    def __init__(self, par): self.p = par; self.buf = deque(maxlen=par["m"]); self.events = []

    def step(self, k, g, nu, r, Ppsi):
        """returns the heading variance to add before this update (0 if no trigger)"""
        if g is not None and r > 0: self.buf.append((g, nu, r))
        if k >= self.p["W"] or len(self.buf) < self.p["m"]: return 0.
        A = sum(gg * gg / rr for gg, _, rr in self.buf); b = sum(gg * vv / rr for gg, vv, rr in self.buf)
        if A <= 0: return 0.
        d = b / A; stat = d * d / (Ppsi + 1. / A)
        if stat > self.p["gate"]:
            add = min(d * d, self.p["cap"] ** 2); self.events.append((k, math.degrees(d), stat)); self.buf.clear(); return add
        return 0.


def _s_row(idx):
    w = np.flatnonzero(np.asarray(idx) == 1); return int(w[0]) if len(w) else None


def ekf(pkt, hfun, prov, N, an, motion, lateral=1e-4, nmax=None, adapt=None):
    na = getattr(prov, "n_aug", 0); n = 3 + na; mon = Monitor(adapt) if adapt else None
    x = np.zeros(n); x[:3] = pkt["x0"][:3]; P = np.zeros((n, n)); P[:3, :3] = pkt["P0"][:3, :3]
    for j in range(na): P[3 + j, 3 + j] = 1.
    xs, Ps = [], []
    for k in range(len(pkt["t"]) if nmax is None else min(nmax, len(pkt["t"]))):
        if k:
            ds, a, dt = float(pkt["ds"][k]), float(pkt["gy"][k]), float(pkt["dt"][k])
            y3, F3, _ = fgx.transition(x[:3], ds, a, motion); F = np.eye(n); F[:3, :3] = F3; Q = np.zeros((n, n)); Q[:3, :3] = fgx.odom_cov(x[:3], ds, a, dt, N, motion, lateral)
            y = x.copy(); y[:3] = y3
            if na:
                ph = prov.aug_phis(x[:3], y3, an, ds, a)
                for j in range(na): F[3 + j, 3 + j] = ph[j]; y[3 + j] = ph[j] * x[3 + j]; Q[3 + j, 3 + j] = 1 - ph[j] * ph[j]
            Pp = F @ P @ F.T + Q; Pp = (Pp + Pp.T) / 2
        else:
            ds = a = 0.; y, Pp = x.copy(), P.copy()
        idx, mu, R, C = prov.meas(k, y[:3], ds, a, an); h, J = hfun(y[:3]); H = np.zeros((len(idx), n)); H[:, :3] = J[idx]; hh = h[idx] + mu
        if na: H[:, 3:] = C; hh = hh + C @ y[3:]
        nu = pkt["z"][k][idx] - hh
        if mon:
            si = _s_row(idx); add = mon.step(k, None if si is None else float(J[1, 2]), 0. if si is None else float(nu[si]), 0. if si is None else float(R[si, si]), float(Pp[2, 2]))
            if add: Pp[2, 2] += add
        S = H @ Pp @ H.T + R; S = (S + S.T) / 2; K = np.linalg.solve(S, H @ Pp).T
        x = y + K @ nu; x[2] = fgx.wrap(x[2]); Ia = np.eye(n) - K @ H; P = Ia @ Pp @ Ia.T + K @ R @ K.T; P = (P + P.T) / 2
        xs.append(x[:3].copy()); Ps.append(P[:3, :3].copy())
    return dict(x=np.array(xs), P=np.array(Ps), events=mon.events if mon else [])


def fg(pkt, hfun, prov, N, an, motion, lateral=1e-4, thr=1e-3, nmax=None, adapt=None):
    na = getattr(prov, "n_aug", 0); kinds = getattr(prov, "kinds", []); mon = Monitor(adapt) if adapt else None
    p = gtsam.ISAM2Params(); p.setFactorization("QR"); p.setRelinearizeThreshold(thr); p.relinearizeSkip = 1; isam = gtsam.ISAM2(p)
    hc = fgu.Counted(hfun); xs, Ps = [], []; prev = None; Pprev = None; bprev = np.zeros(na); t0 = time.time(); akeys = gtsam.KeyList()
    for k in range(len(pkt["t"]) if nmax is None else min(nmax, len(pkt["t"]))):
        g = gtsam.NonlinearFactorGraph(); init = gtsam.Values()
        if k == 0:
            x0 = pkt["x0"][:3].astype(float); g.add(gtsam.CustomFactor(fgx.gauss(pkt["P0"][:3, :3]), [fgx.Xk(0)], partial(fgx._prior_err, x0)))
            init.insert(fgx.Xk(0), x0); xp = x0; ds = a = 0.; Qo = None; Pp = pkt["P0"][:3, :3]
        else:
            ds, a, dt = float(pkt["ds"][k]), float(pkt["gy"][k]), float(pkt["dt"][k])
            Qo = fgx.odom_cov(prev, ds, a, dt, N, motion, lateral); xp, F3, _ = fgx.transition(prev, ds, a, motion); Pp = F3 @ Pprev @ F3.T + Qo
        idx, mu, R, C = prov.meas(k, xp, ds, a, an)
        if mon and k:
            h0, J0 = hfun(xp); si = _s_row(idx)
            nu_s = None if si is None else float(pkt["z"][k][1] - (h0[1] + mu[si] + (C[si] @ bprev if na else 0.)))
            add = mon.step(k, None if si is None else float(J0[1, 2]), nu_s or 0., 0. if si is None else float(R[si, si]), float(Pp[2, 2]))
            if add: Qo = Qo.copy(); Qo[2, 2] += add
        if k:
            g.add(gtsam.CustomFactor(fgx.gauss(Qo), [fgx.Xk(k - 1), fgx.Xk(k)], partial(fgx._odom_err, ds, a, motion))); init.insert(fgx.Xk(k), xp)
        if na:
            ph = None if k == 0 else prov.aug_phis(prev, xp, an, ds, a)
            for j, kind in enumerate(kinds):
                if k == 0:
                    g.add(gtsam.CustomFactor(gtsam.noiseModel.Isotropic.Sigma(1, 1.), [fgv.Kk(kind, 0)], fgx._bprior_err)); init.insert(fgv.Kk(kind, 0), np.array([0.]))
                else:
                    g.add(gtsam.CustomFactor(gtsam.noiseModel.Isotropic.Sigma(1, math.sqrt(1 - ph[j] * ph[j])), [fgv.Kk(kind, k - 1), fgv.Kk(kind, k)], partial(fgx._gm_err, ph[j])))
                    init.insert(fgv.Kk(kind, k), np.array([ph[j] * bprev[j]]))
        if na:
            g.add(gtsam.CustomFactor(fgx.gauss(R), [fgx.Xk(k)] + [fgv.Kk(kind, k) for kind in kinds], partial(fgv._meas_err_aug, hc, pkt["z"][k][idx], mu, idx, C)))
            for kind in kinds: akeys.push_back(fgv.Kk(kind, k))
            isam.update(g, init, [], None, akeys)
        else:
            g.add(gtsam.CustomFactor(fgx.gauss(R), [fgx.Xk(k)], partial(fgu._meas_err, hc, pkt["z"][k][idx], mu, idx))); isam.update(g, init)
        xk = fgx._est(isam, fgx.Xk(k)); Pk = np.array(isam.marginalCovariance(fgx.Xk(k))); xs.append(xk); Ps.append(Pk); prev = xk; Pprev = Pk
        if na: bprev = np.array([float(fgx._est(isam, fgv.Kk(kind, k))[0]) for kind in kinds])
    return dict(x=np.array(xs), P=np.array(Ps), wall=time.time() - t0, h_calls=hc.n, events=mon.events if mon else [])
