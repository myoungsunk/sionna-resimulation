"""P1 closed forms. Angles in rad, lengths in m. Map +x = 0, CCW +. Derivations: P1/derivation.md.

TD = tag has ports A/B, anchor radiates one linear port (hardware, L3~L6 code). AD = anchor has ports A/B, tag has one port.
m = (1-kappa)/(1+kappa); kappa = radial/tangential field ratio of the whole link. m=0 -> L1_ideal, m=m_dipole(r) -> L2_geomLoS.
"""
import numpy as np

H = 1.568                    # anchor-tag height difference [m]
ALPHA = -np.pi / 4           # map-frame angle of the anchor +45 port after diag(1,-1,-1)


def m_dipole(r, h=H):
    return r**2 / (r**2 + 2 * h**2)


def delta_td(phi, m):
    """TD phase shift: s = cos 2(psi - delta)."""
    return -np.arctan2(m * np.cos(2 * phi), 1 + m * np.sin(2 * phi))


def s_td(psi, phi, m):
    return np.cos(2 * (psi - delta_td(phi, m)))


def _w(psi, phi, m):
    z = np.exp(2j * (psi + ALPHA - phi))
    return z, (z - m) / (1 - m * z), np.exp(2j * (phi - ALPHA))


def s_ad(psi, phi, m):
    _, w, rot = _w(psi, phi, m)
    return (rot * w).real


def ad_fourier(phi, m):
    """AD first-order coefficients (s0, eta, psi0) and RMS of all dropped harmonics; exact, not a fit."""
    return m * np.sin(2 * phi), 1 - m**2, 0.0, m * np.sqrt((1 - m**2) / 2)


def grad_td(dx, dy, psi, h=H):
    """L2 TD: [s_x, s_y, s_psi]. Smooth at dx=dy=0."""
    n, d = dx**2 - dy**2, 2 * h**2 + (dx + dy)**2
    q = n**2 + d**2
    dlt_x = -(2 * dx * d - 2 * n * (dx + dy)) / q
    dlt_y = -(-2 * dy * d - 2 * n * (dx + dy)) / q
    a = -2 * np.sin(2 * (psi + np.arctan2(n, d)))
    return np.stack([-a * dlt_x, -a * dlt_y, a], -1)


def grad_ad(dx, dy, psi, h=H):
    """L2 AD: [s_x, s_y, s_psi]; the position part is exactly 0 at r=0."""
    r2 = dx**2 + dy**2
    phi, m = np.arctan2(dy, dx), r2 / (r2 + 2 * h**2)
    z, w, rot = _w(psi, phi, m)
    wz, wm = (1 - m**2) / (1 - m * z)**2, (z**2 - 1) / (1 - m * z)**2
    s_phi, s_m = (2j * rot * (w - z * wz)).real, (rot * wm).real
    r2s = np.where(r2 > 0, r2, 1.0)
    mr = 4 * h**2 / (r2 + 2 * h**2)**2      # (dm/dr)/r
    return np.stack([s_m * mr * dx - s_phi * dy / r2s, s_m * mr * dy + s_phi * dx / r2s, (rot * 2j * z * wz).real], -1)


def power_td(phi, m):
    """(Q_A+Q_B) relative to an unprojected link, kappa=(1-m)/(1+m), pattern part only (no 1/R^2)."""
    k = (1 - m) / (1 + m)
    return k**2 * np.cos(ALPHA - phi)**2 + np.sin(ALPHA - phi)**2


def power_ad(psi, phi, m):
    k, u = (1 - m) / (1 + m), psi + ALPHA - phi
    return k**2 * np.cos(u)**2 + np.sin(u)**2


def var_s_ports(qa, qb, va, vb, cab=0.0):
    """First-order variance of s from port power variances."""
    return 4 * (qb**2 * va + qa**2 * vb - 2 * qa * qb * cab) / (qa + qb)**4


def var_s_field(s, snr):
    """Complex Gaussian field noise of power N in each port, snr=(Q_A+Q_B)/N, first order in delta Q."""
    return 2 * (1 - s**2) / snr + 2 * (1 + s**2) / snr**2


def info_psi(a, v, v_psi=0.0):
    """(mean term, variance-derivative term) of Gaussian Fisher information; v = Var(s)."""
    return a**2 / v, v_psi**2 / (2 * v**2)


def info_effective(hs, P, v):
    """Heading information added by one s when (x,y,psi) has prior covariance P, position marginalised."""
    b = P[:2, 2] / P[2, 2]
    ppc = P[:2, :2] - np.outer(P[:2, 2], P[:2, 2]) / P[2, 2]
    return (hs[2] + hs[:2] @ b)**2 / (v + hs[:2] @ ppc @ hs[:2])
