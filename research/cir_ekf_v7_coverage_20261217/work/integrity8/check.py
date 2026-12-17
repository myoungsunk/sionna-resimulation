"""Post hoc diagnostic using fixed posterior intervals; no filter rerun."""
from pathlib import Path
import numpy as np, pandas as pd, json,hashlib
from datetime import datetime
d=Path(__file__).resolve().parent;out=d.parents[1]/'outputs/CIR_integrity8'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
z=json.loads((d/'evidence.json').read_text(encoding='utf-8-sig'))
for f,h in z['hashes'].items():assert sha(out/f)==h
ds=pd.read_csv(out/'by_drive.csv').set_index(['run','method'])
ps=pd.read_csv(out/'per_seed.csv').set_index(['run','method','seed']).sort_index()
rows=[]
mx=0.
for run in z['configuration']['routes']:
 E=[];W=[]
 for method in ('C6_PRIMARY','SG000'):
  with np.load(d.parent/'coverage'/(run+'-main-1')/(method+'.npz')) as f:
   t=f['t'];e=f['e'];P=f['P3']
  if E:np.testing.assert_array_equal(t,prev)
  prev=t
  b=np.abs(np.rad2deg(e[:,:,2]));w=np.rad2deg(np.sqrt(P[:,:,2,2]))*1.96
  E.append(b);W.append(w)
  # Cross-check alternative definition of Winkler and longest interval code.
  y=np.rad2deg(e[:,:,2]); score=2*w-40*np.minimum(w-y,0)-40*np.minimum(w+y,0)
  r=ds.loc[(run,method)]
  assert abs(score.mean()-r.yaw_winkler_deg)<1e-9
  assert np.isclose((b<=w).mean()*100,r.yaw_cov95_pct)
  with np.load(d/(run+'-diag-2')/(method+'.npz')) as f:
   ang=f['yaw_ref']
  angle=np.exp(-1j*ang)[:,None];e_lat=((e[:,:,0]+1j*e[:,:,1])*angle).imag
  latvar=np.sin(ang[:,None])**2*P[:,:,0,0]+np.cos(ang[:,None])**2*P[:,:,1,1]-np.sin(2*ang[:,None])*P[:,:,0,1]
  assert np.isclose(np.median(np.mean(e_lat**2,0)**.5)*100,r.lat_rmse_cm)
  assert np.isclose((abs(e_lat)<=1.96*latvar**.5).mean()*100,r.lat_cov95_pct)
  u=e[:,:,0];v=e[:,:,1]
  Q=(u*u*P[:,:,1,1]+v*v*P[:,:,0,0]-2*u*v*P[:,:,0,1])/(P[:,:,0,0]*P[:,:,1,1]-P[:,:,0,1]**2)
  assert abs(Q.mean()-r.xy_nees)<1e-9
  for axis,bad in [('yaw',b>w),('xy',Q>-2*np.log(.05))]:
   duration=np.zeros_like(bad,float)
   dt=np.diff(t)
   for i,gap in enumerate(dt,1):
    if gap<=.45:
     duration[i]=np.where(bad[i]&bad[i-1],duration[i-1]+gap,0)
   orig=ps.loc[(run,method),axis+'_longest_s'].sort_index().values
   mx=max(mx,float(abs(orig-duration.max(0)).max()))
   assert mx<1e-8
 def apply(i,j):return 100*(E[i]<=W[j]).mean()
 a,b,c,f=apply(0,0),apply(1,0),apply(0,1),apply(1,1)
 cm=(b-a+f-c)/2;cw=(c-a+f-b)/2
 assert abs(f-a-cm-cw)<1e-9
 rows.append(dict(run=run,C6_pct=a,SG_error_C6_width_pct=b,C6_error_SG_width_pct=c,SG_pct=f,delta_pp=f-a,error_term_pp=cm,width_term_pp=cw))
df=pd.DataFrame(rows)
print(df.round(3).to_string(index=False))
print('macro',df.mean(numeric_only=True).round(4).to_dict(),'episode diff',mx)
df.to_csv(out/'yaw_crosscheck.csv',encoding='utf-8-sig',index=False)
(d/'extra.json').write_text(json.dumps(dict(created=str(datetime.now().astimezone()),kind='post hoc descriptive check only, symmetric 95% coverage decomposition swapping posterior widths at same seed/epoch, no attribution of causality',code=sha(Path(__file__)),output=sha(out/'yaw_crosscheck.csv'),longest_abs_max_diff=mx),indent=2))

