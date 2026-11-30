"""VERIFY-HC-001 (VERIFY_HC_PLAN.md v1) estimators: the s treatment arms on top of the U1A range model, with several
augmented GM states. fgu.py is left untouched (it reproduces the stage U P2 runs); "S-E" here reproduces U1A.

Arms (range part = U1A in every arm: rho-space bias b_r as a unit GM state, short path part w by E inflation):
  S-white  s white (kappa = 1)
  S-E      s by E inflation, phi_s = exp(-Delta_d g(rho) / L_s0), Delta since the last used s packet   (= U1A)
  S-Ad     s as a unit GM state b_s, per step phi_s = exp(-|ds| g(rho_pred) / L_s0)
  S-Ag-S   s as a unit GM state, per step phi_s = exp(-|ds| / L_pos - |dpsi| / L_psi), lengths from the static sweep
  S-Ag-L   same, lengths fitted per LORO fold on the N training routes (stageV_fit.py)
  GM-state s: h_s += sqrt(1 - f) sigma_s(rho) b_s, white part f sigma_s^2, f = 0.05 (the FLOOR of fgx A).
  The chains are path indexed (phi multiplied step by step); a revisit is treated as independent.
Option range_w_white (V0): the short range part w is white (kappa = 1).
Estimators ekf / fg accept any number of augmented unit GM states; their measurement coefficients come as a matrix C
(rows = measurement rows used, columns = states). All factors are linear in the states, so the state keys are excluded
from relinearization (noRelinKeys) - exact.
"""
import math, time
from functools import partial
import numpy as np
import gtsam
import fgx, fgu

PHI_MAX = fgu.PHI_MAX; F_WHITE = 0.05
S_MODES = {"S-white": "white", "S-E": "E", "S-Ad": "Ad", "S-Ag-S": "Ag", "S-Ag-L": "Ag"}
KEYCH = {"r": "b", "s": "c"}


def Kk(kind, k):
    return gtsam.symbol(KEYCH[kind], k)


class SProv(fgu.UProv):
    def __init__(self, arm, model, fold, pnlos, rbias, rbias_fold, s_lengths=None, range_w_white=False, zero_mean=False):
        super().__init__("U1A", model, fold, pnlos, zero_mean=zero_mean, rbias=rbias, rbias_fold=rbias_fold)
        self.arm = arm; self.smode = S_MODES[arm]; self.rww = range_w_white
        if self.smode == "Ag": self.Lpos, self.Lpsi = float(s_lengths["L_pos"]), float(s_lengths["L_psi"])
        self.kinds = ["r"] + (["s"] if self.smode in ("Ad", "Ag") else []); self.n_aug = len(self.kinds); self.aug = True

    def meas(self, k, xp, ds, a, an):
        if self.dr is not None: self.dr += abs(ds)
        if self.dsd is not None: self.dsd += abs(ds); self.dps += abs(a)
        rho = math.hypot(xp[0] - an[0], xp[1] - an[1]); mu = self.mean(xp, rho)
        sr2 = float(self.sr[int(np.clip(np.searchsorted(self.rb, rho, side="right") - 1, 0, len(self.sr) - 1))]) ** 2
        ss2 = float(np.exp(np.interp(math.degrees(math.atan2(self.dz, rho)), self.kn, self.th)))
        nl = self.pn is not None and self.pn[k] > 0.2
        if nl: sr2 = max(9 * sr2, 0.15 ** 2)
        ph_r = 0. if (self.dr is None or self.rww) else min(math.exp(-self.dr / self.Lr), PHI_MAX)
        self.prev_rho = rho
        v2 = self.sb2
        if v2 > 0.8 * sr2: v2 = 0.8 * sr2
        Rr = (sr2 - v2) * fgu.kappa(ph_r); self.dr = 0.; cb = math.sqrt(v2)
        ns = self.n_aug
        if nl:
            self.log.append((rho, ph_r, np.nan, 1)); C = np.zeros((1, ns)); C[0, 0] = cb
            return np.array([0]), mu[:1], np.array([[Rr]]), C
        C = np.zeros((2, ns)); C[0, 0] = cb
        if self.smode == "E":
            if self.dsd is None: ph_s = 0.
            else:
                g = rho / math.sqrt(rho * rho + self.dz * self.dz); ph_s = min(math.exp(-self.dsd * g / self.Ls), PHI_MAX)
            Rs = ss2 * fgu.kappa(ph_s)
        elif self.smode == "white":
            ph_s = 0.; Rs = ss2
        else:
            ph_s = np.nan; Rs = F_WHITE * ss2; C[1, 1] = math.sqrt((1 - F_WHITE) * ss2)
        self.dsd = 0.; self.dps = 0.; self.log.append((rho, ph_r, ph_s, 0))
        return np.array([0, 1]), mu, np.diag([Rr, Rs]), C

    def aug_phis(self, x_prev, y, an, ds, a):
        out = []
        for kind in self.kinds:
            if kind == "r": out.append(self.aug_phi(x_prev, y, an))
            elif self.smode == "Ad":
                rho = math.hypot(y[0] - an[0], y[1] - an[1]); g = rho / math.sqrt(rho * rho + self.dz * self.dz)
                out.append(min(math.exp(-abs(ds) * g / self.Ls), PHI_MAX))
            else:
                out.append(min(math.exp(-abs(ds) / self.Lpos - abs(a) / self.Lpsi), PHI_MAX))
        return np.array(out)


