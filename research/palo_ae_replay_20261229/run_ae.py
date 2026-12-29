"""Replay the original EKF once per profile. Only the post-calibration observation table changes between primary C, D, E.
The GitHub kernel reads the FIRST option's profile and variances for all arms within one call. Never batch different profiles in that call."""
from setup_ae import *
from concurrent.futures import ProcessPoolExecutor
import time
stations=np.arange(22)
models=['A','B','C','D','E','C0','Dpool','Cv','Dv','Dflat','Dplus','EglobalOffset']
vs0=c.C22['vs']
def profiles(V):
 # Group repeated visits, with the same within-station weights as E.
 keys=np.unique([v['st'] for v in V])
 coef=np.stack([np.mean([v['c'] for v in V if v['st']==i],axis=0) for i in keys])
 avg=np.array([np.mean([np.mean(v['sp']) for v in V if v['st']==i]) for i in keys])
 x=np.array([np.mean([v['dx'] for v in V if v['st']==i]) for i in keys])
 np.testing.assert_allclose(x,KNOT[keys],atol=1e-12,rtol=0)
 shared=coef.mean(axis=0)
 pooled=np.linalg.lstsq(np.vstack([v['B'] for v in V]),np.concatenate([v['sp'] for v in V]),rcond=None)[0]
 broad=lambda v:np.repeat(v[:,None],len(x),axis=1)
 only=lambda a:np.vstack([a,np.zeros((2,len(x)))])
 d=broad(shared)
 m={'C':only(avg),'C0':only(coef[:,0]),'D':d,'Dpool':broad(pooled),'Dplus':np.vstack([coef[:,0],d[1:]]),'EglobalOffset':np.vstack([d[0],coef[:,1:].T]),'E':coef.T}
 return x,m
def recal():
 # Same 22 station folds and packet floor as calibrate(...,fold='station') used for E.
 errs={k:[[] for _ in range(3)] for k in ['C','D','E']}
 for k in stations:
  # As in calib.calibrate, repeated visits of retained stations are distinct knots
  # in the residual fit only. D remains a physical-station balanced global fit.
  train=[v for v in c.M.v if v['st']!=k]
  _,models_here=profiles(train)
  ordered=sorted(train,key=lambda v:v['dx'])
  x=np.array([v['dx'] for v in ordered])
  ms={'C':np.vstack([np.array([v['sp'].mean() for v in ordered]),np.zeros((2,len(x)))]),
      'D':np.repeat(models_here['D'][:,0:1],len(x),axis=1),
      'E':np.stack([v['c'] for v in ordered],axis=1)}
  for v in c.M.v:
   if v['st']!=k:continue
   for name,groups in errs.items():
    cc=np.stack([np.interp(v['px'],x,a) for a in ms[name]],axis=1)
    pred=np.sum(v['B']*cc,axis=1)
    groups[v['zone']].append(v['sp']-pred)
 vs={name:np.array([np.mean(np.concatenate(a)**2)+c.C22['sig']**2 for a in es]) for name,es in errs.items()}
 np.testing.assert_allclose(vs['E'],vs0,rtol=0,atol=1e-12)
 return vs
x,prof=profiles(c.M.v)
np.testing.assert_allclose(prof['E'],c.C22['prof'][:3],atol=1e-12,rtol=0)
assert not prof['C'][1:].any() and not prof['C0'][1:].any() and not np.diff(prof['D'],axis=1).any()
vv=recal()
def conf(arm):
 base={'A':'E','B':'E','Cv':'C','Dv':'D','Dflat':'D'}.get(arm,arm)
 # Loose variants are secondary only. The primary experiment holds V_s exactly fixed.
 vs={'Cv':vv['C'],'Dv':vv['D'],'Dflat':np.full(3,np.mean(vs0))}.get(arm,vs0)
 v=prof[base]
 T=c.C22['prof'] if base=='E' else np.vstack([v,np.gradient(v,KNOT,axis=1)])
 alt={**c.C22,'prof':T,'vs':vs,'ks':c.SW_S,'kr':c.SW_R}
 return kernj.opt(alt,int(arm!='A'),int(arm not in ('A','B')),'exact')
