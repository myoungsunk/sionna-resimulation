import numpy as np, pandas as pd
RUNS=('B','C2','A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18'); AX=3.31090634
def L(r,a):
    z=np.load(f'P8/runs/main/2.3/{r}__{a}.npz'); ts=z['ts'][:len(z['gt_s'])]
    return z['t'],z['head'].astype(float),np.interp(z['t'],ts,z['gt_s'][:,0])-AX
def Lb(r,a):
    z=np.load(f'P8b/runs/2.3/{r}__{a}.npz'); t0,t1=np.load(f'P8b/runs/2.3/{r}__AWPL.npz')['win']; k=(z['t']>=t0-1e-9)&(z['t']<=t1+1e-9)
    t8,_,x8=L(r,'P1'); return z['t'][k],z['h'][k].astype(float),np.interp(z['t'][k],t8,x8)
XB=np.arange(-3.5,4.01,.5)
for src,a,c,f in ((L,'P1','B0','rq3_L3_P1_vs_B0_by_dx'),(L,'P1','B1','rq3_L3_P1_vs_B1_by_dx'),(Lb,'AWPL','AWPL_H0','rq3_profile_AWPL_vs_AWPL_H0_by_dx'),(Lb,'AWPL','AWPL_H1','rq3_profile_AWPL_vs_AWPL_H1_by_dx')):
    C=pd.read_csv(f'P9/results/{f}.csv'); mx=0; rows=[]
    for r in RUNS:
        ta,ha,xa=src(r,a); tc,hc,_=src(r,c)
        assert len(ta)==len(tc) and np.allclose(ta,tc), (r,len(ta),len(tc))
        ea=(ha**2).mean(1); ec=(hc**2).mean(1); b=np.floor((xa-XB[0])/.5).astype(int); t=ta-ta[0]
        for j in range(len(XB)-1):
            k=b==j
            if k.sum()<10: continue
            d=np.sqrt(ea[k].mean())-np.sqrt(ec[k].mean()); nb=len(np.unique((t[k]//30).astype(int)))
            q=C[(C.run==r)&np.isclose(C.dx_lo,XB[j])]; assert len(q)==1,(r,j)
            mx=max(mx,abs(q.d_rmse.item()-d)); assert q.n_block.item()==nb and q.n.item()==k.sum()
            rows.append(dict(run=r,dx_lo=XB[j],n=k.sum(),nb=nb,d=d,tmed=np.median(t[k]),tfrac=np.median(t[k])/t[-1]))
        if f.endswith('B0_by_dx'): print(r,'dur',round(t[-1]),'x range',xa.min().round(2),xa.max().round(2),'x at t<20s',xa[t<20].mean().round(2))
    A=pd.DataFrame(rows); assert len(A)==len(C)
    z=pd.cut(A.dx_lo,[-9,-1.6,1.4,9],labels=['L','M','R'])
    agg=A.groupby(z,observed=True).apply(lambda g: pd.Series(dict(pw=np.average(g.d,weights=g.n),unw=g.d.mean(),ncell=len(g),runs=g.run.nunique())))
    sig=C[(C.n_block>3)]; ns=((sig.hi<0)|(sig.lo>0)).sum()
    print(f, 'max|diff|',mx,'cells',len(C),'<=3blk',(C.n_block<=3).sum(),'1blk',(C.n_block==1).sum(),'>3blk',len(sig),'of which CI excl 0',ns); print(agg.round(2).to_string())
    if 'B0' in f:
        # far-left cells: per run timing
        print(A[A.dx_lo<=-2].groupby('run').apply(lambda g: pd.Series(dict(pw=np.average(g.d,weights=g.n),n=g.n.sum(),tmed=np.average(g.tmed,weights=g.n)))).round(1).to_string())
        # test6 only vs B,C2 in far-left
        for lab,rs in (('test6',RUNS[2:]),('BC2',RUNS[:2])):
            g=A[(A.dx_lo<=-2)&A.run.isin(rs)]; print(lab,'far-left pw',round(np.average(g.d,weights=g.n),2))
