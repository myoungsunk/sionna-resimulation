"""표본 재실행. P8b awpl을 쓰되 임시 입력 폴더(STAGE)만 감사 스크래치로 돌린다."""
import sys, time, numpy as np, pandas as pd
from pathlib import Path
sys.dont_write_bytecode=True
import awpl as A, common as cm
SC=Path('research/pol_heading_causal_20261221/audit/P8b_scratch'); A.STAGE=SC/'stage'
AW=dict(obs='profP',svar='kVP',rvar='C6',sdata='PRIMARY',win='box'); R1=dict(obs='L3',svar='stepP1',rvar='P8',sdata='CURRENT',win='p8')
CFG={'AWPL_H0':('H0',AW),'AWPL_H1':('H1',AW),'AWPL':('H2',AW),'R1':('H2',R1),'Fa':('H2',dict(R1,obs='profC')),'Fb':('H2',dict(R1,obs='profC',svar='kVC')),
 'Rd':('H2',dict(R1,svar='stepP1prim',sdata='PRIMARY',win='box')),'Rb':('H2',dict(R1,svar='kVP',sdata='PRIMARY',win='box',rvar='C6'))}
part=sys.argv[1]
if part=='repro':
    for run_,ref in (('C2',(6.506,5.333,2.032)),('Loop',(12.671,40.35,5.361))):
        for arm,v in zip(('H0','H1','H2'),ref):
            r=A.run('aud',run_,None,arm); print(run_,arm,'seed-median %.4f ref %.3f n %d'%(np.median(r['seed_rmse']),v,len(r['t'])),flush=True)
    # P8b C2 입력 대 릴리스 Zigzag 입력
    z=A.inputs('C2',None,'PRIMARY','box'); q=np.load(A.C6/'inputs/Zigzag.npz')
    for k in ('U','txn','X','Tr','win'):
        a,b=z[k],q[k]; print(k,a.shape,b.shape, 'maxdiff', (np.nanmax(np.abs(a-b)) if a.shape==b.shape else 'shape'), 'nan-eq', (np.array_equal(np.isnan(a),np.isnan(b)) if a.shape==b.shape and a.dtype.kind=='f' else ''))
if part=='sample':
    for m,r,c in ((2.3,'A2_R20','AWPL'),(2.3,'S1_R18','AWPL_H0'),(2.3,'A1_R19B','Fa'),(2.3,'C2S_R20','Fb'),(1.8,'A2_R19B','AWPL'),(0.0,'S1_R18','AWPL'),(None,'C2','Rd'),(2.3,'S2_R18','R1'),(2.3,'S2_R18','Rb'),(None,'S2_R18','AWPL')):
        arm,kw=CFG[c]; t=time.time(); z=A.run(c,r,m,arm,**kw); d=A.P/'runs'/('man' if m is None else str(m)); q=np.load(d/f'{r}__{c}.npz')
        print(m,r,c,'bit-equal h',np.array_equal(z['h'],q['h']),'t',np.array_equal(z['t'],q['t']),'max|dh| %.2e'%np.abs(z['h']-q['h']).max(),'rmse %.3f'%np.sqrt((z['h']**2).mean()),'%.0fs'%(time.time()-t),flush=True)
        if c=='Rd':
            s=np.load(d/'C2__Rd.collision_suspect.npz'); print('  suspect vs rerun(stored): h eq',np.array_equal(s['h'],q['h']),'p eq',np.array_equal(s['p'],q['p']),'t eq',np.array_equal(s['t'],q['t']),'; suspect vs mine',np.array_equal(s['h'],z['h']))
    z=A.run('AWPL_H1_kr1','S2_R18',2.3,'H1',kr=1.0,**AW); q=np.load(A.P/'runs/2.3/S2_R18__AWPL_H1_kr1.npz'); print('kr1 S2 eq',np.array_equal(z['h'],q['h']))
    # 커널 동등성 표본
    z=A.run('k','S2_R18',2.3,'H0',**R1); q=np.load(cm.D/'P8/runs/main/2.3/S2_R18__B0.npz'); print('C6 H0 vs P8 B0 max|dh|',np.abs(z['h']-q['head'].astype(float)).max(), 'C6 H0(R1) vs AWPL_H0 stored', np.abs(z['h']-np.load(A.P/'runs/2.3/S2_R18__AWPL_H0.npz')['h']).max())
    z=A.run('k','S2_R18',2.3,'H1',**R1); q=np.load(cm.D/'P8/runs/main/2.3/S2_R18__B1.npz'); print('C6 H1(P8 range) vs P8 B1 max|dh|',np.abs(z['h']-q['head'].astype(float)).max())
