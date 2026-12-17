from pathlib import Path
import time,sys,os,json,hashlib,datetime
import numpy as np,pandas as pd
OUT=Path(__file__).resolve().parent; D=OUT.parent/'C6_distance_20261216'; W=D.parents[1]/'work'
code=W/'publish/research/cir_ekf_b_c2_20261215/stage/code'
meta=json.loads((D/'inputs.json').read_text())
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(p):
    assert meta['sha256'][str(p)]==h(p),p
    return p.read_text(encoding='utf8')
def cls(fname,start,end):
    t=get(code/fname); a=t.index(start);b=t.index(end,a)
    exec(t[a:b],globals())
mode,arm,route=sys.argv[1:4]
tStart=datetime.datetime.now().astimezone().isoformat()
case=sys.argv[4];assert case in ('sin','fixed','matched')
assert mode in ('x','horizontal') and arm in ('H1','H2')
stride=7 if len(sys.argv)>5 else 1
assert case=="matched" and (stride==1 or (arm=="H2" and mode=="horizontal"))
tag=f'{mode}_{arm}_{route}_s{stride}'
with np.load(D/'model.npz') as file:
    AXd,AYd,H=(float(file[v]) for v in ('AXd','AYd','H'))
    knots=file['knots']; rss=file['rss']; rrr=6.98*file['rrr_v4']
def zidx(d):return np.where(abs(d)<.8,0,np.where(abs(d)<2,1,2))
def wrap(a): return (a+np.pi)%(2*np.pi)-np.pi
SEEDS=list(range(10,30));GATE=10.83
cls('model.py','class Model:','def loso(')
cls('run_v3.py','class Model3(','def rrr3(')
cls('run_v4.py','class Model4(','def rrr4(')
M=Model4(pd.read_csv(D/'stations.csv',float_precision='round_trip'),'M4','elev')
pars=json.loads((OUT/'parameters.json').read_bytes())
checks=json.loads((D/'verification.json').read_bytes())['hashes']
for nm in ['stations.csv','model.npz',route+'.npz','replay.py']:
    assert h(D/nm)==checks[nm]
np.testing.assert_allclose(M.c,pars['b1'],atol=1.e-12)
np.testing.assert_allclose(rrr,6.98*np.array(pars['vr1_26']),atol=1.e-12)
mon=[]
class Even(Model4):
    def hr(self,x,y):
        dx=x-AXd;dy=y-AYd;rho2=dx*dx+dy*dy;L2=rho2+H*H;L=np.sqrt(L2)
        b0,b1=self.c; J=1/L+2*b1*H*H/(L2*L2)
        mon.append(np.column_stack((dx,dy,dx*J,dy*J)))
        return L+b0+b1*rho2/L2,dx*J,dy*J
def fresh():
    m=Even(pd.read_csv(D/'stations.csv',float_precision='round_trip'),'M4','elev')
    m.c=np.array(pars['b2'])
    return m
def expected(dx,dy):
    # Deliberately evaluated in angle coordinates, without the analytic derivative.
    rho=np.hypot(dx,dy)
    return np.hypot(H,rho)+pars['b2'][0]+pars['b2'][1]*np.sin(np.arctan2(rho,H))**2
def check(a):
    u,v,hx,hy=a.T;eps=1e-5
    ex=(expected(u+eps,v)-expected(u-eps,v))/(2*eps)
    ey=(expected(u,v+eps)-expected(u,v-eps))/(2*eps)
    err=np.maximum(np.abs(hx-ex),np.abs(hy-ey));j=int(np.argmax(err))
    assert np.isfinite(err).all() and err[j]<2e-8
    return dict(N=len(err),maxerr=float(err[j]),at=a[j].tolist(),min_radius=float(np.hypot(u,v).min()),nonfinite=0,tol=2.e-8,step=eps)
