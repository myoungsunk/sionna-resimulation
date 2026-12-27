"""Shared constants: C6 geometry and R_ss, paths."""
from pathlib import Path
import json
import numpy as np

HERE = Path(__file__).resolve().parent.parent
REF = HERE.parent / 'awpl_heading_rmse_vs_axes_20261221'          # C6 snapshot copied by the 2026-12-21 axes analysis
C6 = REF / 'c6_snapshot'
CFG = json.loads((C6 / 'coefficients.json').read_text())
AX, AY = CFG['geometry']['drive_anchor_m']
H = CFG['geometry']['height_difference_m']
GRID = np.asarray(CFG['covariance']['horizontal_knots_m'])
V_S = np.asarray(CFG['covariance']['V_s'])
KAPPA_S = CFG['covariance']['kappa_s']
R_SS_KNOTS = KAPPA_S * V_S                                           # the filter's R_ss at the knots (C6, H2)
REAR0, LAT0 = 2.0476936631970295, 0.00571432716697462               # map -> drive frame (x_map = x + REAR0)
WORK = Path('/home/user/work')                                       # large inputs that are not committed


def r_ss(dx, dy):
    """C6 R_ss as the filter evaluates it (np.interp on horizontal anchor distance)."""
    return np.interp(np.hypot(dx, dy), GRID, R_SS_KNOTS)


def zone(dx, dy=0.0):
    """C6 zone index on |x - AX| (filter uses x only), 0 near <0.8, 1 mid <2, 2 far."""
    a = np.abs(dx)
    return np.where(a < .8, 0, np.where(a < 2, 1, 2))


ZONES = ('near', 'mid', 'far')


def rot(dx, dy, a):
    c, s = np.cos(a), np.sin(a)
    return dx * c - dy * s, dx * s + dy * c


def wrapd(a):
    return (a + 180.0) % 360.0 - 180.0
