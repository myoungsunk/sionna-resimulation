import pandas as pd,numpy as np
d=pd.read_csv('/tmp/pts.csv');d=d[d.s_PRIMARY.notna()]
dx=d.dx_m.values;p=np.radians(d.psi_deg.values);s=d.s_PRIMARY.values
u=np.sort(d.groupby('station').dx_m.first().values);g=[[u[0]]]
for v in u[1:]:
    (g[-1].append(v) if v-g[-1][-1]<.05 else g.append([v]))
C=np.array([np.mean(q) for q in g]);sid=np.argmin(abs(dx[:,None]-C),1);N=len(C);nad=np.argmin(abs(C));print(N,C.round(2),nad)
H={'2psi(3)':[2],'+4psi(5)':[2,4],'+1psi(5)':[2,1],'+1,4(7)':[1,2,4],'+1-6(13)':[1,2,3,4,5,6]}
def B(p,h): return np.column_stack([np.ones_like(p)]+[f(k*p) for k in h for f in(np.cos,np.sin)])
rm=lambda e:np.sqrt(np.mean(e**2))
def interp(tr,h,te):
    co=np.array([np.linalg.lstsq(B(p[sid==i],h),s[sid==i],rcond=None)[0] for i in tr]);x=C[tr]
    c=np.array([np.interp(dx[te],x,co[:,j]) for j in range(co.shape[1])]).T
    return rm(s[te]-(B(p[te],h)*c).sum(1))
def spat(x): 
    l=np.sqrt(x*x+1.568**2);return x/l,(x/l)**2
def pooled(tr,te,kind,h=[2]):
    def X(m):
        b=B(p[m],h);w,q=spat(dx[m])
        if kind=='const':return b
        if kind=='sin2':return np.c_[b,b*q[:,None]]
        if kind=='lin+sin2':return np.c_[b,b*w[:,None],b*q[:,None]]
    m=np.isin(sid,tr);return rm(s[te]-X(te)@np.linalg.lstsq(X(m),s[m],rcond=None)[0])
print('in-sample per station',{k:round(np.sqrt(np.mean(np.concatenate([(s[sid==i]-B(p[sid==i],h)@np.linalg.lstsq(B(p[sid==i],h),s[sid==i],rcond=None)[0])**2 for i in range(N)]))),3) for k,h in H.items()})
rng=np.random.default_rng(0)
def subs(k):
    if k==22:return [np.array([j for j in range(N) if j!=i]) for i in range(N)]
    if k==1:return[np.array([nad])]
    o=[i for i in range(N) if i!=nad];return [np.sort(np.r_[nad,rng.choice(o,k-1,replace=False)]) for _ in range(300)]
for k in(22,7,3,1):
    S=subs(k);out={}
    for nm,f in [(a,lambda tr,te,h=h:interp(tr,h,te)) for a,h in H.items()]+[('pool '+q,lambda tr,te,q=q:pooled(tr,te,q)) for q in('const','sin2','lin+sin2')]:
        if (k==1 and nm in('pool sin2','pool lin+sin2')):continue
        if k==3 and nm=='pool lin+sin2':pass
        r=[f(tr,~np.isin(sid,tr)) for tr in S];out[nm]=tuple(np.percentile(r,[50,10,90]).round(3))
    if k==22: # pooled squares
        print('LOSO medians per station; ',end='')
    print(k);[print('   ',a,b) for a,b in out.items()]
# spread designs: nadir + ends
for tr in([0,nad,N-1],[3,nad,N-4],[5,nad,N-6]):
    tr=np.array(tr);te=~np.isin(sid,tr);print(C[tr].round(2),{**{a:round(interp(tr,h,te),3) for a,h in H.items()},**{q:round(pooled(tr,te,q),3) for q in('const','sin2','lin+sin2')}})
