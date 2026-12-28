import sys,numpy as np,pandas as pd,pickle
sys.path.insert(0,'/home/user/work/cirq'); from rfb import probes
ROOT='/home/user/dl/r5/'
IDX=pd.read_csv(ROOT+'R5_station_sweep/INDEX.csv')
sha={}
for l in open(ROOT+'SHA256SUMS.txt'):
    h,p=l.split(None,1); sha[p.strip().lstrip('*').lstrip('./')]=h
P=pd.read_pickle('/home/user/work/cirq/pose_tab2.pkl')[['raw_sha256','station','dx_m','psi_deg','zone','s_PRIMARY','e_loso']]
M=pd.read_csv('/home/user/work/cirq/in/station_model_recal.csv'); M=M[M.calibration==M.calibration.iloc[0]][['station','dy']].drop_duplicates('station')
P=P.merge(M,on='station',how='left'); print(P.dy.isna().sum(),'missing dy')
want=dict(zip(P.raw_sha256,range(len(P))))
PRE,POST,NMAX=6,14,24
rng=np.random.default_rng(0)
Y=[];meta=[]
for _,r in IDX.iterrows():
    h=sha.get(r.path)
    if h not in want: continue
    L=[q for q in probes(ROOT+r.path)]
    for port,ct in (('A',1),('B',0)):
        Q=[q for q in L if q['ctrl']==ct and q['fp'] is not None]
        if len(Q)>NMAX: Q=[Q[i] for i in sorted(rng.choice(len(Q),NMAX,replace=False))]
        for q in Q:
            c=q['c']/q['rxpacc']; i0=int(np.floor(q['fp']))
            s2=np.mean(np.abs(c[max(i0-90,5):i0-20])**2)
            Y.append(c[i0-PRE:i0+POST+1]); meta.append(dict(pose=want[h],port=port,txn=q['txn'],fp=q['fp'],i0=i0,s2=s2,sat=q['sat'] or 0))
Y=np.array(Y); meta=pd.DataFrame(meta)
pickle.dump(dict(Y=Y,meta=meta,P=P,PRE=PRE,POST=POST),open('sweep_win.pkl','wb')); print(Y.shape, meta.pose.nunique(), meta.groupby('port').size().to_dict(), 'sat>0',(meta.sat>0).sum())