if part=='shuf':
    fw=A.fw(); l3=cm.model_cb(fw); rows=[]
    def ac(x,k): x=x-x.mean(); return float((x[k:]*x[:-k]).mean()/(x*x).mean())
    for run in cm.RUNS:
        d=cm.load(run,2.3); X,T=d[1],d[2]; s=X.s.to_numpy(float); ok=np.isfinite(s); tt=X.t.to_numpy()[ok]
        g=cm.gt(T,tt); h=fw.bank.q_map(cm.to_map(g),cm.V4_ANCHOR); e=s[ok]-h; ap=l3(g[:,0],g[:,1],g[:,2])[3]; dx=g[:,0]-cm.ANCHOR[0]
        q=np.searchsorted(np.quantile(np.abs(ap),[.25,.5,.75]),np.abs(ap)); bins={'abin':(ap>0)*4+q,'xbin':(np.floor(np.abs(dx)/.5)*2+(ap>0)).astype(int)}
        dt=np.median(np.diff(tt)); k20=max(1,int(round(20/dt)))
        out=dict(run=run,n=len(e),dt=round(dt,3),ac1=ac(e,1),ac20s=ac(e,k20),yaw_span=np.degrees(np.ptp(g[:,2])),frac_ap_pos=(ap>0).mean())
        for name,b in bins.items():
            u,c=np.unique(b,return_counts=True)
            # 칸 안 시간 연속 구간(방문) 수: 같은 칸이 이어지는 run-length
            visits={v:int((np.diff(np.flatnonzero(b==v))>1).sum()+1) for v in u}
            rng=np.random.default_rng([cm.SEED,cm.RUNS.index(run)]); rng.normal(0,cm.SW,len(s)); eo=e.copy()
            for v in np.unique(b): j=np.flatnonzero(b==v); eo[j]=eo[rng.permutation(j)]
            # 섞은 뒤 원래 자리에서 옮겨 간 시간 거리(중앙값)
            src=np.arange(len(e)); rng2=np.random.default_rng([cm.SEED,cm.RUNS.index(run)]); rng2.normal(0,cm.SW,len(s)); 
            for v in np.unique(b): j=np.flatnonzero(b==v); src[j]=rng2.permutation(j)
            out|={f'{name}_nbins':len(u),f'{name}_min':int(c.min()),f'{name}_med':int(np.median(c)),f'{name}_n_lt10':int((c<10).sum()),f'{name}_frac_fixed':float((src==np.arange(len(e))).mean()),
                  f'{name}_visits_med':float(np.median(list(visits.values()))),f'{name}_move_s_med':float(np.median(np.abs(tt[src]-tt))),f'{name}_ac1':ac(eo,1),f'{name}_ac20s':ac(eo,k20),
                  f'{name}_blockmean_corr':float(np.corrcoef(np.bincount(((tt-tt[0])//20).astype(int),e)/np.bincount(((tt-tt[0])//20).astype(int)),np.bincount(((tt-tt[0])//20).astype(int),eo)/np.bincount(((tt-tt[0])//20).astype(int)))[0,1])}
        ef=np.random.default_rng(5).permutation(e); out|=dict(full_ac1=ac(ef,1),full_ac20s=ac(ef,k20)); rows.append(out)
    R=pd.DataFrame(rows); R.to_csv(SC/'shuf_bins.csv',index=False); print(R.round(3).T.to_string())
    # 표본 재실행: S2_R18 xbin
    run='S2_R18'; d=cm.load(run,2.3); X,T=d[1],d[2]; s=X.s.to_numpy(float); ok=np.isfinite(s); hh=np.full(len(s),np.nan); g=cm.gt(T,X.t.to_numpy()[ok]); hh[ok]=fw.bank.q_map(cm.to_map(g),cm.V4_ANCHOR); e=s-hh
    ap=l3(g[:,0],g[:,1],g[:,2])[3]; dx=g[:,0]-cm.ANCHOR[0]; b=(np.floor(np.abs(dx)/.5)*2+(ap>0)).astype(int)
    rng=np.random.default_rng([cm.SEED,cm.RUNS.index(run)]); rng.normal(0,cm.SW,len(s)); eo=e[ok].copy()
    for v in np.unique(b): j=np.flatnonzero(b==v); eo[j]=eo[rng.permutation(j)]
    sh=s.copy(); sh[ok]=hh[ok]+eo; tr,_=cm.replay(fw,d,'H2',s=sh); gg=cm.gt(T,tr['t']); h2=np.degrees(cm.wrap(tr['state'][:,:,2]-gg[:,2][:,None]))
    q=np.load(A.P/'runs/2.3/S2_R18__P8_SHUF_xbin.npz'); print('S2 xbin rerun eq',np.array_equal(h2,q['h']),'max',np.abs(h2-q['h']).max(),'rmse',np.sqrt((h2**2).mean()))
