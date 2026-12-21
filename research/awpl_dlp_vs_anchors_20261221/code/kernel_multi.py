"""Multi-anchor generalisation of the frozen AWPL C6 filter kernel (c6_snapshot/code/ekf.py, run_ekf5f).

Changes relative to the C6 kernel, and nothing else:
  * K range anchors instead of one. Anchor j has its own position (x_j, y_j) on the ceiling (same height
    difference H as the real anchor), the same range model h_r = ell + b0 + b1 d^2/ell^2 and its own dynamic
    bias state b_r,j (same prior 0.1 m and random walk as the C6 b_r).
  * Range noise R for anchor j uses kappa_r * V_r(d_j), with d_j the horizontal distance to anchor j
    (C6 evaluates V_r at the distance to its single anchor).
  * The dual-LP s update is unchanged and always refers to the real anchor (station model is calibrated there).
  * Measurements are passed in as arrays (t, s, Z[:, j]); NaN means "not scheduled / not available".

State layout: [x, y, psi, b_g, b_r,1, (inactive C6 sixth state), b_r,2, ..., b_r,K], so for K = 1 the matrices
have exactly the C6 shape and the update order is C6's (range then s). run_axes-style reproduction of C6 Table I
is asserted in run_compare.py.
"""
from pathlib import Path
import json
import numpy as np

SNAP = Path(__file__).resolve().parent.parent / 'c6_snapshot'
CONFIG = json.loads((SNAP / 'coefficients.json').read_bytes())
AX1, AY1 = CONFIG['geometry']['drive_anchor_m']
H = CONFIG['geometry']['height_difference_m']
SEEDS = CONFIG['filter']['seeds']
GATE = CONFIG['filter']['gate_nis']
COV = CONFIG['covariance']
GRID = np.asarray(COV['horizontal_knots_m'])
B0 = CONFIG['range_model']['b0_m_fixed']
B1 = CONFIG['range_model']['b1_m_fitted']


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def vt_at(x, y, ax, ay, v):
    return np.interp(np.hypot(x - ax, y - ay), GRID, v)


def hr_anchor(x, y, ax, ay):
    """C6 range model for an anchor at (ax, ay); returns value and d/dx, d/dy (bias state added by caller)."""
    dx = x - ax; dy = y - ay; rho2 = dx * dx + dy * dy; L2 = rho2 + H * H; L = np.sqrt(L2)
    J = 1 / L + 2 * B1 * H * H / (L2 * L2)
    return L + B0 + B1 * rho2 / L2, dx * J, dy * J


class StationModel:
    def __init__(self, stations):
        self.dx = stations['dx'].to_numpy()
        self.C0, self.A, self.B = (stations[k].to_numpy() for k in ('c0', 'a', 'b'))
        self.dC0, self.dA, self.dB = (np.gradient(v, self.dx) for v in (self.C0, self.A, self.B))

    def hs(self, x, psi):
        d = x - AX1
        dc = np.clip(d, self.dx[0], self.dx[-1])
        inr = (d > self.dx[0]) & (d < self.dx[-1])
        c2, s2 = np.cos(2 * psi), np.sin(2 * psi)
        a, b = np.interp(dc, self.dx, self.A), np.interp(dc, self.dx, self.B)
        hx = np.interp(dc, self.dx, self.dC0) + np.interp(dc, self.dx, self.dA) * c2 + np.interp(dc, self.dx, self.dB) * s2
        return np.interp(dc, self.dx, self.C0) + a * c2 + b * s2, np.where(inr, hx, 0.0), -2 * a * s2 + 2 * b * c2


