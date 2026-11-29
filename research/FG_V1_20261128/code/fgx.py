"""Extended estimators for stages 4-5 (plan v2 §0.9-0.14): EKF and FG (iSAM2, lag=inf) with
  motion  : "arc" (core.transition, = ekf3), "rtm" (rotate, then translate along the new heading: N1-N6 truth),
            "legacy" (translate along the old heading, then rotate: R2/R4/R5 truth)              [decision D2]
  s model : variance "M0" (R packet R_ss bin means) or "fit" (frozen M1 spline of rho), correlation
            "white" | "E" (variance inflation, kappa = (1+phi)/(1-phi) on the slow part) | "A" (GM state b augmented)
  range   : mu_r (sweep e_r kriging) and R_rr (sweep LOSO variance per rho bin), identical in every arm   [decision D3]
  mu_s    : mu_sweep (frozen sweep kriging)                                                           [decision D1 (i)]
All pose-dependent quantities (rho, mu_r, mu_s, R) are evaluated causally at the predicted pose (EKF prior / FG odometry
prediction from the previous estimate) and held fixed in the factor. phi_k uses the odometry increments (|ds|, |gy|).
Correlated s error: e_s = sigma(rho) * (sqrt(1-f) b + sqrt(f) n), f = max(nugget(bin), floor 0.05), b GM with
phi = min(exp(-|ds|/L - |a|/Lpsi), phi_max 0.99), b_0 ~ N(0, 1).
  white: R_s = sigma^2            E: R_s = sigma^2 ((1-f) kappa + f)            A: R_s = f sigma^2, h_s += sigma sqrt(1-f) b
No gate in the first pass (every measurement accepted).
"""
import math, time
from functools import partial
import numpy as np
import gtsam
import mu_sweep as MS

PHI_MAX = 0.99; FLOOR = 0.05; EDG = np.array([0, 3, 6, 10.])
KN = np.array([0, 1.5, 3, 6, 10.])


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


# ----------------------------------------------------------------------------------------------- motion models
def transition(x, ds, a, motion):
    """returns y (3), F (3x3), G (3x2; columns: ds, angle)"""
    if motion == "arc":
        if abs(a) < 1e-4:
            a2 = a * a; c, dc = 1 - a2 / 24 + a2 * a2 / 1920 - a2 ** 3 / 322560, -a / 12 + a ** 3 / 480 - a ** 5 / 53760
        else:
            h = a / 2; c, dc = math.sin(h) / h, (h * math.cos(h) - math.sin(h)) / (2 * h * h)
        phi = x[2] + a / 2; u = np.array([math.cos(phi), math.sin(phi)]); up = np.array([-u[1], u[0]]); d = ds * c * u
        y = np.array([x[0] + d[0], x[1] + d[1], wrap(x[2] + a)])
        F = np.eye(3); F[:2, 2] = [-d[1], d[0]]
        G = np.zeros((3, 2)); G[:2, 0] = c * u; G[:2, 1] = ds * (dc * u + c * up / 2); G[2, 1] = 1.
        return y, F, G
    th = x[2] + a if motion == "rtm" else x[2]
    u = np.array([math.cos(th), math.sin(th)]); d = ds * u
    y = np.array([x[0] + d[0], x[1] + d[1], wrap(x[2] + a)])
    F = np.eye(3); F[:2, 2] = [-d[1], d[0]]
    G = np.zeros((3, 2)); G[:2, 0] = u; G[2, 1] = 1.
    if motion == "rtm": G[:2, 1] = [-d[1], d[0]]
    return y, F, G


def q_input(ds, dt, N):
    return np.diag([2e-5 * abs(ds), math.radians(N) ** 2 * dt])


def odom_cov(x, ds, a, dt, N, motion, lateral):
    y, F, G = transition(x, ds, a, motion)
    th = y[2] if motion == "rtm" else x[2]
    nv = np.array([-math.sin(th), math.cos(th), 0.])
    return G @ q_input(ds, dt, N) @ G.T + lateral ** 2 * np.outer(nv, nv) + 1e-14 * np.eye(3)


