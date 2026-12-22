# 독립 재계산 (RECHECK). 연구 폴더 루트에서 실행.
import numpy as np, pandas as pd
RUNS=('B','C2','A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18'); TEST=RUNS[2:]; AX=3.31090634
rng=np.random.default_rng(991)
fr=[]
for r in RUNS:
    z=np.load(f'P8/runs/main/2.3/{r}__P1.npz'); n=min(len(z['es']),len(z['u_e0']))
    e0=np.degrees(z['u_e0'][:n].astype(float)); e1=np.degrees(z['u_e1'][:n].astype(float)); a=z['u_a'][:n].astype(float); sg=np.degrees(np.sqrt(z['u_P0'][:n].astype(float)))
    ts=z['ts'][:n]; es=z['es'][:n]; x=z['gt_s'][:n,0]-AX
    row_ok=np.isfinite(e0[:,0]); t0=ts[row_ok][0]
    assert np.isfinite(e0[row_ok]).all() and np.isfinite(e1[row_ok]).all(), r
    for s in range(e0.shape[1]):
        fr.append(pd.DataFrame(dict(run=r,t=(ts-t0)[row_ok],blk=((ts-t0)//30).astype(int)[row_ok],es=es[row_ok],a=a[row_ok,s],sig=sg[row_ok,s],dE=(e1[:,s]**2-e0[:,s]**2)[row_ok],dx=x[row_ok])))
U=pd.concat(fr,ignore_index=True); U['hi']=U.a.abs()>=1; U['big']=U.es.abs()>=.2
print('updates',len(U),'sig max %.3f'%U.sig.max())
def tab(y): return {r:g.groupby('blk').dE.agg(['sum','size']).to_numpy(float) for r,g in y.groupby('run')}
def flat(y,NB=4000):
    G=np.vstack(list(tab(y).values())); i=rng.integers(0,len(G),(NB,len(G))); v=G[i].sum(1); return G[:,0].sum()/G[:,1].sum(),*np.quantile(v[:,0]/v[:,1],[.025,.975]),len(G)
def two(y,NB=4000):
    T=list(tab(y).values()); o=np.empty(NB)
    for b in range(NB):
        s=c=0.
        for k in rng.integers(0,len(T),len(T)):
            h=T[k][rng.integers(0,len(T[k]),len(T[k]))]; s+=h[:,0].sum(); c+=h[:,1].sum()
        o[b]=s/c
    return np.quantile(o,[.025,.975])
print('== 2x2 and prior split')
for hi in (True,False):
    for big in (True,False):
        y=U[(U.hi==hi)&(U.big==big)]
        for lab,yy in [('all',y)]+[(f'{a}~{b}',y[(y.sig>=a)&(y.sig<b)]) for a,b in ((0,1),(1,2),(2,5))]:
            f=flat(yy); t=two(yy); rm=yy.groupby('run').dE.mean()
            print(f"{'H' if hi else 'L'}x{'big' if big else 'small'} sig {lab:4s} n={len(yy):6d} mean {f[0]:+.2f} 1st ({f[1]:+.2f},{f[2]:+.2f}) 2st ({t[0]:+.2f},{t[1]:+.2f}) blk {f[3]} runs {yy.run.nunique()} | t50 {yy.t.median():.0f} t90 {yy.t.quantile(.9):.0f} dx50 {yy.dx.median():+.2f} runmean {rm.min():+.2f}~{rm.max():+.2f}")
print('== LORO (1-stage) per 2x2 cell: count lo<=0, hi<0')
for hi in (True,False):
    for big in (True,False):
        y=U[(U.hi==hi)&(U.big==big)]; L=[flat(y[y.run!=r])[1:3] for r in RUNS]
        print('H' if hi else 'L','big' if big else 'small','lo<=0:',sum(l<=0 for l,h in L),'hi<0:',sum(h<0 for l,h in L),'lo>0:',sum(l>0 for l,h in L),' los',np.round([l for l,h in L],2),'his',np.round([h for l,h in L],2))
y=U[U.hi&U.big]; print('H-big repeat LORO lo<=0 counts over 5 draws',[sum(flat(y[y.run!=r])[1]<=0 for r in RUNS) for _ in range(5)])
print('H-big 2-stage lower over 5 draws',np.round([two(y)[0] for _ in range(5)],3))
# ---- fusion by position
def L(r,a):
    z=np.load(f'P8/runs/main/2.3/{r}__{a}.npz'); ts=z['ts'][:len(z['gt_s'])]; return z['t'],(z['head'].astype(float)**2).mean(1),np.interp(z['t'],ts,z['gt_s'][:,0])-AX
def Lb(r,a):
    z=np.load(f'P8b/runs/2.3/{r}__{a}.npz'); t0,t1=np.load(f'P8b/runs/2.3/{r}__AWPL.npz')['win']; k=(z['t']>=t0-1e-9)&(z['t']<=t1+1e-9)
    t8,_,x8=L(r,'P1'); return z['t'][k],(z['h'][k].astype(float)**2).mean(1),np.interp(z['t'][k],t8,x8)
print('== zone pose-weighted dRMSE (0.5 m cells, n>=10)')
for src,a,c,lab in ((L,'P1','B0','L3-DR'),(L,'P1','B1','L3-DRrange'),(Lb,'AWPL','AWPL_H0','prof-DR'),(Lb,'AWPL','AWPL_H1','prof-DRrange')):
    rows=[]
    for r in RUNS:
        ta,ea,xa=src(r,a); tc,ec,_=src(r,c); assert np.allclose(ta,tc)
        b=np.floor((xa+3.5)/.5).astype(int)
        for j in np.unique(b):
            k=b==j
            if k.sum()<10 or j<0 or j>14: continue
            rows.append(dict(run=r,lo=-3.5+.5*j,n=k.sum(),d=np.sqrt(ea[k].mean())-np.sqrt(ec[k].mean()),nb=len(np.unique(((ta[k]-ta[0])//30).astype(int)))))
    A=pd.DataFrame(rows); out=[]
    for zn,m in (('far-left dx<-1.5',A.lo<-1.6),('mid',(A.lo>-1.6)&(A.lo<1.4))):
        for g,rs in (('all8',RUNS),('test6',TEST),('BC2',RUNS[:2])):
            h=A[m&A.run.isin(rs)]; out.append(f'{zn} {g} {np.average(h.d,weights=h.n):+.2f}')
    print(lab,'cells',len(A),'<=3blk',(A.nb<=3).sum(),'|',' ; '.join(out))
# ---- UNB - B1 test6 (run->block 2-stage, 30 s)
def blk(r,a):
    z=np.load(f'P8/runs/main/2.3/{r}__{a}.npz'); t=z['t']-z['t'][0]; e=(z['head'].astype(float)**2).mean(1); b=(t//30).astype(int); return np.bincount(b,e),np.bincount(b)
for a,c,rs,lab in (('UNB','B1',TEST,'UNB-B1 test6'),('UNB','B1',RUNS,'UNB-B1 all8'),('P1','B1',TEST,'P1-B1 test6'),('P1','B0',TEST,'P1-B0 test6')):
    Q=[(blk(r,a)[0],*blk(r,c)) for r in rs]; f=lambda q,j: np.sqrt(q[0][j].sum(-1)/q[2][j].sum(-1))-np.sqrt(q[1][j].sum(-1)/q[2][j].sum(-1))
    pt=[f(q,np.arange(len(q[2]))) for q in Q]; o=np.empty(4000)
    for i in range(4000): o[i]=np.mean([f(Q[k],rng.integers(0,len(Q[k][2]),len(Q[k][2]))) for k in rng.integers(0,len(Q),len(Q))])
    print(lab,'mean %+.2f [%+.2f, %+.2f]'%(np.mean(pt),*np.quantile(o,[.025,.975])),'per run',np.round(pt,2))
