"""Two secondary diagnostics: RF forward prediction and additive terms in E's scalar heading correction.
Only records the Kalman gain decomposition, never changes the update.
Reference positions and headings are used for scoring forward predictions only."""
from run_ae import *
import inspect
def instrument():
 # Keep the GitHub history recording code as is. Insert only a passive callback before updating the state.
 code=inspect.getsource(sc.kernel)
 assert code.count("s = p.read_text();")==1
 code=code.replace("s = p.read_text();","s = passive(p.read_text());")
 code=code.replace("{'__name__': 'kern1s'}","{'__name__': 'kern1s','record':record}")
 def passive(src):
  needle='        K = PH/Sn*ok'
  assert src.count(needle)==1
  return src.replace(needle,needle+'\n        if q: record(xi,h,P,Sn,nu,ok,K)')
 data=[]
 def record(xi,h,P,Sn,nu,ok,K):
  f=nu*ok/Sn
  direct=P[2,2]*h[2]*f
  via=P[2,0]*h[0]*f
  actual=K[2]*nu
  data.append((xi,direct,via,actual))
 ctx={**vars(sc),'record':record,'passive':passive}
 exec(compile(code,'passive_scorer','exec'),ctx)
 return ctx['kernel'](),data
def diagnostics(n):
 U,X,T=check_input(n)
 runner,log=instrument()
 o=runner(U,X,T,[conf('E')])
 v,ng=sc.grid_score(U,T,o['hist'],U[0,0],U[-1,0])
 with np.load(out/('base_'+n+'.npz'),allow_pickle=False) as z:
  np.testing.assert_array_equal(v['head'][0],z['z'][0,2])
  np.testing.assert_array_equal(v['xy'][0],z['z'][1,2])
 i,a,b,y=zip(*log)
 i=np.array(i)
 assert np.array_equal(i,np.where(np.isfinite(X[:,1])&(X[:,0]<=U[-1,0]))[0])
 a,b,y=map(np.rad2deg,(a,b,y))
 err=np.abs(a+b-y)
 assert np.max(err)<1e-10
 rows=[]
 for ix,seed in enumerate(SEEDS):
  f=lambda v:np.sqrt(np.mean(v[:,ix]**2))
  h=lambda v:np.mean(np.abs(v[:,ix]))
  rows.append([n,seed,len(i),f(a),f(b),f(y),h(a),h(b),h(y),np.mean(abs(a[:,ix])>abs(b[:,ix])),np.mean(a[:,ix]*b[:,ix]<0),err[:,ix].max()])
 t=X[i,0];r=np.searchsorted(T[:,0],t)
 valid=(t>=T[0,0])&(t<=T[-1,0])&(np.diff(T[:,0])[np.clip(r-1,0,len(T)-2)]<=.5)
 t=t[valid]; z=X[i[valid],1]
 u=np.interp(t,T[:,0],T[:,1])-c.kern.AX
 psi=np.interp(t,T[:,0],T[:,3])
 pf=[]
 for m in ['C','C0','D','Dplus','EglobalOffset','E']:
  co=np.stack([np.interp(u,x,a_) for a_ in prof[m]])
  pred=co[0]+co[1]*np.cos(2*psi)+co[2]*np.sin(2*psi)
  if m=='E':np.testing.assert_allclose(pred,c.C22['fit'].pred(u,psi),atol=1e-12,rtol=0)
  pf.append([n,m,len(t),len(i)-len(t),np.mean((u<x[0])|(u>x[-1])),np.sqrt(np.mean((z-pred)**2)),np.mean(z-pred),np.mean(abs(z-pred))])
 return rows,pf
if __name__=='__main__':
 with ProcessPoolExecutor(max_workers=int(os.environ.get('AE_WORKERS','4'))) as pool: y=list(pool.map(diagnostics,c.O))
 k=pd.DataFrame([z for rr,_ in y for z in rr],columns='drive seed updates direct_rms_deg via_position_rms_deg total_rms_deg direct_abs_deg via_position_abs_deg total_abs_deg direct_larger_fraction opposite_fraction identity_error_deg'.split())
 k.to_csv(out/'correction_by_seed.csv',index=False)
 m=k.groupby('drive').median(numeric_only=True).loc[c.O].drop(columns='seed')
 m.to_csv(out/'correction_by_drive.csv')
 print('median by drive',m.round(6).to_string())
 print('drive mean',m.mean(),'max check error',k.identity_error_deg.max())
 a=pd.DataFrame([z for _,rr in y for z in rr],columns='drive arm n excluded clamped_fraction rmse_s bias_s mae_s'.split())
 a.to_csv(out/'rf_prediction.csv',index=False)
 w=a.pivot(index='drive',columns='arm',values='rmse_s').loc[c.O]
 print(w.round(4).to_string(),w.mean(),a[a.arm=='E'].to_string())