probe=fresh()
ux=np.array([0.,0.,1.e-6,.4,1.4,2.65,-5,.5,-.5])
uy=np.array([0.,1.,0.,0.,-.2,.1,2.,.4,-.4])
val,hx,hy=probe.hr(AXd+ux,AYd+uy)
assert hx[0]==hy[0]==0.
np.testing.assert_allclose(val,expected(ux,uy),atol=1.e-13,rtol=0)
static=check(np.vstack(mon));mon.clear()
if case!='sin':M=probe
if case=='matched':rrr=6.98*np.array(pars['vr2_26'])
with np.load(D/(route+'.npz')) as file:
    txn=file['txn']
    U=pd.DataFrame(file['U'],columns=['t','ds','wz'])
    X=pd.DataFrame(file['X'],columns=['t','s','range_direct_m'])
    Tr=pd.DataFrame(file['Tr'],columns=['t','x','y','yaw'])
    t0,t1=file['win']
ref=pd.read_csv(D.parent/'AWPL_C6_figures/data/B_paired_RMSE.csv').query('route==@route').sort_values('seed')
if stride>1:
    off=int(sys.argv[5]); assert 0<=off<stride
    tag+=f'_o{off}'
    X.loc[(txn//2)%stride!=off,['range_direct_m','s']]=np.nan
assert mode in ('x','horizontal','slant')
def radius(x,y):
    if mode=='x':return np.abs(x-AXd)
    horizontal=np.hypot(x-AXd,y-AYd)
    return horizontal if mode=='horizontal' else np.hypot(horizontal,H)
grid=knots if mode!='slant' else np.hypot(knots,H)
recording=False
record={'r':[],'s':[]}
def vt(x,y,v):
    value=np.interp(radius(x,y),grid,v)
    if recording:
        d0=np.abs(x-AXd);dh=np.hypot(x-AXd,y-AYd)
        d=dh if mode=='horizontal' else d0
        w0=np.clip((d-grid[0])/(grid[1]-grid[0]),0,1)
        w1=np.clip((d-grid[1])/(grid[2]-grid[1]),0,1)
        checkv=v[0]+(v[1]-v[0])*w0+(v[2]-v[1])*w1
        record['r' if v is rrr else 's'].append(np.column_stack([d0,dh,value,checkv,np.interp(d0,grid,v)]))
    return value
for v in [rss,rrr]:
    np.testing.assert_allclose(vt(AXd+knots,np.full_like(knots,AYd),v),v,rtol=0,atol=2e-16)
    assert float(vt(AXd,AYd,v))==v[0] and float(vt(AXd+4,AYd,v))==v[-1]
    if mode!='x': np.testing.assert_allclose(vt(AXd,AYd-knots,v),v,atol=2e-16,rtol=0)
mk=hashlib.sha256();pstate=hashlib.sha256();rseq=hashlib.sha256()
def observe(s,p,v,a):
    mk.update(a.tobytes())
    pstate.update(s.tobytes());pstate.update(p.tobytes())
    rseq.update(v.tobytes())
s=get(W/'abl/00_upstream_run_ekf5f_snapshot.txt')
def swap(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
swap('rss[zidx(xx-AXd)]*dyfac(yy-AYd,dyf)','vt(xx,yy,rss)')
swap('rrr[zidx(St[:,0]-AXd)]','vt(St[:,0],St[:,1],rrr)')
swap('nis[q]+=ni.tolist()', 'observe(St,P,Rv,ok); nis[q]+=ni.tolist()')
swap('tt=row.t; e=', 'tt=row.t; pstate.update(St.tobytes());pstate.update(P.tobytes()); e=')
swap('for k in range(1,len(u)):', 'for k in range(1,len(u)):')
swap('for o in out]),eh)','for o in out]),eh,exy,rej,nupd)')
exec(s,globals())
recording=True
t=time.time()
res,stats,tr,(ts,hd,xy,rej,nupd)=run_ekf5f(U,X,Tr,M,arm,t0,t1,rss,rrr,np.ones(3),kappa_s=8.76,kappa_r=1.0,zupt=False)
assert np.isfinite(hd).all() and np.isfinite(xy).all() and np.isfinite(res.nees3).all()
np.testing.assert_array_equal(ts,X.loc[X.t.between(t0,U.loc[U.t<=t1,'t'].max()),'t'])
np.testing.assert_array_equal(res.seed,ref.seed)
vals=res[['head_rmse','xy_rmse']].values*np.array([1,100])
diff=abs(vals-ref[[arm+'_deg',arm+'_cm']].values)
print(tag,'n',len(ts),'med',np.median(vals,axis=0),'seed10',vals[0],'expected',ref[[arm+'_deg',arm+'_cm']].values[0],'maxerr',diff.max(axis=0),'time',time.time()-t,flush=True)
oldtag=tag;tag=case+'_'+tag
out=OUT/'runs';out.mkdir(exist_ok=True)
j=dict(tag=tag,created=datetime.datetime.now().astimezone().isoformat(),script=h(Path(__file__)),argv=sys.argv,inputs={p:h(D/p) for p in ['model.npz','stations.csv',route+'.npz']},grid=grid.tolist(),kr=6.98,ks=8.76,rrr_inflated=rrr.tolist(),rss_inflated=(8.76*rss).tolist(),bias=M.c.tolist(),samples=len(ts),max_error_vs_ref=diff.max(axis=0).tolist(),median=np.median(vals,axis=0).tolist(),gates=mk.hexdigest(),states_P=pstate.hexdigest(),R=rseq.hexdigest(),rejected=rej,updates=nupd,start=t0,end=t1)
j.update(started=tStart,angular=case,calibration=h(OUT/'parameters.json'),fd_grid=static,fd_actual=check(np.vstack(mon)) if case!='sin' else None)
prior=OUT.parent/'C6_sin2_20261216'
locks=json.loads((prior/'manifest.json').read_bytes())['sha256']
j['distance_check']={}
for k,seq in record.items():
    assert len(seq)*20==nupd[k]
    if not seq: continue
    xo,dh,used,control,refx=np.vstack(seq).T
    assert np.all(dh>=xo-1.e-14) and np.max(np.abs(used-control))<1e-14
    assert np.all(used>=refx-1e-14)
    j['distance_check'][k]=dict(N=len(xo),max_interp_err=float(abs(used-control).max()),p50_delta_m=float(np.median(dh-xo)),p90_delta_m=float(np.percentile(dh-xo,90)),mean_change_pct=float(100*np.mean(used/refx-1)))
if stride==1:
    for ext in ['json','csv','npz']:
        p=Path('runs')/(tag+'.'+ext)
        assert h(prior/p)==locks[str(p)]
    priorj=json.loads((prior/'runs'/(tag+'.json')).read_bytes())
    for key in ['states_P','gates','R','updates','rejected','grid','bias','rrr_inflated','rss_inflated','samples']:assert j[key]==priorj[key],key
    with np.load(prior/'runs'/(tag+'.npz')) as zz:
        for k,a in [('t',ts),('h',hd),('p',xy*100)]: np.testing.assert_array_equal(zz[k],a)
    j['baseline_check']='exact equality at saved checkpoints and all error samples'
if stride>1:oldtag=f'x_{arm}_{route}_s7_o{off}'
for ext in ['json','csv','npz']:
    rk=Path('runs')/(oldtag+'.'+ext); assert h(D/rk)==checks[str(rk)]
ref_run=json.loads((D/'runs'/(oldtag+'.json')).read_bytes())
with np.load(D/'runs'/(oldtag+'.npz')) as ff:
    np.testing.assert_array_equal(ff['t'],ts)
    if case=='sin':
        for key in ['states_P','gates','R','rejected','updates','samples']:assert j[key]==ref_run[key],key
        np.testing.assert_array_equal(ff['h'],hd);np.testing.assert_array_equal(ff['p'],xy*100)
        j['reproduced_base']=True
if case=='sin' and mode=='x' and stride==1 and diff.max()>5.1e-7:
    (out/('failed_'+tag+'_'+str(time.time_ns())+'.json')).write_text(json.dumps(j,indent=2))
    raise ValueError('Reference mismatch')
res.to_csv(out/(tag+'.csv'),index=False)
np.savez_compressed(out/(tag+'.npz'),t=ts,h=hd,p=xy*100)
(out/(tag+'.json')).write_text(json.dumps(j,indent=2))