def run_one(n):
 t=time.time();U,X,T=check_input(n)
 with np.load(out/('base_'+n+'.npz'),allow_pickle=False) as z:
  reference,initial=z['z'],z['initial']
 data=[];checks=[];last=None
 for arm in models:
  option=conf(arm)
  o=sc.RUN(U,X,T,[option])
  assert np.array_equal(o['hist'][0,:,0,:],initial)
  q,num=sc.grid_score(U,T,o['hist'],U[0,0],U[-1,0])
  assert num['no_reference']==num['stale']==0
  if last is not None:assert num==last
  last=num
  value=np.stack([q['head'],q['xy'],o['head'],o['xy'],o['rej'],o['rejr'],o['nis'],o['nees']])[:,0,:]
  assert np.isfinite(value).all()
  if arm in ['A','B','E']:
   given=reference[:,['A','B','E'].index(arm)]
   checks.append(dict(drive=n,arm=arm,max_abs_heading=float(abs(given[0]-value[0]).max()),max_abs_position=float(abs(given[1]-value[1]).max())))
   np.testing.assert_allclose(value,given,rtol=1e-10,atol=1e-10)
  # Structurally absent measurements do not have rejection fractions.
  if not option['use_r']:value[5]=np.nan
  if not option['use_s']:value[[4,6]]=np.nan
  for k,seed in enumerate(SEEDS):
   data.append([n,arm,seed,num['grid'],*initial[:,k],*value[:,k]])
 print(n,'verified',round(time.time()-t,1),'seconds',flush=True)
 return data,checks
if __name__=='__main__':
 original=pd.read_csv(out/'baseline.csv').set_index('drive').loc[c.O]
 assert original.grid.sum()==5545
 for label in ('DR','DR+range','DR+range+s'):
  col=label+' 1s';np.testing.assert_allclose(original[col],pd.read_csv(root/'score1s_eight_drives.csv').set_index('drive').loc[c.O,col],rtol=5.1e-6,atol=0)
 opts=[];params=[]
 for name in models:
  z=conf(name);g=z['c']
  opts.append([name,z['use_r'],z['use_s'],z['jac'],z['kr'],z['ks'],*g['vr'],*g['vs'],GATE,z['zupt'] is not None])
  if z['use_s']:
   for ix,u in enumerate(KNOT):params.append([name,ix,u,*g['prof'][:3,ix]])
 pd.DataFrame(opts,columns='arm range pol jacobian kr ks vr0 vr1 vr2 vs0 vs1 vs2 gate_nis zupt'.split()).to_csv(out/'settings.csv',index=False)
 pd.DataFrame(params,columns='arm id longitudinal_m c0 a b'.split()).to_csv(out/'observation_models.csv',index=False)
 with ProcessPoolExecutor(max_workers=int(os.environ.get('AE_WORKERS','4'))) as pool:
  results=list(pool.map(run_one,c.O))
 d=pd.DataFrame([r for v,_ in results for r in v],columns='drive arm seed grid init_x_m init_y_m init_yaw_rad heading_deg xy_cm rf_heading_deg rf_xy_cm rej_s rej_r nis_s nees3'.split())
 assert len(d)==len(c.O)*len(models)*20 and not d.duplicated(['drive','arm','seed']).any()
 d.to_csv(out/'all_seeds.csv',index=False)
 pd.DataFrame([r for _,v in results for r in v]).to_csv(out/'kernel_checks.csv',index=False)
 d[d.arm.isin(list('ABCDE'))].to_csv(out/'primary_seeds.csv',index=False)
 for m in ('heading_deg','xy_cm'):
  dd=d.pivot_table(index='drive',columns='arm',values=m,aggfunc='median').loc[c.O,models]
  dd.loc['MEAN']=dd.mean()
  print(m,dd.round(4).to_string())
 print('DONE')
