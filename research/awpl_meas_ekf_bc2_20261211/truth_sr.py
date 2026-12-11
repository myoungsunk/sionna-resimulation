"""Truth quality for the short-route drives: map-ICP rms/inliers and the kit-vs-map yaw offset delta (deg) used to align truth yaw."""
import os,pickle,numpy as np,pandas as pd,load
load.ROOT=os.environ['SR_ROOT']; os.environ['WORK']=os.environ['SR_WORK']
from truth import truth
R=[]
for r in 'S1_R18,S2_R18,A1_R19B,A2_R19B,A2_R20,C2S_R20,B_SEAM055_R20'.split(','):
    D=pickle.load(open(f"{os.environ['SR_WORK']}/mapicp_{r}.pkl",'rb')); T,d=truth(r)
    R.append(dict(run=r,n_scans=len(D),nan=int(D.mx.isna().sum()),rms_mm_median=1000*D.rms.median(),inlier_median=D.inl.median(),delta_deg=np.rad2deg(d)))
pd.DataFrame(R).round(3).to_csv(os.environ['SR_WORK']+'/out/truth_sr_quality.csv',index=False); print(pd.DataFrame(R).round(3).to_string())
