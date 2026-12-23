"""Pre-registration diagnostic, signed q vs fixed-position h_psi.
python sign_audit.py /path/to/awpl_rotation_info_20261221/results output.csv
LoS grid interpolation only. Not per-port powers or measured remount predictions."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.ndimage import map_coordinates
import sys,hashlib
src=Path(sys.argv[1])
drive=src/'meas_drive_epochs.csv.gz'
raw=src/'sim_grid_los.csv.gz'
assert hashlib.sha256(drive.read_bytes()).hexdigest()=='4d30c2920a273d9e6550060b339338deb904177593eb76a77c5c32c3cf3a410d'
assert hashlib.sha256(raw.read_bytes()).hexdigest()=='1162bb62ed6a380171bf89ac9dd8d5917f834fb4a1b8983a43619bbf50f45410'
d=pd.read_csv(drive)
g=pd.read_csv(raw).sort_values(['dx_m','dy_m','psi_deg'])
records=[]
for angle in [0,22.5,-22.5,25,-25,45,-45]:
    pos=[10*(d.dx+3.6),10*(d.dy+.9),14+((np.rad2deg(d.psi)+angle)%360)/5]
    q,h=(map_coordinates(np.pad(g[f].to_numpy().reshape(75,19,72),((0,0),(0,0),(14,14)),mode='wrap'),pos,order=3,mode='mirror') for f in ['Hs_g','ds_dpsi'])
    for route,t in d.groupby('route'):
        for threshold in [0,.1,.25]:
            m=(d.route==route)&(abs(q)>threshold)&(abs(h)>threshold)
            opp=int((q[m]*h[m]<0).sum())
            records.append(dict(route=route,tag_deg=angle,sensitivity_cutoff_per_rad=threshold,n_total=len(t),n_retained=m.sum(),n_opposite=opp,pct_opposite=100*opp/m.sum()))
pd.DataFrame(records).to_csv(sys.argv[2],index=False,float_format='%.6g')
