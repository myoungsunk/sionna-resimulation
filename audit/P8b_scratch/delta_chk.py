import sys, numpy as np, pandas as pd
sys.dont_write_bytecode=True
import common as cm
from pathlib import Path
O=Path('research/pol_heading_causal_20261221/P8b/results'); D=pd.read_csv(O/'delta_by_position.csv'); SA=pd.read_csv(O/'static_alignment.csv').sort_values('dx')
fw=cm.forward(); l3=cm.model_cb(fw)
# 1) 경로 전체 δ 독립 재계산(a_ψ는 수치 미분)
for run in ('A1_R19B','A2_R19B','A2_R20','S1_R18'):
    U,rf,T,(lo,hi),_=cm.load(run,2.3); s=rf.s.to_numpy(float); k=np.isfinite(s); g=cm.gt(T,rf.t.to_numpy()[k]); h=l3(g[:,0],g[:,1],g[:,2])[0]
    eps=1e-4; ap=(l3(g[:,0],g[:,1],g[:,2]+eps)[0]-l3(g[:,0],g[:,1],g[:,2]-eps)[0])/(2*eps); e=s[k]-h
    M=np.c_[np.ones(len(e)),ap]; c,dl=np.linalg.lstsq(M,e,rcond=None)[0]; r2=1-((e-M@[c,dl])**2).mean()/e.var()
    dx=g[:,0]-cm.ANCHOR[0]; q=(dx>=-3.5)&(dx<-3.0); c2,d2=np.linalg.lstsq(M[q],e[q],rcond=None)[0]
    w=D[(D.run==run)&(D.s=='CURRENT')&(D.model=='L3')&D.dx_lo.isna()].iloc[0]
    print(run,'delta %.2f R2 %.3f | csv %.2f %.3f | end-bin %.2f n %d yawspan %.0f'%(np.degrees(dl),r2,w.delta_deg,w.r2_apsi,np.degrees(d2),q.sum(),np.degrees(np.ptp(g[q,2]))))
    # 블록 bootstrap(30 s) 구간
    t=rf.t.to_numpy()[k]; b=((t-t[0])//30).astype(int); rng=np.random.default_rng(1); bs=[]
    for _ in range(1000):
        pick=rng.integers(0,b.max()+1,b.max()+1); idx=np.concatenate([np.flatnonzero(b==p) for p in pick]); bs.append(np.degrees(np.linalg.lstsq(M[idx],e[idx],rcond=None)[0][1]))
    print('   30 s block bootstrap 95%% [%.1f, %.1f]'%tuple(np.quantile(bs,[.025,.975])))
# 2) 식별 가능 구간 상관의 불확실성
for (sd,mod) in (('CURRENT','L3'),('PRIMARY','profile')):
    g=D[(D.s==sd)&(D.model==mod)&(D.identifiable==True)].copy(); col='dpsi0_CUR_L3' if sd=='CURRENT' else 'dpsi0_PRIM_L3'
    g['ex']=-np.interp(g.dx_lo+.25,SA.dx,SA[col]); n=len(g); r=np.corrcoef(g.delta_deg,g.ex)[0,1]; sg=(np.sign(g.delta_deg)==np.sign(g.ex)).mean()
    zc=np.arctanh(r); fis=np.tanh([zc-1.96/np.sqrt(n-3),zc+1.96/np.sqrt(n-3)])
    rng=np.random.default_rng(2); runs=g.run.unique(); bs=[]; bsg=[]
    for _ in range(4000):
        gg=pd.concat([g[g.run==x] for x in rng.choice(runs,len(runs))]); 
        if gg.delta_deg.std()>0 and gg.ex.std()>0: bs.append(np.corrcoef(gg.delta_deg,gg.ex)[0,1]); bsg.append((np.sign(gg.delta_deg)==np.sign(gg.ex)).mean())
    from scipy.stats import binomtest, spearmanr
    print(sd,mod,'n',n,'runs',g.run.value_counts().to_dict(),'r %.3f Fisher(독립 가정) [%.2f,%.2f] run-cluster boot [%.2f,%.2f] spearman %.2f'%(r,*fis,*np.quantile(bs,[.025,.975]),spearmanr(g.delta_deg,g.ex)[0]),
          'sign %.2f (%d/%d) binom p %.3f cluster [%.2f,%.2f]'%(sg,round(sg*n),n,binomtest(int(round(sg*n)),n).pvalue,*np.quantile(bsg,[.025,.975])))
    print(g[['run','dx_lo','n','yaw_span_deg','delta_deg','ex','r2_apsi']].round(1).to_string())
    # 영향점: |delta| 최대 제거
    j=g.delta_deg.abs().idxmax(); g2=g.drop(j); print('  최대 |δ| 구간 하나 빼면 r %.3f'%np.corrcoef(g2.delta_deg,g2.ex)[0,1], ' test6만 r %.3f n %d'%(np.corrcoef(g[~g.run.isin(['B','C2'])].delta_deg,g[~g.run.isin(['B','C2'])].ex)[0,1],(~g.run.isin(['B','C2'])).sum()))
# 3) §5/§7 상관 n=8
K=pd.read_csv(O/'straight_run_candidates.csv'); P=pd.read_csv('research/pol_heading_causal_20261221/P8/results/run_metrics.csv')
print(K.drop(columns='run').corr().round(2)['d_awpl_dr'].to_dict())
print(P.columns.tolist()[:30])
