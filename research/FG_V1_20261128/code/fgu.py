"""Stage U estimators: structure S1 / U0 (Fable reply 3) and its ablations, plus T1 through the same code path.

Measurement providers (one fresh object per run; .meas(k, xp, ds, a) -> (idx, mu, R) for the packet, fixed in the factor):
  T1Prov  : fgx.MeasModel arm T1 (R_fit, E inflation) with the near-tie-safe kriging (mu_sweep_tiefix). Reproduces fgx.
  UProv   : U0 family, parameters from results/STAGEU_MODEL.json (fold of the evaluated route; nothing fitted on it)
    mean     mu_s = a0 + a2 cos 2psi + b2 sin 2psi (K = 10 stations, interpolated in rho), mu_r station mean     ["table"]
             or the dense-sweep kriging (tiefix)                                                              ["krig", U+krig]
    variance sigma_r^2 by rho bin (4 bins; 3 bins for U-near), sigma_s^2 = exp(piecewise-linear in elevation)
    corr.    E method per channel, kappa = (1+phi)/(1-phi), phi <= 0.99, Delta = odometry distance since the last USED
             packet of that channel:  range phi_r = exp(-Delta_r / L_r)                     (U-kr: range white)
                                      s     phi_s = exp(-Delta_s g(rho) / L_s0), g = rho / sqrt(rho^2 + dz^2)
                                            (U-near: constant L_s, no g;  U+dpsi: extra -|Delta_psi| / L_psi, L_psi 19.3 deg)
    regime   dP = log_fp_power - (c0 + c1 log10 range_meas); 2-state HMM forward filter outside the graph (causal),
             emissions LOS N(0, sigma_dP_LOS^2), NLOS N(-1.2, sigma_dP_LOS^2) [provisional: equal variance, so the single-packet
             likelihood ratio is 1 at the spec threshold dP = -0.6 (6 dB)], p_stay 0.95 [provisional];
             P(NLOS) > 0.2: s not used, range variance max(9 sigma_r^2, 0.15^2) [provisional, no NLOS in N]   (U-reg: off)
  Output floor (reported next to the raw covariance): P_rep = P + sigma_alpha0^2 g g^T, g = (-(y-a_y), x-a_x, 1), the
  rotation-about-the-anchor mode that range and odometry cannot observe.
Estimators: EKF and FG (iSAM2 lag = inf, QR, relinearizeThreshold 1e-3, skip 1, same as fgx). Option relin_window W: poses
older than W packets keep their linearization point (noRelinKeys) - still in the graph, information kept; only the
relinearization of old poses is skipped. W = None is exact fgx behaviour.
"""
import math, time, json
from functools import partial
import numpy as np
import gtsam
import fgx
import mu_sweep_tiefix as MST

fgx.MS = MST                                                        # near-tie-safe kriging for every fgx.MeasModel here
PHI_MAX = 0.99
RB4 = np.array([0, 1.5, 3, 6, 99.]); RB3 = np.array([0, 3, 6, 99.])
ARMS = {"U0": {}, "U-kr": dict(range_white=True), "U-near": dict(near3=True), "U-reg": dict(regime=False),
        "U+dpsi": dict(dpsi=True), "U+krig": dict(mean="krig")}


def kappa(phi):
    return (1 + phi) / (1 - phi)


class T1Prov:
    def __init__(self, frozen, range_model, use_mu=True):
        self.mm = fgx.MeasModel(dict(var="fit", corr="E"), frozen, range_model, use_mu=use_mu); self.sig_alpha0 = 0.

    def meas(self, k, xp, ds, a, an):
        ph = 0. if k == 0 else self.mm.phi(ds, a); m = self.mm.at(xp, an)
        return np.array([0, 1]), m["mu"], self.mm.R_white(m, ph)


def regime_pnlos(z_r, logP, pb, p_stay=0.95, mu_n=-1.2, sd_n=None):
    sd_n = pb["sigma_dP_LOS"] if sd_n is None else sd_n
    dP = logP - (pb["c0"] + pb["c1"] * np.log10(np.maximum(z_r, 1e-3))); sl = pb["sigma_dP_LOS"]
    lik = np.c_[np.exp(-0.5 * (dP / sl) ** 2) / sl, np.exp(-0.5 * ((dP - mu_n) / sd_n) ** 2) / sd_n]
    T = np.array([[p_stay, 1 - p_stay], [1 - p_stay, p_stay]]); p = np.array([0.95, 0.05]); out = np.empty(len(dP))
    for k in range(len(dP)):
        if k: p = T.T @ p
        p = p * lik[k] + 1e-300; p /= p.sum(); out[k] = p[1]
    return out, dP