# ----------------------------------------------------------------------------------------------- estimators
def ekf(pkt, hfun, prov, N, an, motion, lateral=1e-4, nmax=None):
    na = getattr(prov, "n_aug", 0); n = 3 + na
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
        S = H @ Pp @ H.T + R; S = (S + S.T) / 2; K = np.linalg.solve(S, H @ Pp).T
        x = y + K @ nu; x[2] = fgx.wrap(x[2]); Ia = np.eye(n) - K @ H; P = Ia @ Pp @ Ia.T + K @ R @ K.T; P = (P + P.T) / 2
        xs.append(x[:3].copy()); Ps.append(P[:3, :3].copy())
    return dict(x=np.array(xs), P=np.array(Ps))


def _meas_err_aug(hfun, z, mu, idx, C, this, v, H):
    keys = this.keys(); x = v.atVector(keys[0]); b = np.array([v.atVector(keys[1 + j])[0] for j in range(C.shape[1])])
    h, J = hfun(x); e = h[idx] + mu - z + C @ b
    if H is not None:
        H[0] = J[idx]
        for j in range(C.shape[1]): H[1 + j] = C[:, j:j + 1].copy()
    return e


def fg(pkt, hfun, prov, N, an, motion, lateral=1e-4, thr=1e-3, nmax=None):
    na = getattr(prov, "n_aug", 0); kinds = getattr(prov, "kinds", [])
    p = gtsam.ISAM2Params(); p.setFactorization("QR"); p.setRelinearizeThreshold(thr); p.relinearizeSkip = 1; isam = gtsam.ISAM2(p)
    hc = fgu.Counted(hfun); xs, Ps = [], []; prev = None; bprev = np.zeros(na); t0 = time.time(); akeys = gtsam.KeyList()
    for k in range(len(pkt["t"]) if nmax is None else min(nmax, len(pkt["t"]))):
        g = gtsam.NonlinearFactorGraph(); init = gtsam.Values()
        if k == 0:
            x0 = pkt["x0"][:3].astype(float); g.add(gtsam.CustomFactor(fgx.gauss(pkt["P0"][:3, :3]), [fgx.Xk(0)], partial(fgx._prior_err, x0)))
            init.insert(fgx.Xk(0), x0); xp = x0; ds = a = 0.
        else:
            ds, a, dt = float(pkt["ds"][k]), float(pkt["gy"][k]), float(pkt["dt"][k])
            g.add(gtsam.CustomFactor(fgx.gauss(fgx.odom_cov(prev, ds, a, dt, N, motion, lateral)), [fgx.Xk(k - 1), fgx.Xk(k)], partial(fgx._odom_err, ds, a, motion)))
            xp = fgx.transition(prev, ds, a, motion)[0]; init.insert(fgx.Xk(k), xp)
        if na:
            ph = None if k == 0 else prov.aug_phis(prev, xp, an, ds, a)
            for j, kind in enumerate(kinds):
                if k == 0:
                    g.add(gtsam.CustomFactor(gtsam.noiseModel.Isotropic.Sigma(1, 1.), [Kk(kind, 0)], fgx._bprior_err)); init.insert(Kk(kind, 0), np.array([0.]))
                else:
                    g.add(gtsam.CustomFactor(gtsam.noiseModel.Isotropic.Sigma(1, math.sqrt(1 - ph[j] * ph[j])), [Kk(kind, k - 1), Kk(kind, k)], partial(fgx._gm_err, ph[j])))
                    init.insert(Kk(kind, k), np.array([ph[j] * bprev[j]]))
        idx, mu, R, C = prov.meas(k, xp, ds, a, an)
        if na:
            g.add(gtsam.CustomFactor(fgx.gauss(R), [fgx.Xk(k)] + [Kk(kind, k) for kind in kinds], partial(_meas_err_aug, hc, pkt["z"][k][idx], mu, idx, C)))
            for kind in kinds: akeys.push_back(Kk(kind, k))
            isam.update(g, init, [], None, akeys)
        else:
            g.add(gtsam.CustomFactor(fgx.gauss(R), [fgx.Xk(k)], partial(fgu._meas_err, hc, pkt["z"][k][idx], mu, idx))); isam.update(g, init)
        xk = fgx._est(isam, fgx.Xk(k)); xs.append(xk); Ps.append(np.array(isam.marginalCovariance(fgx.Xk(k)))); prev = xk
        if na: bprev = np.array([float(fgx._est(isam, Kk(kind, k))[0]) for kind in kinds])
    return dict(x=np.array(xs), P=np.array(Ps), wall=time.time() - t0, h_calls=hc.n)