# ----------------------------------------------------------------------------------------------- measurement model
class MeasModel:
    """per-arm s model + shared range model; evaluated at a pose (the predicted pose)."""

    def __init__(self, arm, frozen, range_model, m0_var=None, nugget=(0., .072, 0.), use_mu=True):
        self.arm = arm; self.corr = arm["corr"]; self.var = arm["var"]
        self.theta = np.asarray(frozen["theta"], float); self.L = float(frozen["L_m"]); self.Lp = math.radians(float(frozen["Lpsi_deg"]))
        self.f = np.maximum(np.asarray(nugget, float), FLOOR); self.rr = np.asarray(range_model["R_rr_by_bin"], float)
        self.m0 = None if m0_var is None else np.asarray(m0_var, float); self.use_mu = use_mu

    def at(self, xp, an):
        rho = math.hypot(xp[0] - an[0], xp[1] - an[1]); b = int(np.clip(np.searchsorted(EDG, rho, side="right") - 1, 0, 2))
        if self.var == "M0": s2 = float(self.m0[b])
        else:
            r = min(max(rho, KN[0]), KN[-1]); j = int(np.clip(np.searchsorted(KN, r, side="right") - 1, 0, len(KN) - 2)); t = (r - KN[j]) / (KN[j + 1] - KN[j])
            s2 = float(np.exp((1 - t) * self.theta[j] + t * self.theta[j + 1]))
        if self.use_mu:
            q = np.array([[xp[0], xp[1], xp[2]]]); mu_s = float(MS.krige_s(q)[0][0]); mu_r = float(MS.krige_s(q, lab="e_r")[0][0])
        else:
            mu_s = mu_r = 0.
        return dict(rho=rho, bin=b, s2=s2, f=float(self.f[b]), rr=float(self.rr[b]), mu=np.array([mu_r, mu_s]))

    def phi(self, ds, a):
        return min(math.exp(-abs(ds) / self.L - abs(a) / self.Lp), PHI_MAX)

    def R_white(self, m, phi):
        """2x2 measurement covariance of the white part for this arm"""
        if self.corr == "white": rs = m["s2"]
        elif self.corr == "E": rs = m["s2"] * ((1 - m["f"]) * (1 + phi) / (1 - phi) + m["f"])
        else: rs = m["s2"] * m["f"]
        return np.diag([m["rr"], rs])

    def c_b(self, m):
        return math.sqrt(m["s2"] * (1 - m["f"])) if self.corr == "A" else 0.


# ----------------------------------------------------------------------------------------------- EKF
def ekf(pkt, hfun, mm, N, an, motion, lateral=1e-4, nmax=None):
    A = mm.corr == "A"; n = 4 if A else 3
    x = np.r_[pkt["x0"][:3].astype(float), [0.] * (n - 3)]; P = np.zeros((n, n)); P[:3, :3] = pkt["P0"][:3, :3]
    if A: P[3, 3] = 1.
    xs, Ps, nis = [], [], []
    for k in range(len(pkt["t"]) if nmax is None else min(nmax, len(pkt["t"]))):
        if k:
            ds, a, dt = float(pkt["ds"][k]), float(pkt["gy"][k]), float(pkt["dt"][k]); ph = mm.phi(ds, a)
            y3, F3, G = transition(x[:3], ds, a, motion); Q3 = odom_cov(x[:3], ds, a, dt, N, motion, lateral)
            F = np.eye(n); F[:3, :3] = F3; Q = np.zeros((n, n)); Q[:3, :3] = Q3
            y = np.r_[y3, [0.] * (n - 3)]
            if A: F[3, 3] = ph; y[3] = ph * x[3]; Q[3, 3] = 1 - ph * ph
            Pp = F @ P @ F.T + Q; Pp = (Pp + Pp.T) / 2
        else:
            y, Pp, ph = x.copy(), P.copy(), 0.
        m = mm.at(y, an); h, J = hfun(y[:3]); H = np.zeros((2, n)); H[:, :3] = J; hh = h + m["mu"]
        if A: H[1, 3] = mm.c_b(m); hh = hh + np.array([0., mm.c_b(m) * y[3]])
        R = mm.R_white(m, ph); nu = pkt["z"][k] - hh; S = H @ Pp @ H.T + R; S = (S + S.T) / 2
        K = np.linalg.solve(S, H @ Pp).T; x = y + K @ nu; x[2] = wrap(x[2]); Ia = np.eye(n) - K @ H; P = Ia @ Pp @ Ia.T + K @ R @ K.T; P = (P + P.T) / 2
        xs.append(x[:3].copy()); Ps.append(P[:3, :3].copy()); nis.append(float(nu @ np.linalg.solve(S, nu)))
    return dict(x=np.array(xs), P=np.array(Ps), nis=np.array(nis))