class UProv:
    def __init__(self, arm, model, fold, pnlos=None, Lpsi_deg=19.3, zero_mean=False):
        o = dict(mean="table", range_white=False, near3=False, regime=True, dpsi=False); o.update(ARMS[arm]); self.o = o
        if zero_mean: o["mean"] = "zero"                           # S-GM v2: data generated without a mean
        self.tab = np.asarray(model["mu_table"]["rows"], float); self.dz = float(model["dz"])
        self.kn = np.asarray(fold["elev_knots_deg"], float)[::-1]; self.th = np.asarray(fold["log_sigma2_s_at_elev_knots"], float)[::-1]
        self.sr, self.rb = (np.asarray(fold["sigma_r_3bin"]), RB3) if o["near3"] else (np.asarray(fold["sigma_r_4bin"]), RB4)
        self.Lr = float(fold["L_r"]["L"]); self.Ls = float(fold["L_s_const" if o["near3"] else "L_s0_scaled"]["L"]); self.Lp = math.radians(Lpsi_deg)
        self.pn = pnlos if o["regime"] else None; self.sig_alpha0 = float(model["sigma_alpha0"]["rad"])
        self.dr = self.dsd = self.dps = None                       # odometry since the last used packet (None: none used yet)
        self.log = []

    def mean(self, xp, rho):
        if self.o["mean"] == "zero": return np.zeros(2)
        if self.o["mean"] == "krig":
            q = np.array([[xp[0], xp[1], xp[2]]]); return np.array([float(MST.krige_s(q, lab="e_r")[0][0]), float(MST.krige_s(q)[0][0])])
        a0, a2, b2, mr = (np.interp(rho, self.tab[:, 0], self.tab[:, j]) for j in (1, 2, 3, 4))
        return np.array([mr, a0 + a2 * math.cos(2 * xp[2]) + b2 * math.sin(2 * xp[2])])

    def meas(self, k, xp, ds, a, an):
        if self.dr is not None: self.dr += abs(ds)
        if self.dsd is not None: self.dsd += abs(ds); self.dps += abs(a)
        rho = math.hypot(xp[0] - an[0], xp[1] - an[1]); mu = self.mean(xp, rho)
        sr2 = float(self.sr[int(np.clip(np.searchsorted(self.rb, rho, side="right") - 1, 0, len(self.sr) - 1))]) ** 2
        ss2 = float(np.exp(np.interp(math.degrees(math.atan2(self.dz, rho)), self.kn, self.th)))
        nl = self.pn is not None and self.pn[k] > 0.2
        if nl: sr2 = max(9 * sr2, 0.15 ** 2)
        ph_r = 0. if (self.dr is None or self.o["range_white"]) else min(math.exp(-self.dr / self.Lr), PHI_MAX)
        Rr = sr2 * kappa(ph_r); self.dr = 0.
        if nl:
            self.log.append((rho, ph_r, np.nan, 1)); return np.array([0]), mu[:1], np.array([[Rr]])
        if self.dsd is None: ph_s = 0.
        else:
            g = 1. if self.o["near3"] else rho / math.sqrt(rho * rho + self.dz * self.dz)
            ph_s = min(math.exp(-self.dsd * g / self.Ls - (self.dps / self.Lp if self.o["dpsi"] else 0.)), PHI_MAX)
        self.dsd = 0.; self.dps = 0.; self.log.append((rho, ph_r, ph_s, 0))
        return np.array([0, 1]), mu, np.diag([Rr, ss2 * kappa(ph_s)])


# ----------------------------------------------------------------------------------------------- estimators
def ekf(pkt, hfun, prov, N, an, motion, lateral=1e-4, nmax=None):
    x = pkt["x0"][:3].astype(float).copy(); P = pkt["P0"][:3, :3].astype(float).copy(); xs, Ps = [], []
    for k in range(len(pkt["t"]) if nmax is None else min(nmax, len(pkt["t"]))):
        if k:
            ds, a, dt = float(pkt["ds"][k]), float(pkt["gy"][k]), float(pkt["dt"][k])
            y, F, _ = fgx.transition(x, ds, a, motion); Pp = F @ P @ F.T + fgx.odom_cov(x, ds, a, dt, N, motion, lateral); Pp = (Pp + Pp.T) / 2
        else:
            ds = a = 0.; y, Pp = x.copy(), P.copy()
        idx, mu, R = prov.meas(k, y, ds, a, an); h, J = hfun(y); H = J[idx]; nu = pkt["z"][k][idx] - (h[idx] + mu)
        S = H @ Pp @ H.T + R; S = (S + S.T) / 2; K = np.linalg.solve(S, H @ Pp).T
        x = y + K @ nu; x[2] = fgx.wrap(x[2]); Ia = np.eye(3) - K @ H; P = Ia @ Pp @ Ia.T + K @ R @ K.T; P = (P + P.T) / 2
        xs.append(x.copy()); Ps.append(P.copy())
    return dict(x=np.array(xs), P=np.array(Ps))


def _meas_err(hfun, z, mu, idx, this, v, H):
    x = v.atVector(this.keys()[0]); h, J = hfun(x)
    if H is not None: H[0] = J[idx]
    return h[idx] + mu - z


class Counted:
    def __init__(self, h): self.h = h; self.n = 0
    def __call__(self, x): self.n += 1; return self.h(x)