def run(U, Tr, t0, t1, rows_t, rows_s, Z, anchors, model, use_s,
        arw_deg=0.08, scale=0.01, wheel=0.01, bg0_deg=0.03, bgrw=np.deg2rad(0.0003) ** 2,
        rb0=0.1, psi0_sig_deg=3.0, rbrw=0.01 ** 2 / 100):
    """U: (n,3) [t, ds, wz]. Tr: (m,4) [t, x, y, yaw] reference. rows_*: RF epochs (all txn rows in window).
    Z: (len(rows_t), K) ranges, NaN = no measurement from that anchor at that epoch. anchors: (K, 2).
    use_s: apply the s update where rows_s is finite.  Returns dict of per-seed metrics and epoch errors."""
    anchors = np.asarray(anchors, float).reshape(-1, 2)
    K = anchors.shape[0] if Z is not None else 0
    rss = np.array(COV['V_s']); rrr = COV['kappa_r'] * np.array(COV['V_r_m2']); kappa_s = COV['kappa_s']
    m = (U[:, 0] >= t0) & (U[:, 0] <= t1); u = U[m]
    mx = (rows_t >= t0) & (rows_t <= t1)
    xt = rows_t[mx]; xs = rows_s[mx]; xz = Z[mx] if K else None
    S = len(SEEDS); rng = [np.random.default_rng(s) for s in SEEDS]
    tx = lambda t: np.interp(t, Tr[:, 0], Tr[:, 1]); ty = lambda t: np.interp(t, Tr[:, 0], Tr[:, 2])
    tp = lambda t: np.interp(t, Tr[:, 0], Tr[:, 3])
    ARW = np.deg2rad(arw_deg)
    bidx = [4] + [6 + j for j in range(max(K - 1, 0))]
    NS = 6 + max(K - 1, 0)
    St = np.zeros((S, NS)); a = u[0, 0]
    St[:, 0] = tx(a) + np.array([g.normal(0, 0.1) for g in rng]); St[:, 1] = ty(a) + np.array([g.normal(0, 0.1) for g in rng])
    St[:, 2] = tp(a) + np.array([g.normal(0, np.deg2rad(3)) for g in rng])
    P = np.zeros((S, NS, NS)); P[:, 0, 0] = P[:, 1, 1] = 0.01; P[:, 2, 2] = np.deg2rad(psi0_sig_deg) ** 2
    P[:, 3, 3] = np.deg2rad(bg0_deg) ** 2
    for b in bidx:
        P[:, b, b] = rb0 ** 2
    I = np.tile(np.eye(NS), (S, 1, 1))
    ut, uw, ud = u[:, 0], u[:, 2], u[:, 1]
    xi = 0; eh = []; exy = []; tt = []; nacc = {'r': 0, 's': 0}; ntry = {'r': 0, 's': 0}

    def update(Hr, nu, Rv, q):
        nonlocal St, P
        PH = np.einsum('sij,sj->si', P, Hr); Sn = np.einsum('si,si->s', Hr, PH) + Rv; ni = nu ** 2 / Sn; ok = ni <= GATE
        ntry[q] += S; nacc[q] += int(ok.sum())
        Kg = PH / Sn[:, None]; Kg[~ok] = 0; St = St + Kg * nu[:, None]
        IKH = I - np.einsum('si,sj->sij', Kg, Hr)
        P = IKH @ P @ IKH.transpose(0, 2, 1) + np.einsum('si,sj->sij', Kg, Kg) * Rv[:, None, None]

    for k in range(1, len(u)):
        dt = ut[k] - ut[k - 1]; ds = ud[k]; dpm = 0.5 * (uw[k] + uw[k - 1]) * dt
        dpe = dpm - St[:, 3] * dt; pm = St[:, 2] + dpe / 2; c, s = np.cos(pm), np.sin(pm)
        St[:, 0] += ds * c; St[:, 1] += ds * s; St[:, 2] = St[:, 2] + dpe
        F = np.tile(np.eye(NS), (S, 1, 1)); F[:, 0, 2] = -ds * s; F[:, 1, 2] = ds * c; F[:, 2, 3] = -dt
        Q = np.zeros((S, NS, NS)); qs = (wheel * ds) ** 2 + 1e-8
        Q[:, 0, 0] = qs * c * c + 1e-8; Q[:, 1, 1] = qs * s * s + 1e-8; Q[:, 0, 1] = Q[:, 1, 0] = qs * c * s
        Q[:, 2, 2] = ARW ** 2 * dt + (scale * dpm) ** 2; Q[:, 3, 3] = bgrw * dt
        for b in bidx:
            Q[:, b, b] = rbrw * dt
        P = F @ P @ F.transpose(0, 2, 1) + Q
        while xi < len(xt) and xt[xi] <= ut[k]:
            for j in range(K):
                zm = xz[xi, j]
                if not (0.5 < zm < 15):
                    continue
                ax, ay = anchors[j]; bj = bidx[j]
                hv, hx, hy = hr_anchor(St[:, 0], St[:, 1], ax, ay); hv = hv + St[:, bj]
                Hr = np.zeros((S, NS)); Hr[:, 0], Hr[:, 1], Hr[:, bj] = hx, hy, 1.0
                update(Hr, zm - hv, vt_at(St[:, 0], St[:, 1], ax, ay, rrr), 'r')
            if use_s and np.isfinite(xs[xi]):
                hv, hx, hp = model.hs(St[:, 0], St[:, 2])
                Hr = np.zeros((S, NS)); Hr[:, 0], Hr[:, 2] = hx, hp
                update(Hr, xs[xi] - hv, kappa_s * vt_at(St[:, 0], St[:, 1], AX1, AY1, rss), 's')
            t = xt[xi]; xi += 1
            e = np.stack([St[:, 0] - tx(t), St[:, 1] - ty(t), wrap(St[:, 2] - tp(t))], 1)
            tt.append(t); eh.append(e[:, 2]); exy.append(np.hypot(e[:, 0], e[:, 1]))
    eh = np.rad2deg(np.array(eh)); exy = np.array(exy)
    return dict(t=np.array(tt), eh=eh, exy=exy,
                head_rmse=np.sqrt((eh ** 2).mean(0)), xy_rmse=np.sqrt((exy ** 2).mean(0)),
                head_p95=np.percentile(np.abs(eh), 95, axis=0), xy_p95=np.percentile(exy, 95, axis=0),
                accept_r=nacc['r'] / max(ntry['r'], 1), accept_s=nacc['s'] / max(ntry['s'], 1),
                n_r=ntry['r'] // S, n_s=ntry['s'] // S)
