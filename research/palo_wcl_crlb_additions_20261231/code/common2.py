"""Paths and shared functions. Reads this folder and the two sibling packages on the same branch."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parent.parent; IN = ROOT/'inputs'; OUT = ROOT/'results'
KP = ROOT.parent/'palo_wcl_bounds_kappa_20261229'; RT = ROOT.parent/'palo_rt_baseline_pdoa_ekf_20261229/results'
sys.path.insert(0, str(KP/'code')); import common as kc      # calibrated model, trajectories, correlation parameters
rms = lambda v: float(np.sqrt(np.mean(np.asarray(v, float)**2)))
design = lambda p: np.c_[np.ones(len(p)), np.cos(2*np.deg2rad(p)), np.sin(2*np.deg2rad(p))]
lsq = lambda p, y: np.linalg.lstsq(design(p), y, rcond=None)[0]
EDGES = [.45, 1.65, 2.25]; ZONES = ['0-0.45', '0.45-1.65', '1.65-2.25', '>2.25']
zone = lambda u: np.digitize(np.abs(u), EDGES)
PACKET_SD = np.array([.057, .049, .083, .108])               # median within-pose SD of s in the four zones (s01_sweep_combos.csv)
POSES = pd.read_csv(IN/'centerline_poses.csv'); REF = pd.read_csv(KP/'calibration/stations_22.csv', encoding='utf-8-sig')
U = REF.dx.values; Q = REF[['c0', 'a', 'b']].values; VISITS = [r.split('+') for r in REF.station]
def corr_cov(x, y, psi, sd, F, w=None):
    """Covariance of correlated Gaussian errors: rho = w exp(-dp/Lx - dpsi/Lpsi) off the diagonal, 1 on it."""
    dp = np.hypot(x[:, None]-x[None], y[:, None]-y[None]); da = np.rad2deg(np.abs((psi[:, None]-psi[None]+np.pi) % (2*np.pi)-np.pi))
    C = F['w']*np.exp(-dp/F['Lx']-da/F['Lpsi']); np.fill_diagonal(C, 1.); return C*sd[:, None]*sd[None]
def centerline_lolo():
    """Leave one centerline location out: interpolate the three coefficients from the other locations."""
    R = []
    for j in range(1, len(U)-1):
        use = np.arange(len(U)) != j; q = np.array([np.interp(U[j], U[use], Q[use, k]) for k in range(3)])
        for s in VISITS[j]:
            d = POSES[POSES.station == s]; p = d.psi_deg.values
            R.append(pd.DataFrame(dict(loc=j, station=s, u=U[j], psi=p, s=d.s_PRIMARY.values, pred=design(p)@q)))
    R = pd.concat(R, ignore_index=True); R['res'] = R.s-R.pred; R['z'] = zone(R.u); return R