def fg(pkt, hfun, prov, N, an, motion, lateral=1e-4, thr=1e-3, nmax=None, relin_window=None):
    p = gtsam.ISAM2Params(); p.setFactorization("QR"); p.setRelinearizeThreshold(thr); p.relinearizeSkip = 1; isam = gtsam.ISAM2(p)
    hc = Counted(hfun); xs, Ps = [], []; prev = None; t0 = time.time()
    for k in range(len(pkt["t"]) if nmax is None else min(nmax, len(pkt["t"]))):
        g = gtsam.NonlinearFactorGraph(); init = gtsam.Values()
        if k == 0:
            x0 = pkt["x0"][:3].astype(float); g.add(gtsam.CustomFactor(fgx.gauss(pkt["P0"][:3, :3]), [fgx.Xk(0)], partial(fgx._prior_err, x0)))
            init.insert(fgx.Xk(0), x0); xp = x0; ds = a = 0.
        else:
            ds, a, dt = float(pkt["ds"][k]), float(pkt["gy"][k]), float(pkt["dt"][k])
            g.add(gtsam.CustomFactor(fgx.gauss(fgx.odom_cov(prev, ds, a, dt, N, motion, lateral)), [fgx.Xk(k - 1), fgx.Xk(k)], partial(fgx._odom_err, ds, a, motion)))
            xp = fgx.transition(prev, ds, a, motion)[0]; init.insert(fgx.Xk(k), xp)
        idx, mu, R = prov.meas(k, xp, ds, a, an)
        g.add(gtsam.CustomFactor(fgx.gauss(R), [fgx.Xk(k)], partial(_meas_err, hc, pkt["z"][k][idx], mu, idx)))
        if relin_window is not None and k > relin_window:
            nr = gtsam.KeyList()
            for j in range(k - relin_window): nr.push_back(fgx.Xk(j))
            isam.update(g, init, [], None, nr)
        else:
            isam.update(g, init)
        xk = fgx._est(isam, fgx.Xk(k)); xs.append(xk); Ps.append(np.array(isam.marginalCovariance(fgx.Xk(k)))); prev = xk
    return dict(x=np.array(xs), P=np.array(Ps), wall=time.time() - t0, h_calls=hc.n)


# ----------------------------------------------------------------------------------------------- metrics
def metrics(x, P, T, an, sig_alpha0, edges=(0, 1.5, 3, 6, 99)):
    n = len(x); T = T[:n]; err = x - T; err[:, 2] = fgx.wrap(err[:, 2])
    d = T[:, :2] - an[:2]; rho = np.linalg.norm(d, axis=1); ur = d / np.maximum(rho, 1e-9)[:, None]; ut = np.c_[-ur[:, 1], ur[:, 0]]
    g = np.c_[-(x[:, 1] - an[1]), x[:, 0] - an[0], np.ones(n)]; b = np.clip(np.searchsorted(edges, rho, side="right") - 1, 0, len(edges) - 2)
    out = dict(n=n, pos_rmse=float(np.sqrt(np.mean(np.sum(err[:, :2] ** 2, 1)))), yaw_rmse_deg=float(np.degrees(np.sqrt(np.mean(err[:, 2] ** 2)))),
               rad_rmse=float(np.sqrt(np.mean(np.sum(err[:, :2] * ur, 1) ** 2))), tan_rmse=float(np.sqrt(np.mean(np.sum(err[:, :2] * ut, 1) ** 2))))
    ye = np.degrees(err[:, 2]); rec = None; run = 0
    for k, v in enumerate(np.abs(ye) <= 2.):
        run = run + 1 if v else 0
        if run >= 50: rec = k - 49; break
    out["recovery_k"] = rec
    for tag, PP in (("raw", P), ("floor", P + sig_alpha0 ** 2 * np.einsum("ni,nj->nij", g, g))):
        nees = np.array([e @ np.linalg.solve(Pk, e) for e, Pk in zip(err, PP)])
        ers = np.sum(err[:, :2] * ur, 1); ets = np.sum(err[:, :2] * ut, 1)
        nr = ers ** 2 / np.einsum("ni,nij,nj->n", ur, PP[:, :2, :2], ur); nt = ets ** 2 / np.einsum("ni,nij,nj->n", ut, PP[:, :2, :2], ut); nh = err[:, 2] ** 2 / PP[:, 2, 2]
        r = dict(anees=float(nees.mean()), log_anees=float(np.log(nees.mean())), cover95=float(np.mean(nees <= 7.814727903251178)),
                 nees_rad=float(nr.mean()), nees_tan=float(nt.mean()), nees_head=float(nh.mean()),
                 cover95_head=float(np.mean(nh <= 3.841458820694124)))
        r["by_bin"] = {str(j): (dict(anees=float(nees[b == j].mean()), nees_rad=float(nr[b == j].mean()), nees_tan=float(nt[b == j].mean()),
                                     nees_head=float(nh[b == j].mean()), n=int((b == j).sum())) if (b == j).any() else None) for j in range(len(edges) - 1)}
        out[tag] = r
    return out
