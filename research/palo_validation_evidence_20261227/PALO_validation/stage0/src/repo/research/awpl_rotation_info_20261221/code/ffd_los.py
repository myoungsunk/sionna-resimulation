"""LoS-only forward model of the dual-LP observable s from the HFSS far-field banks (simulation).

World frame = C6 drive frame: x along the corridor, y left, z up. Anchor at (AX, AY) and HEIGHT above the tag.
Tag: dual-LP antenna facing up, its local x axis = robot forward, rotated by heading psi about z.
Anchor: the LP_plus45 port of the same antenna, facing down (180 deg about local x). With no extra yaw its boresight
polarization lies at azimuth -45 deg. Port labels follow the measured convention: measured port A = HFSS LP_minus45,
so s = (Q_minus - Q_plus)/(Q_minus + Q_plus). This frame and sign were chosen because they reproduce the Sionna RT LoS fit
of the 26 sweep stations (eta rms 0.009, psi0 rms 0.18 deg, check_frame() in sim_map.py); the other three flip/sign
combinations miss psi0 by 10-90 deg.
Received voltage of tag port +/-: V = E_anchor(k) . E_tag(-k) in world Cartesian components (reciprocity, no conjugate),
k = unit vector from anchor to tag. Q = |V|^2 averaged over the subsampled band (every 8th of 257 bins, 6.25-6.75 GHz).
s = (Q+ - Q-)/(Q+ + Q-), eq. (1) of the manuscript.
"""
from pathlib import Path
import numpy as np

AX, AY, HEIGHT = 3.3109063368029705, 0.00988567283302538, 1.568


def load(path):
    d = np.load(path)
    return dict(th=np.deg2rad(d['theta_deg']), ph=np.deg2rad(d['phi_deg']), Et=d['e_theta'], Ep=d['e_phi'])


def _interp(b, theta, phi):
    """Bilinear interpolation of (E_theta, E_phi) on the 1 deg grid. theta, phi: arrays (N,). returns (F, N) complex."""
    th, ph = b['th'], b['ph']
    dth, dph = th[1] - th[0], ph[1] - ph[0]
    phi = (phi - ph[0]) % (2 * np.pi) + ph[0]
    it = np.clip((theta - th[0]) / dth, 0, len(th) - 1 - 1e-9); ip = np.clip((phi - ph[0]) / dph, 0, len(ph) - 1 - 1e-9)
    i0, j0 = it.astype(int), ip.astype(int); ft, fp = it - i0, ip - j0
    out = []
    for E in (b['Et'], b['Ep']):
        v = (E[:, i0, j0] * (1 - ft) * (1 - fp) + E[:, i0 + 1, j0] * ft * (1 - fp)
             + E[:, i0, j0 + 1] * (1 - ft) * fp + E[:, i0 + 1, j0 + 1] * ft * fp)
        out.append(v)
    return out


def field_world(b, R, kdir):
    """World-frame field vector (F, N, 3) radiated by an antenna with rotation R (local->world) toward world unit directions kdir (N,3)."""
    kl = kdir @ R  # = R^T k for each row
    theta = np.arccos(np.clip(kl[:, 2], -1, 1)); phi = np.arctan2(kl[:, 1], kl[:, 0])
    Et, Ep = _interp(b, theta, phi)
    ct, st, cp, sp = np.cos(theta), np.sin(theta), np.cos(phi), np.sin(phi)
    th_hat = np.stack([ct * cp, ct * sp, -st], 1); ph_hat = np.stack([-sp, cp, np.zeros_like(sp)], 1)
    El = Et[..., None] * th_hat[None] + Ep[..., None] * ph_hat[None]
    return El @ R.T


def Rz(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


RX180 = np.diag([1.0, -1.0, -1.0])


class LoSModel:
    def __init__(self, plus_path, minus_path, anchor_yaw_deg=0.0, flip=None, sign=-1.0):
        self.bp, self.bm = load(plus_path), load(minus_path)
        self.sign = sign
        self.Ra = Rz(np.deg2rad(anchor_yaw_deg)) @ (RX180 if flip is None else flip)

    def s(self, x, y, psi, gamma_offset_deg=0.0, return_q=False, chunk=20000):
        """x, y (drive frame, m), psi (rad): broadcastable arrays. Returns s with the broadcast shape.
        gamma_offset_deg rotates the anchor about the vertical axis (used to check H_s g = -ds/dgamma)."""
        x, y, psi = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(psi, float))
        shp = x.shape; x, y, psi = x.ravel(), y.ravel(), psi.ravel()
        if len(x) > chunk:
            parts = [self.s(x[i:i + chunk], y[i:i + chunk], psi[i:i + chunk], gamma_offset_deg, return_q, chunk)
                     for i in range(0, len(x), chunk)]
            if return_q:
                return tuple(np.concatenate([p[j] for p in parts]).reshape(shp) for j in range(3))
            return np.concatenate(parts).reshape(shp)
        Ra = self.Ra if gamma_offset_deg == 0 else Rz(np.deg2rad(gamma_offset_deg)) @ self.Ra
        k = np.stack([x - AX, y - AY, -np.full_like(x, HEIGHT)], 1); k /= np.linalg.norm(k, axis=1, keepdims=True)
        Ea = field_world(self.bp, Ra, k)                         # (F,N,3)
        Q = []
        for b in (self.bp, self.bm):
            # tag rotation differs per sample: rotate -k into each tag's local frame
            kl = np.empty_like(k); c, s_ = np.cos(psi), np.sin(psi)
            kl[:, 0] = c * (-k[:, 0]) + s_ * (-k[:, 1]); kl[:, 1] = -s_ * (-k[:, 0]) + c * (-k[:, 1]); kl[:, 2] = -k[:, 2]
            El = field_world(b, np.eye(3), kl)                   # local components (F,N,3)
            Ew = np.empty_like(El)
            Ew[..., 0] = c * El[..., 0] - s_ * El[..., 1]; Ew[..., 1] = s_ * El[..., 0] + c * El[..., 1]; Ew[..., 2] = El[..., 2]
            V = np.einsum('fnc,fnc->fn', Ea, Ew)
            Q.append((np.abs(V) ** 2).mean(0))
        s = self.sign * (Q[0] - Q[1]) / (Q[0] + Q[1])
        if return_q:
            return s.reshape(shp), Q[0].reshape(shp), Q[1].reshape(shp)
        return s.reshape(shp)


def fit4(psi, s):
    """Fit s = c0 + a cos2psi + b sin2psi; returns c0, eta, psi0 (deg)."""
    A = np.c_[np.ones_like(psi), np.cos(2 * psi), np.sin(2 * psi)]
    c = np.linalg.lstsq(A, s, rcond=None)[0]
    return c[0], np.hypot(c[1], c[2]), 0.5 * np.degrees(np.arctan2(c[2], c[1]))
