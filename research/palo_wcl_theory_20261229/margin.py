"""PALO retrospective: sign of the contrast residual energy margin, fixed single rotation per segment.
Run with the extracted A-E replay directory as first argument. Evaluation only. No EKF updates.
"""
import numpy as np, pandas as pd, json,sys
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else '.')
out=Path(sys.argv[2] if len(sys.argv)>2 else 'margin_results')
out.mkdir(parents=True,exist_ok=True)
a=json.loads((root/'c6/coefficients.json').read_text('utf8'))['geometry']['drive_anchor_m']
p=pd.read_csv(root/'results/observation_models.csv')
def h(mm,u,psi):
 w=p[p.arm==mm]
 co=[np.interp(u,w.longitudinal_m,w[k]) for k in ['c0','a','b']]
 return co[0]+co[1]*np.cos(2*psi)+co[2]*np.sin(2*psi)
rows=[]
base=pd.read_csv(root/'results/rf_prediction.csv').set_index(['drive','arm'])
for n in ['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']:
 path={'Loop':'inputs_r30/b_loop3_rf.npz','Zigzag':'c6/inputs/Zigzag.npz','B':'inputs_r30/B_box.npz'}.get(n,'inputs_r30/'+n+'_rf.npz')
 z=np.load(root/path,allow_pickle=False);U,X,T=z['U'],z['X'],z['Tr']
 t0,t1=max(X[0,0],T[0,0])-.5,min(X[-1,0],T[-1,0]);U=U[(U[:,0]>=t0)&(U[:,0]<=t1)];X=X[(X[:,0]>=t0)&(X[:,0]<=U[-1,0])&np.isfinite(X[:,1])]
 t=X[:,0]; s=X[:,1]
 assert np.all(t>=T[0,0]) and np.all(t<=T[-1,0]) and np.all(np.diff(T[:,0])[np.clip(np.searchsorted(T[:,0],t)-1,0,len(T)-2)]<=.5)
 u,v,psi=[np.interp(t,T[:,0],T[:,i]) for i in [1,2,3]];u-=a[0];v-=a[1]
 for arm in ['C','D','E']:
  pred=h(arm,u,psi);err=s-pred
  assert abs(np.sqrt(np.mean(err**2))-base.loc[(n,arm),'rmse_s'])<1e-10
  assert len(s)==base.loc[(n,arm),'n']
  for mode in ['yaw','joint']:
   for deg in [3,5,10,20,180]:
    r=np.deg2rad(deg)*np.array([-1.,1.])[:,None]
    altu=u*np.cos(r)-v*np.sin(r) if mode=='joint' else np.broadcast_to(u,(2,len(t)))
    alt=h(arm,altu,psi+r)
    delta=alt-pred
    score=(s-alt)**2-err**2
    np.testing.assert_allclose(score,delta**2-2*delta*err,rtol=0,atol=1e-12)
    for duration in [0,1,5,10,30,60]:
     if duration==0:
      vals=score;N=len(t)
     else:
      count=int((U[-1,0]-U[0,0])//duration)
      ids=np.floor((t-U[0,0])/duration).astype(int); ok=(ids>=0)&(ids<count);N=ok.sum()
      cnt=np.bincount(ids[ok],minlength=count)
      vals=np.stack([np.bincount(ids[ok],weights=s0[ok],minlength=count) for s0 in score])[:,cnt>0]/cnt[cnt>0]
     hit=(vals>1e-10)+0.5*(abs(vals)<=1e-10)
     rows.append(dict(drive=n,arm=arm,mode=mode,deg=deg,seconds=duration,n_blocks=vals.shape[1],n_packets=N,reference_preferred=hit.mean(),negative_candidate=hit[0].mean(),positive_candidate=hit[1].mean(),tie=(abs(vals)<=1e-10).mean(),both_strict=np.min(vals,axis=0).__gt__(1e-10).mean(),mean_margin=vals.mean(),median_margin=np.median(vals)))
d=pd.DataFrame(rows)
d.to_csv(out/'per_drive.csv',index=False)
sel=d.groupby(['mode','deg','seconds','arm'])['reference_preferred'].mean().unstack()
sel.to_csv(out/'macro_average.csv')
assert d.query("mode=='yaw' and deg==180").tie.min()==1
assert d.query("mode=='yaw' and arm=='C'").tie.min()==1
assert d.query("mode=='joint' and arm=='E' and deg==10 and seconds==0").n_packets.sum()==18071
print((sel*100).round(2).to_string())
print((d.query("mode=='joint' and deg==10 and arm!='C'").pivot(index='drive',columns=['arm','seconds'],values='reference_preferred')*100).round(1).to_string())

