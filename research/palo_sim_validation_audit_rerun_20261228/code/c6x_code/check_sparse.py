"""Sparse case through the archived filter code (ekf.py with its station table and covariance replaced), and online states with sigma -> 0."""
import sys, numpy as np, pandas as pd
from calib import *; import kern; from subsets import NOM
sys.path.insert(0, str(C6/'code')); import ekf
D = Data(); c = calibrate(NOM[3], D); st = pd.DataFrame(np.c_[c['fit'].x, c['mC']], columns=['dx', 'c0', 'a', 'b'])
ekf.pd = type('P', (), dict(DataFrame=pd.DataFrame, read_csv=staticmethod(lambda *a, **k: st))); ekf.COV.update(V_s=list(c['vs']), V_r_m2=list(c['vr']), kappa_s=c['ks'], kappa_r=c['kr']); ekf.CONFIG['range_model'].update(b0_m_fixed=c['b0'], b1_m_fitted=c['b1'])
for r in ('Zigzag', 'Loop'):
    o = kern.run(r, [kern.cfg(c)]); a = kern.run(r, [kern.cfg(c, aug=(1e-9, 1e-9, 1.))]); d = ekf.run(r, 'H2')[0]
    print(r, 'max per-seed diff vs archived code', np.abs(o['head'][0]-d.head_rmse).max(), 'online sigma->0', np.abs(o['head']-a['head']).max(), 'median', np.median(o['head']))
