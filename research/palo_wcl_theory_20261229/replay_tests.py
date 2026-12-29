from shared import *
import inspect
def engine(callback):
 def adapt(s):
  a='        if drop is not None: ok = ok & ~drop'
  assert s.count(a)==1
  return s.replace(a,a+'\n        if q: ok=hook(xi,k,x,y,psi,P,ok,h,nu,Sn)')
 src=inspect.getsource(sc.kernel).replace("s = p.read_text();","s = adapt(p.read_text());").replace("{'__name__': 'kern1s'}","{'__name__': 'kern1s','hook':hook}")
 ctx={**vars(sc),'hook':callback,'adapt':adapt}
 exec(compile(src,'instrumented','exec'),ctx)
 return ctx['kernel']()
def run(n):
 U,X,T,ids,t,k,u,v,p=splitlog(n)
 reference=pd.read_csv(root/'results/primary_seeds.csv'); reference=reference[reference.drive==n]
 g=U[0,0]+np.arange(1,int(U[-1,0]-U[0,0])+1)
 ii=np.searchsorted(U[:,0],g,'right')-1;gt=ref(T,g)[2]
 L=len(ids);NC=len(SEEDS);store=[];logs=[];preds=[];acc=[];curves={};counter=[0]
 seedrows=[];z7=[];rng=np.random.default_rng(20261229)
 def hook(i,ki,x,y,psi,P,ok,h,nu,S):
  j=counter[0];counter[0]+=1
  assert ids[j]==i
  if name in ['C','D','E','B']:
   store.append(np.stack([x-AX,y-AY,psi,P[0,0],P[0,2],P[2,2],nu,S,h[0],h[2],ok]))
   return ok
  if j%2==0:
   a=profile('E')
   eta=np.hypot(np.interp(x-AX,KNOT,a[1]),np.interp(x-AX,KNOT,a[2]))
   top=np.abs(h[2])>=np.sqrt(2)*eta
   pick=np.stack([np.ones(NC,bool),np.zeros(NC,bool),np.full(NC,rng.integers(0,2),bool),top[3*NC:]])
   pick=pick.reshape(-1);last[:]=pick
  else:pick=~last
  if j>=2*(L//2):pick[:]=False
  kept[:]+=ok&pick
  return ok&pick
 fn=engine(hook)
 def scoring(o):
  q,num=sc.grid_score(U,T,o['hist'],U[0,0],U[-1,0])
  assert not num['stale'] and not num['no_reference']
  return q
 for name in ['B','C','D','E']:
  store.clear();counter[0]=0
  o=fn(U,X,T,[conf(name)])
  r=scoring(o);rr=reference[reference.arm==name].sort_values('seed')
  for tag,field in [('head','heading_deg'),('xy','xy_cm')]:np.testing.assert_allclose(r[tag][0],rr[field],atol=1e-8,rtol=0)
  curves[name]=deg(wrap(o['hist'][ii,2,0,:]-gt[:,None]))**2
  xx,yy,pp,px,pc,pt,nu,S,hu,hp,ok=np.stack(store,axis=1)
  assert np.all(pt>0) and np.all(px*pt>=pc**2)
  if name=='B':continue
  obs=var(xx,yy)*c.SW_S
  np.testing.assert_allclose(S,hu**2*px+2*hu*hp*pc+hp**2*pt+obs,atol=1e-11,rtol=0)
  K=(pc*hu+pt*hp)/S*ok
  predicted=(pc*hu+pt*hp)*K
  before=deg(wrap(pp-ref(T,U[k,0])[2][:,None]))
  actual=before**2-deg(wrap(rad(before)+K*nu))**2
  adj=(hp+hu*pc/pt)**2/(obs+hu**2*(px-pc**2/pt))
  np.testing.assert_allclose(1/(pt-predicted)-1/pt,adj*ok,atol=1e-9,rtol=1e-7)
  pred=predicted*(180/np.pi)**2
  if name=='E':
   for r0 in (0,.05,.1,.2,.5):
    eta=hp**2/(var(xx,yy)+hu**2*r0**2)
    acc.append([n,r0,np.median(eta),np.mean(eta),np.median(var(xx,yy)/(var(xx,yy)+hu**2*r0**2))])
   for j in range(NC):
    preds.append([n,SEEDS[j],np.mean(pred[:,j]),np.mean(actual[:,j]),np.mean(actual[:,j]>0),rho(pred[:,j],actual[:,j]),np.mean(adj[:,j]),np.mean(hp[:,j]**2/obs[:,j])])
  epoch=np.mean(pred,axis=1);real=np.mean(actual,axis=1)
  for binid,ix in enumerate(np.array_split(np.argsort(epoch),5)):
   logs.append([n,name,binid+1,len(ix),epoch[ix].mean(),real[ix].mean(),np.mean(actual[ix]>0)])
  for seconds in (5,10,30,60):
   for j,ix in blocks(t,U[0,0],U[-1,0],seconds):
    sl=slice(j*seconds,(j+1)*seconds)
    pre=curves['B'][sl].mean(0)**.5;post=curves[name][sl].mean(0)**.5
    win.append([n,name,seconds,j,len(t[ix]),epoch[ix].sum(),real[ix].sum(),np.median(pre-post),np.median(pre),np.median(post),np.median((curves['B'][sl]-curves[name][sl]).mean(0))])
 name='selection';counter[0]=0;kept=np.zeros(4*NC,int);last=np.zeros(4*NC,bool)
 z=fn(U,X,T,[conf('E') for _ in range(4)]);s=scoring(z)
 assert (kept==L//2).all()
 for ix,key in enumerate(['odd','even','random','slope']):
  for j,seed in enumerate(SEEDS):seedrows.append([n,key,seed,kept[ix*NC+j],L,s['head'][ix,j],s['xy'][ix,j]])
 for angle in (0,22.5,45,67.5,90,112.5,135,157.5):
  Y=X.copy()
  delta=model(u,p,d=angle)[0]-model(u,p)[0]
  sim=X[ids,1]+delta
  Y[ids,1]=np.clip(sim,-1.,1.)
  opt=conf('E')
  opt['c']['prof']=np.vstack([rotate(a,angle) for a in np.split(opt['c']['prof'],2)])
  z=sc.RUN(U,Y,T,[opt]);r=scoring(z)
  if angle==0:np.testing.assert_allclose(r['head'][0],rr.heading_deg,atol=1e-8,rtol=0)
  for j,seed in enumerate(SEEDS):z7.append([n,angle,seed,np.mean(abs(sim)>1),r['head'][0,j],r['xy'][0,j]])
 print(n,'finished',flush=True)
 ans=[preds,logs,acc,win.copy(),seedrows,z7];win.clear()
 return ans
win=[]
if __name__=='__main__':
 results=parallel(run)
 for i,(name,cols) in enumerate([
 ('s6_gain_seeds','drive seed pred_deg2 realized_deg2 improve_fraction rho gain_efim knownJ'),
 ('s6_quintiles','drive model quintile n pred_deg2 realized_deg2 improve_fraction'),
 ('s3_position','drive sigma_m medianJ meanJ median_ratio'),
 ('s6_windows','drive model seconds block n predicted realized paired_gain_deg prior_deg posterior_deg delta_mse'),
 ('s7_select','drive policy seed accepted available head_deg xy_cm'),
 ('s7_mount','drive mount_deg seed clipped head_deg xy_cm')]):
  d=pd.DataFrame([v for o in results for v in o[i]],columns=cols.split())
  write(d,name)
  if name in ['s7_select','s7_mount']:
   col='policy' if i==4 else 'mount_deg'
   print(d.groupby(['drive',col]).median(numeric_only=True).groupby(col).mean())
