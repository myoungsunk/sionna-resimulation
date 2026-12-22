import numpy as np, pandas as pd
RUNS=('B','C2','A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18')
rng=np.random.default_rng(7)
rows=[]
for r in RUNS:
    z=np.load(f'P8/runs/main/2.3/{r}__P1.npz')
    n=min(len(z['es']),len(z['u_e0']))
    e0=np.degrees(z['u_e0'][:n].astype(float)); e1=np.degrees(z['u_e1'][:n].astype(float))
    a=z['u_a'][:n].astype(float); sig=np.degrees(np.sqrt(z['u_P0'][:n].astype(float)))
    ts=z['ts'][:n]; es=z['es'][:n]; x=z['gt_s'][:n,0]-3.31090634
    okrow=np.isfinite(z['u_e0'][:n,0])
    t0=ts[okrow][0]
    for s in range(e0.shape[1]):
        ok=np.isfinite(e0[:,s])&okrow   # audit: also check per-seed finiteness
        rows.append(pd.DataFrame(dict(run=r,seed=s,t=(ts-t0)[ok],blk=((ts-t0)//30).astype(int)[ok],es=es[ok],a=a[ok,s],sig=sig[ok,s],dE=e1[ok,s]**2-e0[ok,s]**2,dx=x[ok],
            nanrow=(~np.isfinite(e0[:,s]))[ok])))
    print(r,'n rows',n,'okrow',okrow.sum(),'per-seed nan beyond okrow',int((~np.isfinite(e0[okrow])).sum()), 'len es/u_e0',len(z['es']),len(z['u_e0']))
U=pd.concat(rows,ignore_index=True)
U['hi']=U.a.abs()>=1; U['big']=U.es.abs()>=.2
print('total',len(U),'sig>=5:',(U.sig>=5).sum(),'sig max',U.sig.max(), 'sig nan',U.sig.isna().sum())
print(U.groupby('run').sig.describe().round(2))
def boot(y,two=False,NB=4000):
    g=y.groupby(['run','blk']).dE.agg(['sum','size']).reset_index()
    pt=g['sum'].sum()/g['size'].sum()
    if not two:
        G=g[['sum','size']].to_numpy(float); i=rng.integers(0,len(G),(NB,len(G))); v=G[i].sum(1); q=np.quantile(v[:,0]/v[:,1],[.025,.975])
    else:
        runs=g.run.unique(); per={r:g[g.run==r][['sum','size']].to_numpy(float) for r in runs}; out=[]
        for _ in range(NB):
            s=0;c=0
            for r in rng.choice(runs,len(runs)):
                G=per[r]; j=rng.integers(0,len(G),len(G)); s+=G[j,0].sum(); c+=G[j,1].sum()
            out.append(s/c)
        q=np.quantile(out,[.025,.975])
    return pt,q[0],q[1],len(g),g.run.nunique()
ref=pd.read_csv('P9/results/regions.csv'); print(ref[ref.arm=='P1'].round(3).to_string())
for hi in (True,False):
    for big in (True,False):
        y=U[(U.hi==hi)&(U.big==big)]
        for lab,yy in [('all',y)]+[(f'{s0}~{s1}',y[(y.sig>=s0)&(y.sig<s1)]) for s0,s1 in ((0,1),(1,2),(2,5))]:
            if len(yy)==0: print(hi,big,lab,'empty'); continue
            f=boot(yy); t=boot(yy,True,2000)
            byrun=yy.groupby('run').dE.agg(['mean','size']); 
            print(f"info={'H' if hi else 'L'} dist={'big' if big else 'small'} sig={lab}: n={len(yy)} mean={f[0]:+.3f} flat[{f[1]:+.2f},{f[2]:+.2f}] 2stage[{t[1]:+.2f},{t[2]:+.2f}] blocks={f[3]} runs={f[4]} fracworse={np.mean(yy.dE>0):.2f} medt={yy.t.median():.0f}s meddx={yy.dx.median():+.2f}")
            if lab in('2~5','all') and hi and big: print(byrun.round(2).to_string()); 
            if lab=='2~5' and hi and big:
                print('  t quantiles',yy.t.quantile([.1,.5,.9]).round(0).tolist(),'dx q',yy.dx.quantile([.1,.5,.9]).round(2).tolist())
                # leave-one-run-out
                for r in yy.run.unique(): print('   LORO',r, round(yy[yy.run!=r].dE.mean(),2))
# leave-one-run-out for 2x2 high-big
y=U[U.hi&U.big]
for r in RUNS:
    yy=y[y.run!=r]; f=boot(yy,NB=2000); print('LORO 2x2 H-big without',r,f'{f[0]:+.2f} [{f[1]:+.2f},{f[2]:+.2f}]')
# repeat flat bootstrap seeds for H-big lower bound
los=[boot(y,NB=4000)[1] for _ in range(10)]; print('H-big lower bound over 10 bootstrap draws',np.round(los,3))
U.to_pickle('audit/P9_scratch/U.pkl')
