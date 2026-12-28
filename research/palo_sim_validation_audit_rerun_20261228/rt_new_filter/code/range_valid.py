"""One rule for a usable range, used by every script (audit of 2026-12-28): .5 m < z < 15 m."""
import numpy as np
LO, HI = .5, 15.
def ok(z): return (z > LO) & (z < HI)          # False for NaN
def clean(X):
    """radio table of a drive (t, s, range): invalid ranges become missing"""
    X = X.copy(); X[~ok(X[:, 2]), 2] = np.nan; return X
def check(*Z):
    for z in Z: z = np.asarray(z, float); z = z[np.isfinite(z)]; assert ok(z).all(), f'range outside {LO}..{HI} m reaches the filter: {z[~ok(z)][:5]}'
