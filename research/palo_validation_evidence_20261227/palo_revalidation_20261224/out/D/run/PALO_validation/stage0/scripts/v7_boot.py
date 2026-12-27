import sys
from lib import *
SEED,NB=20261222,2000
d,G=load(); P_=profile(G['Hs_g'],d.dx,d.dy); deg=np.rad2deg(d.psi.to_numpy()); R=d.R.to_numpy(); ANG=CAND+[-65,137.5]; nA=len(ANG)
J=np.stack([(Wper(PG,deg+a)*P_).sum(1)**2/R for a in ANG],1); ix={r:np.flatnonzero(d.route==r) for r in ROUTES}; t=d.t.to_numpy()
for r in ROUTES:
    dt=np.diff(t[ix[r]]); print(r,'n',len(ix[r]),'median dt',np.median(dt),'gaps>1s',(dt>1).sum(),'max gap',dt.max(),'last 60s bin n',(t[ix[r]]//60==t[ix[r]][-1]//60).sum())
    x=J[ix[r]]; x=x-x.mean(0); ac=[(x[k:]*x[:-k]).sum(0)/(x**2).sum(0) for k in (33,100,200,400)]; print('  autocorr of J at 10,30,60,120 s, angle 0/-22.5/45:',np.round(np.array(ac)[:,[0,7,4]].T,2).tolist())
rng=np.random.default_rng(SEED)
def boot(L):
    n=max(2,int(round(L/.3))); out={k:np.empty((NB,nA)) for k in ROUTES+['P05','w60']}; 
    for b in range(NB):
        p5=[];w=[]
        for r in ROUTES:
            i=ix[r]; N=len(i); s=rng.integers(0,N,int(np.ceil(N/n))); k=((s[:,None]+np.arange(n)).ravel()[:N])%N; q=J[i[k]]; out[r][b]=q.mean(0)
            kth=.05*(N-1); lo=int(kth); pt=np.partition(q,(lo,lo+1),axis=0); p5.append(pt[lo]+(kth-lo)*(pt[lo+1]-pt[lo]))
            m=N//200; w.append(q[:m*200].reshape(m,200,nA).mean(1).min(0))
        out['P05'][b]=np.min(p5,0); out['w60'][b]=np.min(w,0)
    out['equal']=(out['Loop']+out['Zigzag']+out['B'])/3; return out
L=float(sys.argv[1]); o=boot(L); pt=metrics(J,d,roll=False); rows=[]
for k in o:
    if k=='w60' and L<60: continue
    for a in range(nA): lo,hi=np.percentile(o[k][:,a],[2.5,97.5]); rows.append(dict(block_s=L,metric=k,kind='level',a=ANG[a],b='',point=pt[k][a],lo=lo,hi=hi))
    for a in range(nA):
        for b in range(a+1,nA):
            z=o[k][:,a]-o[k][:,b]; lo,hi=np.percentile(z,[2.5,97.5]); rows.append(dict(block_s=L,metric=k,kind='diff',a=ANG[a],b=ANG[b],point=pt[k][a]-pt[k][b],lo=lo,hi=hi))
    best=np.bincount(o[k][:,:9].argmax(1),minlength=9)/NB
    for a in range(9): rows.append(dict(block_s=L,metric=k,kind='P(best of 9)',a=ANG[a],b='',point=best[a]))
for r in ROUTES: z=o[r][:,ANG.index(45)]/o[r][:,0]; rows.append(dict(block_s=L,metric=r,kind='ratio 45/0',a=45,b=0,point=pt[r][4]/pt[r][0],lo=np.percentile(z,2.5),hi=np.percentile(z,97.5)))
pd.DataFrame(rows).to_csv(OUT/f'v7_boot_{L:g}s.csv',index=False)
if L==15:
    ph=[metrics(J,d,roll=False,phase=p)['w60'] for p in range(60)]; ph=np.array(ph); z=pd.DataFrame(ph,columns=ANG); z.insert(0,'phase_s',range(60)); z.to_csv(OUT/'v7_phase.csv',index=False)
    print('60 s cut phase 0..59: share best of 9',dict(zip(CAND,np.bincount(ph[:,:9].argmax(1),minlength=9)/60))); print(z.drop(columns='phase_s').describe().loc[['min','50%','max']].round(3).to_string())
    print('share of phases where +25>-22.5',(ph[:,3]>ph[:,7]).mean(),' +22.5>-22.5',(ph[:,2]>ph[:,7]).mean())
    print('selection: RF transactions inside window vs finite s')
    for r,f in dict(Loop=A/'c6_snapshot/inputs/Loop.npz',Zigzag=A/'c6_snapshot/inputs/Zigzag.npz',B=A/'supplementary_inputs/B.npz').items():
        z=np.load(f); X=z['X']; w=z['win']; m=(X[:,0]>=w[0])&(X[:,0]<=w[1]); fs=np.isfinite(X[:,1]); rg=np.isfinite(X[:,2]); N=(m&fs).sum(); T=w[1]-w[0]; miss=m.sum()-N; exp=int(T/.3)
        print(r,dict(rows=int(m.sum()),finite_s=int(N),finite_range=int((m&rg).sum()),range_only=int((m&rg&~fs).sum()),slots_0p3s=exp,coverage=round(N/exp,4),lower_bound_factor_if_missing_J0=round(N/max(exp,N),4)))
print('done',L)
