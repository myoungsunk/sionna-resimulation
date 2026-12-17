"""Direct matrix reconstruction cross-check independent of scalar threshold rescaling."""
from metrics import *
def check():
 audit=load(here/'checked.json')
 for f,info in audit['tables'].items():assert sha(target/f)==info['sha256']
 _,_,_,paths=prepare()
 D=csv(target/'by_drive.csv').set_index(['run','axis'])
 S=csv(target/'summary.csv').set_index(['cohort','axis'])
 R=csv(target/'accuracy.csv')
 done=0;maxerr=0.
 for r in R.run:
  E={};C={}
  for i in [0,6]:
   with np.load(paths[r,i]) as f:E[i]=f['e'];C[i]=f['P3']
  for d,k in enumerate(axes,1):
   sl=cols(d)
   raw={i:C[i][...,sl,sl] for i in [0,6]}
   rsize={i:np.exp(np.linalg.slogdet(raw[i])[1]/d) for i in [0,6]}
   hh={}
   for a,b in pairs:
    mix=raw[b]/rsize[b][...,None,None]*rsize[a][...,None,None]
    np.testing.assert_allclose(np.linalg.det(mix),np.linalg.det(raw[a]),rtol=1e-10,atol=1e-18)
    for i in ids:
     u=E[i][...,sl]
     z=np.sum(u*np.linalg.solve(mix,u[...,None])[...,0],-1)
     hh[i,a,b]=100*np.count_nonzero(z<=threshold(d,95))/z.size
     done+=1
   vals={k:[] for k in ('error_pp','size_pp','shape_pp')}
   # Two choices of substituting errors first/last, then two orders for scale and shape.
   for perm in [(0,1,2),(0,2,1),(1,2,0),(2,1,0)]:
    index=[0,0,0]
    for key in perm:
     before=hh[tuple(index)]
     index[key]=6
     vals[list(vals)[key]].append(hh[tuple(index)]-before)
   for col,v in vals.items():maxerr=max(maxerr,abs(np.mean(v)-D.loc[(r,k),col]))
 assert maxerr<1e-9 and done==192
 for k in axes:
  ss=D.xs(k,level=1)
  for m in ['e0_P0_pct','e0_P6_pct','e6_P0_pct','e6_P6_pct','size_pp','shape_pp','error_pp','total_pp']:
   assert abs(ss[m].mean()-S.loc[('All8',k),m])<1e-10
 print('192/192 explicit recomputed cells, max discrepancy pp',maxerr)
 summary=csv(target/'summary.csv')
 print(summary.iloc[:9][['cohort','axis','total_pp','error_P0_pp','error_P6_pp','error_pp','cov_pp','size_pp','shape_pp']].round(4).to_string(index=False))
 note=D.xs('yaw',level=1).drop('B').error_pp.mean()
 a=csv(target/'accuracy_summary.csv').iloc[0]
 print('yaw error delta without B',note,'rmse changes',100*(1-a.yaw_rmse_C6_deg/a.yaw_rmse_C0_deg),100*(1-a.xy_rmse_C6_cm/a.xy_rmse_C0_cm))
 dump(here/'verification.json',dict(checked=now(),explicit_hits=done,maximum_discrepancy_pp=maxerr,code=sha(Path(__file__)),post_hoc_leave_B_out=note))
if __name__=='__main__': check()