# ----------------------------------------------------------------------------------------------- metrics
def metrics(x, P, T, an, sig_alpha0):
    """fgu.metrics plus heading-capture measures (both covariance versions):
    nh_lock1083_max longest run of packets with heading NEES > 10.83 (chi2_1 0.999)
    fail            nh_lock1083_max >= 50  (VERIFY-HC-001 v2 primary failure definition; judged on "floor")
    nh_ma50_max     max over k of the 50-packet mean of the heading NEES      (secondary)
    nh_lock_max     longest run of packets with heading NEES > 3.84 (95 %)   (secondary)
    recovery_k_c    recovery k with no recovery censored to the run length"""
    out = fgu.metrics(x, P, T, an, sig_alpha0); n = len(x); err = fgx.wrap(x[:, 2] - T[:n, 2])
    g = np.c_[-(x[:, 1] - an[1]), x[:, 0] - an[0], np.ones(n)]
    for tag, PP in (("raw", P), ("floor", P + sig_alpha0 ** 2 * np.einsum("ni,nj->nij", g, g))):
        nh = err ** 2 / PP[:, 2, 2]; w = 50
        ma = np.convolve(nh, np.ones(w) / w, mode="valid") if n >= w else np.array([nh.mean()])
        def longest(mask):
            run = best = 0
            for v in mask:
                run = run + 1 if v else 0; best = max(best, run)
            return best
        l108 = longest(nh > 10.827566170662733)
        out[tag].update(nh_ma50_max=float(ma.max()), nh_lock_max=int(longest(nh > 3.841458820694124)), nh_lock1083_max=int(l108), fail=bool(l108 >= 50))
    out["recovery_k_c"] = out["recovery_k"] if out["recovery_k"] is not None else n
    out["yaw_err_deg_first400"] = np.degrees(err[:400]).round(3).tolist()
    return out