# ----------------------------------------------------------------------------------------------- FG
def Xk(k): return gtsam.symbol('x', k)
def Bk(k): return gtsam.symbol('b', k)
def gauss(C): return gtsam.noiseModel.Gaussian.Covariance(np.asarray(C, float))


def _odom_err(ds, a, motion, this, v, H):
    xp = v.atVector(this.keys()[0]); xn = v.atVector(this.keys()[1]); y, F, _ = transition(xp, ds, a, motion)
    e = xn - y; e[2] = wrap(e[2])
    if H is not None: H[0] = -F; H[1] = np.eye(3)
    return e


def _prior_err(x0, this, v, H):
    e = v.atVector(this.keys()[0]) - x0; e[2] = wrap(e[2])
    if H is not None: H[0] = np.eye(3)
    return e


def _meas_err(hfun, z, mu, this, v, H):
    x = v.atVector(this.keys()[0]); h, J = hfun(x)
    if H is not None: H[0] = J
    return h + mu - z


def _meas_err_b(hfun, z, mu, cb, this, v, H):
    x = v.atVector(this.keys()[0]); b = v.atVector(this.keys()[1]); h, J = hfun(x)
    if H is not None: H[0] = J; H[1] = np.array([[0.], [cb]])
    return h + mu + np.array([0., cb * b[0]]) - z


def _gm_err(ph, this, v, H):
    b0 = v.atVector(this.keys()[0]); b1 = v.atVector(this.keys()[1])
    if H is not None: H[0] = np.array([[-ph]]); H[1] = np.array([[1.]])
    return b1 - ph * b0


def _bprior_err(this, v, H):
    if H is not None: H[0] = np.array([[1.]])
    return v.atVector(this.keys()[0])


def _est(isam, key):
    return np.array(isam.calculateEstimateVector(key)) if hasattr(isam, "calculateEstimateVector") else np.array(isam.calculateEstimate().atVector(key))


def fg(pkt, hfun, mm, N, an, motion, lateral=1e-4, thr=1e-3, nmax=None):
    A = mm.corr == "A"
    p = gtsam.ISAM2Params(); p.setFactorization("QR"); p.setRelinearizeThreshold(thr); p.relinearizeSkip = 1; isam = gtsam.ISAM2(p)
    xs, Ps = [], []; prev = None; bprev = 0.; t0 = time.time()
    for k in range(len(pkt["t"]) if nmax is None else min(nmax, len(pkt["t"]))):
        g = gtsam.NonlinearFactorGraph(); init = gtsam.Values()
        if k == 0:
            x0 = pkt["x0"][:3].astype(float); g.add(gtsam.CustomFactor(gauss(pkt["P0"][:3, :3]), [Xk(0)], partial(_prior_err, x0))); init.insert(Xk(0), x0)
            xp = x0; ph = 0.
            if A: g.add(gtsam.CustomFactor(gtsam.noiseModel.Isotropic.Sigma(1, 1.), [Bk(0)], _bprior_err)); init.insert(Bk(0), np.array([0.])); bp = 0.
        else:
            ds, a, dt = float(pkt["ds"][k]), float(pkt["gy"][k]), float(pkt["dt"][k]); ph = mm.phi(ds, a)
            g.add(gtsam.CustomFactor(gauss(odom_cov(prev, ds, a, dt, N, motion, lateral)), [Xk(k - 1), Xk(k)], partial(_odom_err, ds, a, motion)))
            xp = transition(prev, ds, a, motion)[0]; init.insert(Xk(k), xp)
            if A:
                g.add(gtsam.CustomFactor(gtsam.noiseModel.Isotropic.Sigma(1, math.sqrt(1 - ph * ph)), [Bk(k - 1), Bk(k)], partial(_gm_err, ph)))
                bp = ph * bprev; init.insert(Bk(k), np.array([bp]))
        m = mm.at(xp, an); R = mm.R_white(m, ph)
        if A: g.add(gtsam.CustomFactor(gauss(R), [Xk(k), Bk(k)], partial(_meas_err_b, hfun, pkt["z"][k], m["mu"], mm.c_b(m))))
        else: g.add(gtsam.CustomFactor(gauss(R), [Xk(k)], partial(_meas_err, hfun, pkt["z"][k], m["mu"])))
        isam.update(g, init)
        xk = _est(isam, Xk(k)); xs.append(xk); Ps.append(np.array(isam.marginalCovariance(Xk(k)))); prev = xk
        if A: bprev = float(_est(isam, Bk(k))[0])
    return dict(x=np.array(xs), P=np.array(Ps), wall=time.time() - t0)
