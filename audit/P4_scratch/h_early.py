import os
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ[v]="1"
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
from c_lib import *
T=P4+'/server_trace'; POSE=pd.read_csv(T+'/DYNAMIC_8RUNS_POSES.csv'); A=M.V4_ANCHOR
def chunk(ids):
    bk=bank(); out=[]
    for i in ids:
        r=POSE.iloc[i]; t=load(T+f'/rt1/trace/position_{i:05}.npz'); rows,i0=describe(t,(r.x_map_m,r.y_map_m),A); h=synth(bk,t,[r.yaw_deg])
        tau=np.array([x['tau_ns'] for x in rows]); dup=np.array([x['dup'] for x in rows]); m=(tau<2)&~dup; m[i0]=True
        out.append((i,my_s(h[m].sum(0))[0]))
    return out
if __name__=='__main__':
    P=pd.read_csv('c_traj_paths.csv.gz'); ids=np.sort(P[P.dup&(P.tau_ns<2)].pos.unique()); print('positions with a duplicate at tau<2:',len(ids))
    res=[]
    with ProcessPoolExecutor(10) as ex:
        for o in ex.map(chunk,np.array_split(ids,40)): res+=o
    S=pd.read_csv('c_traj_s.csv').set_index('pos'); e=S.early2.copy(); 
    for i,v in res: e[i]=v
    rms=lambda v: float(np.sqrt(np.mean(np.square(v))))
    print('traj early2 with dups',rms(S.early2-S.direct),' early2 without dups',rms(e-S.direct),' resid vs nodup',rms(S.nodup-e),' resid vs full',rms(S.full-e))
    # present-but-outside check
    E=pd.read_csv('g_expected_traj.csv'); w=P[P.label.isin(['left','right'])].drop_duplicates(['pos','seq']); w=w.assign(obj=w.seq.str[1:]).merge(E[['pos','obj','margin']],on=['pos','obj'],how='left'); print('single wall reflections present:',len(w),' not expected by image-in-quad:',int(w.margin.isna().sum()))
    print(w[w.margin.isna()][['pos','seq','tau_ns','rho','rp_x','rp_y','rp_z']].to_string())
