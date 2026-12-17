"""Paired offline comparison, no EKF updates executed here."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,hashlib,sys,uuid,itertools
import numpy as np,pandas as pd,scipy
from scipy.stats import chi2,norm
here=Path(__file__).resolve().parent; w=here.parent
root=w.parent; cov=w/'coverage'; old=root/'outputs/CIR_coverage95'; target=root/'outputs/CIR_C0_C6'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(timezone(timedelta(hours=9))).isoformat()
def csv(p):return pd.read_csv(p,encoding='utf-8-sig',float_precision='round_trip')
def dump(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
levels=[50,68.27,80,90,95,99]; ids=[0,6]; pairs=list(itertools.product(ids,repeat=2))
axes=['yaw','xy','pose']
def cols(dim):
 return slice(2,3) if dim==1 else slice(0,dim)
def threshold(d,p):
 if d==1:return 1.96**2 if p==95 else norm.ppf(.5+p/200.)**2
 return chi2.ppf(p/100.,d)
def compute_q(e,P):
 # For leading pose submatrices use nested Cholesky solves; yaw marginal uses P33.
 L={i:np.linalg.cholesky(P[i]) for i in ids}
 y={(i,j):np.linalg.solve(L[j],e[i][...,None])[...,0] for i,j in pairs}
 v={}; q={};mx=0.
 for d in (1,2,3):
  s=cols(d)
  for j in ids:
   v[d,j]=np.sqrt(np.linalg.det(P[j][...,s,s]))
   assert (v[d,j]>0).all()
   inv=np.linalg.inv(P[j][...,s,s])
   for i in ids:
    val=e[i][...,2]**2/P[j][...,2,2] if d==1 else np.sum(y[i,j][...,:d]**2,axis=-1)
    alt=np.einsum('...i,...ij,...j->...',e[i][...,s],inv,e[i][...,s])
    np.testing.assert_allclose(val,alt,rtol=1e-9,atol=1e-9)
    np.testing.assert_array_equal(val<=threshold(d,95),alt<=threshold(d,95))
    mx=max(mx,float(abs(alt-val).max()))
    q[d,i,j]=val
 return q,v,mx
def parts(q,v,d,p,agg):
 # H[i,a,b] uses e_i and shape b scaled to the volume of covariance a.
 H={}
 gate=threshold(d,p)
 for i,a,b in itertools.product(ids,repeat=3):
  fact=(v[d,a]/v[d,b])**(2./d) if a!=b else 1.
  H[i,a,b]=100*agg(q[d,i,b]<=gate*fact)
 aa,ab,ba,bb=[H[i,j,j] for i,j in pairs]
 err=((ba-aa)+(bb-ab))*.5
 fixederr=((ab-aa)+(bb-ba))*.5
 size=sum(H[i,6,b]-H[i,0,b] for i,b in pairs)/4.
 shape=sum(H[i,a,6]-H[i,a,0] for i,a in pairs)/4.
 np.testing.assert_allclose(err+fixederr,bb-aa,rtol=0,atol=1e-10)
 np.testing.assert_allclose(size+shape,fixederr,rtol=0,atol=1e-10)
 if d==1:np.testing.assert_allclose(shape,0.,atol=1e-10)
 return dict(e0_P0_pct=aa,e6_P0_pct=ba,e0_P6_pct=ab,e6_P6_pct=bb,total_pp=bb-aa,
             error_P0_pp=ba-aa,error_P6_pp=bb-ab,cov_e0_pp=ab-aa,cov_e6_pp=bb-ba,
             error_pp=err,cov_pp=fixederr,size_pp=size,shape_pp=shape,interaction_pp=(bb-ab)-(ba-aa))
def tests():
 assert abs(threshold(2,95)+2*np.log(.05))<1e-12
 # Known limiting cases. Same errors with double radius, yaw at 1.96 and 2.5 sigma.
 e={i:np.array([[[2.,0.,1.96]],[[0.,1.,2.5]]]) for i in ids}
 P={i:np.broadcast_to(np.eye(3)*(4 if i else 1),(2,1,3,3)) for i in ids}
 q,v,_=compute_q(e,P)
 a=parts(q,v,1,95,np.mean)
 for k,val in dict(e0_P0_pct=50.,e6_P6_pct=100.,error_pp=0.,size_pp=50.,shape_pp=0.).items():assert a[k]==val
 # Equal area with a rotated ellipse, same errors.
 P={0:np.diag([.25,4,1]),6:np.diag([4,.25,1])}
 q,v,_=compute_q({i:np.array([2.,0.,0.]) for i in ids},P)
 a=parts(q,v,2,95,np.mean);assert a['size_pp']==0 and a['shape_pp']==100.
def prepare():
 checks=load(old/'checks.json');lock=load(cov/'lock.json')
 assert checks['contract']==lock and len(lock['routes'])==8
 assert lock['configs'][0]==[26,False,1] and lock['configs'][6]==[22,True,6.98]
 assert np.allclose([1.96,threshold(2,95),threshold(3,95)],lock['cutoffs'])
 inputs={};paths={}
 def check(f,h):
  assert sha(f)==h,f
  inputs[str(f.relative_to(root))]=h
 for name,h in checks['results'].items():check(old/name,h)
 for name in ['coverage_run.py']:check(cov/name,lock['code'])
 for r in lock['routes']:
  path=cov/(r+'-main-1')
  rec=checks['verified'][path.name];assert rec['exit_code']==0
  for i in ids:
   f=path/('C%d_PRIMARY.npz'%i)
   check(f,rec['sha256'][f.name]);paths[r,i]=f
 for f in (old/'checks.json',cov/'lock.json',here/'contract.md'):inputs[str(f.relative_to(root))]=sha(f)
 return lock,checks,inputs,paths
def package():
 start=now();tests()
 lock,checks,inputs,paths=prepare()
 runs=lock['routes']
 ref=csv(old/'per_seed.csv').query("method in ('C0_PRIMARY','C6_PRIMARY')").set_index(['run','method','seed']).sort_index()
 baseline=csv(old/'by_drive.csv').set_index(['run','method'])
 assert len(ref)==320 and ref.index.is_unique
 audit=dict(question='CIR-C0-C6-FIXP-20261217',role='IMPLEMENTER, self-check',run=str(uuid.uuid4()),start=start,cmd=sys.argv,
            software=[sys.version,np.__version__,pd.__version__,scipy.__version__],source={k:lock[k] for k in ('upstream','governance','repo','branch','run','r30_raw_commit','cir_commit')},inputs=inputs,code=sha(Path(__file__)),hits_checks=0,errors={},timeline_checks=0)
 def same(name,x,y):
  delta=float(np.abs(np.asarray(x)-np.asarray(y)).max())
  assert delta<1.e-8,(name,delta)
  audit['errors'][name]=max(audit['errors'].get(name,0),delta)
 detailed=[];byseed=[];drives=[];physical=[]
 for r in runs:
  cohort='R13' if r in ['B','C2'] else 'R30'
  t={};e={};P={};name=dict(cohort=cohort,run=r);raw=dict(name)
  for i in ids:
   with np.load(paths[r,i],allow_pickle=False) as z:
    t[i]=z['t'];e[i]=z['e'];P[i]=z['P3']
   n=len(t[i])
   assert e[i].shape==(n,20,3) and P[i].shape==(n,20,3,3)
   assert all(np.isfinite(a).all() for a in (t[i],e[i],P[i]))
   assert (np.diff(t[i])>0).all() and np.abs(e[i][...,2]).max()<=np.pi+1.e-10
   assert hashlib.sha256(t[i].tobytes()).hexdigest()==checks['verified'][r+'-main-1']['timeline']
   same('P_asymmetry',P[i],P[i].swapaxes(-1,-2))
  np.testing.assert_array_equal(t[0],t[6]);audit['timeline_checks']+=1
  q,v,mx=compute_q(e,P);audit['errors']['q_vs_inverse']=max(audit['errors'].get('q_vs_inverse',0),mx)
  for i in ids:
   m='C%d_PRIMARY'%i
   z=ref.loc[(r,m)];assert z.index.tolist()==list(range(10,30)) and (z.n==n).all()
   assert z.arm.eq('H2').all() and z.kappa_r.eq(1. if not i else 6.98).all() and z.kappa_s.eq(7.309).all()
   assert z.stations.eq(26 if not i else 22).all() and z.continuous_R.eq(bool(i)).all()
   yy=np.rad2deg(e[i][...,2]);dist=np.linalg.norm(e[i][...,:2],axis=2)*100
   for k,val in [('head_rmse_deg',np.mean(yy**2,0)**.5),('xy_rmse_cm',np.mean(dist**2,0)**.5),
     ('yaw_halfwidth_mean_deg',np.rad2deg(v[1,i]).mean(0)*1.96),('xy_area_mean_m2',np.pi*threshold(2,95)*v[2,i].mean(0)),('nees3',q[3,i,i].mean(0))]:
    same(k,val,z[k])
   raw.update({f'yaw_rmse_C{i}_deg':np.median(np.mean(yy**2,0)**.5),f'xy_rmse_C{i}_cm':np.median(np.mean(dist**2,0)**.5)})
  physical.append(raw)
  for d,axis in enumerate(axes,1):
   keys=dict(name,axis=axis)
   a=parts(q,v,d,95,lambda y:y.mean(0))
   frame=pd.DataFrame(a).assign(**keys,seed=np.arange(10,30),n_epochs=n)
   for i,j in pairs:
    frame[f'hits_e{i}_P{j}']=(q[d,i,j]<=threshold(d,95)).sum(0)
    frame[f'nees_e{i}_P{j}']=q[d,i,j].mean(0)
    if i==j:
     m=f'C{i}_PRIMARY'
     np.testing.assert_array_equal(frame[f'hits_e{i}_P{j}'],ref.loc[(r,m)][axis+'_hits'])
     same('native_'+axis+'_pct',np.mean(a[f'e{i}_P{j}_pct']),baseline.loc[(r,m)][axis+'_pct'])
     audit['hits_checks']+=20
   byseed.append(frame)
   for p in levels:
    row=parts(q,v,d,p,np.mean)
    detailed.append(dict(keys,nominal_pct=p,**row))
    if p==95:
     for col in a:same('byseed_vs_direct',a[col].mean(),row[col])
     scale={1:2*1.96*180/np.pi,2:np.pi*threshold(2,95),3:4*np.pi/3*threshold(3,95)**1.5}[d]
     row.update(mean_size_C0=v[d,0].mean()*scale,mean_size_C6=v[d,6].mean()*scale,
        larger_fraction_pct=100*(v[d,6]>v[d,0]).mean())
     for i,j in pairs:row[f'nees_e{i}_P{j}']=q[d,i,j].mean()
     drives.append(dict(keys,epochs=n,**row))
  print(r,n,'checked')
 D=pd.DataFrame(drives);S=pd.concat(byseed,ignore_index=True);T=pd.DataFrame(detailed);R=pd.DataFrame(physical)
 assert D.epochs.sum()==16710*3
 sums=[];acc=[]
 for label,group in [('All8',runs),('R13',runs[:2]),('R30',runs[2:]),('All8_epoch_weighted',runs)]:
  rr=R[R.run.isin(group)]
  for axis in axes:
   sub=D[(D.axis==axis)&D.run.isin(group)]
   ww=sub.epochs.to_numpy() if label.endswith('weighted') else np.ones(len(sub))
   mean={k:np.average(sub[k],weights=ww) for k in sub.columns[4:]}
   mean['size_increase_pct']=100*(mean['mean_size_C6']/mean['mean_size_C0']-1)
   for k in ('error','cov','size','shape'):
    mean[k+'_share_pct']=100*mean[k+'_pp']/mean['total_pp']
   for k in ('error_P0_pp','error_P6_pp','error_pp','cov_pp','total_pp'):
    mean['positive_'+k]=int((sub[k]>0).sum())
   sums.append(dict(cohort=label,axis=axis,n_runs=len(sub),epochs=int(sub.epochs.sum()),**mean))
  acc.append(dict(cohort=label,**{k:np.average(rr[k],weights=ww) for k in rr.columns[2:]}))
 A=pd.DataFrame(sums);acc=pd.DataFrame(acc)
 methods=csv(old/'summary.csv').set_index(['cohort','method'])
 for row in A.itertuples():
  if row.cohort=='All8_epoch_weighted':continue
  for i in ids:same('macro',getattr(row,f'e{i}_P{i}_pct'),methods.loc[(row.cohort,f'C{i}_PRIMARY')][row.axis+'_macro_pct'])
 assert audit['hits_checks']==960
 tables={'summary':(A,12,['cohort','axis']),'by_drive':(D,24,['run','axis']),'per_seed':(S,480,['run','seed','axis']),'nominal_levels':(T,144,['run','axis','nominal_pct']),'accuracy':(R,8,['run']),'accuracy_summary':(acc,4,['cohort'])}
 target.mkdir(exist_ok=True)
 audit['tables']={}
 for f,(df,count,keys) in tables.items():
  assert len(df)==count and not df.duplicated(keys).any()
  assert np.isfinite(df.select_dtypes('number')).all().all() and not df.isna().any().any()
  if 'total_pp' in df:
   same('reconstruction',df.error_pp+df.size_pp+df.shape_pp,df.total_pp)
   same('covariance',df.cov_pp,df.size_pp+df.shape_pp)
  file=target/(f+'.csv');df.to_csv(file,index=False,encoding='utf-8-sig')
  audit['tables'][file.name]=dict(rows=len(df),sha256=sha(file))
 audit.update(completed=now(),n_times=16710,seed_times_each=334200,seeds=list(range(10,30)),checks='PASS',scope='Archived reference-relative paired posterior comparisons only; no retuning or inference on safety or independent trials.')
 dump(here/'checked.json',audit)
 print(audit['errors']);print(A[['cohort','axis','e0_P0_pct','e6_P0_pct','e0_P6_pct','e6_P6_pct','total_pp','error_pp','cov_pp','size_pp','shape_pp','error_share_pct','size_increase_pct']].round(3).to_string(index=False))
if __name__=='__main__':package()
