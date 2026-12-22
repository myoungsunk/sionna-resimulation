# 감사 독립 재계산: 정지 Δ 민감도, L5 근사 평가, 고정 오프셋 최대 몫
import sys, time, numpy as np, pandas as pd
sys.path.insert(0,'.')
from meas_ffd_forward import load_forward, RT_ANCHOR
K='artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git'
fw=load_forward('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip','deliverables/AWPL_3ZONE_GITHUB_20261210/payload',bank41=(),bank257=(K+'/LP_plus45_bank.npz',K+'/LP_minus45_bank.npz'))
q=lambda x,y,deg: fw.bank.q_map(np.column_stack((np.broadcast_to(x,np.shape(deg)),np.broadcast_to(y,np.shape(deg)),np.radians(deg))).astype(float),RT_ANCHOR)
B='research/pol_heading_causal_20261221/'; d=pd.read_csv(B+'P5/results/poses.csv'); rng=np.random.default_rng(7)
w180=lambda a:(np.asarray(a)+180)%360-180
print('L3 재계산 대 poses.s_L3 max',np.abs(q(d.x_m.values,d.y_m.values,d.psi_deg.values)-d.s_L3).max(),'| L5-L3 RMS',np.sqrt(np.mean((d.s_L5-d.s_L3)**2)))
G=np.arange(-180,180,.25); C={}; AM={}
for st,z in d.groupby('station'):
    c=q(z.x_m.iloc[0],z.y_m.iloc[0],G); C[st]=c; AM[st]=np.quantile(np.abs(np.diff(np.r_[c,c[0]]))/.25,.99)
cur=pd.read_csv(B+'P5/results/l3_curves.csv',index_col=0); print('내 곡선 대 l3_curves.csv max', max(np.abs(np.interp(cur.index.values,G,C[s])-cur[s].values).max() for s in C) if len(cur)!=len(G) else max(np.abs(C[s]-cur[s].values).max() for s in C), len(cur))
def roots(c,v,psi):
    e=c-v; f=np.roll(e,-1); i=np.flatnonzero(e*f<=0); i=i[(e[i]!=f[i])]
    r=w180(G[i]+.25*e[i]/(e[i]-f[i])-psi); r=r[np.abs(r)<=90]
    if len(r): return r[np.argmin(np.abs(r))]
    w=w180(G-psi); k=np.abs(w)<=90; return w[k][np.argmin(np.abs(e)[k])]
def harm2(psi,v):
    p=2*np.radians(psi); X=np.c_[np.ones_like(p),np.cos(p),np.sin(p)]; c=np.linalg.lstsq(X,v,rcond=None)[0]; return np.degrees(np.arctan2(c[2],c[1]))/2
def l5resid_interp(z,D):
    """(L5-L3)을 같은 station의 psi에 대해 주기 선형 보간해 psi+D에서 읽음(10도 간격이라 거친 근사)."""
    zz=z.sort_values('psi_deg'); x=w180(zz.psi_deg.values); o=np.argsort(x); x=x[o]; v=(zz.s_L5-zz.s_L3).values[o]
    return np.interp(w180(z.psi_deg.values+D),np.r_[x[-1]-360,x,x[0]+360],np.r_[v[-1],v,v[0]])
def static(D):
    e=d.copy(); e['psi']=e.psi_deg+D; e['L3']=q(e.x_m.values,e.y_m.values,e.psi.values); e['L5a']=e.L3+e.s_L5-e.s_L3
    e['L5b']=np.nan
    for st,z in e.groupby('station'): e.loc[z.index,'L5b']=z.L3+l5resid_interp(z,D)
    e['rel']=np.abs(q(e.x_m.values,e.y_m.values,e.psi.values+.5)-q(e.x_m.values,e.y_m.values,e.psi.values-.5))/e.station.map(AM)
    e['eps']=[roots(C[r.station],r.s_L6,r.psi) for r in e.itertuples()]
    out=dict(D=D)
    for sg in ('L3','L5a','L5b'):
        mse=((e[sg]-e.s_L6)**2).groupby([e.physical_block,e.station]).mean().groupby('physical_block').mean(); out['rmse_'+sg]=np.sqrt(mse.mean()); out['rmse_pose_'+sg]=np.sqrt(((e[sg]-e.s_L6)**2).mean())
    dp=[]
    for (bl,st),z in e.groupby(['physical_block','station']): dp.append((bl,(harm2(z.psi.values,z.s_L6.values)-harm2(z.psi.values,z.L5a.values)+90)%180-90))
    out['dpsi0_med']=pd.DataFrame(dp,columns=['b','v']).groupby('b').v.mean().median()
    hi=e[e.rel>=.7]; out.update(hi_n=len(hi),hi_abs=hi.eps.abs().median(),hi_signed=hi.eps.median(),all_signed=e.eps.median())
    return out,e
rows=[]
for D in (-4,-3,-2.3038,-2,-1.8,-1,0,1,2,3,4):
    o,e=static(D); rows.append(o); print({k:round(float(v),4) for k,v in o.items()},flush=True)
    if D==0: e0=e
pd.DataFrame(rows).to_csv(B+'audit/P6b_scratch/static_sens_audit.csv',index=False)
# 고정 pose 집합(Δ=0의 높은 감도 pose)으로 부호 있는 eps
hi0=e0.index[e0.rel>=.7]
for D in (-2.3038,0,2): 
    ee=[roots(C[r.station],r.s_L6,r.psi_deg+D) for r in d.loc[hi0].itertuples()]; print('고정 pose 집합 D',D,'signed med',np.median(ee),'abs med',np.median(np.abs(ee)))
# 전체 하나의 Δ: 정확한 L3 재계산으로 0.25도 간격
DG=np.arange(-10,10.01,.25); mse=[]; mse5=[]
blk=lambda v:(v.groupby([d.physical_block,d.station]).mean().groupby('physical_block').mean().mean())
for D in DG:
    L3=q(d.x_m.values,d.y_m.values,d.psi_deg.values+D); mse.append((blk(pd.Series((L3-d.s_L6)**2)),np.mean((L3-d.s_L6)**2))); mse5.append((blk(pd.Series((L3+d.s_L5-d.s_L3-d.s_L6)**2)),np.mean((L3+d.s_L5-d.s_L3-d.s_L6)**2)))
mse=np.array(mse); mse5=np.array(mse5); i0=np.argmin(np.abs(DG))
for nm,M in (('L3',mse),('L5approx',mse5)):
    for j,w in enumerate(('block','pose')): k=M[:,j].argmin(); print('전체 하나',nm,w,'최적 D',DG[k],'최대 몫 %.4f'%(1-M[k,j]/M[i0,j]))
# station별 최적 Δ (정확 L3 곡선), ±40
DG=np.arange(-40,40.01,.5); S=[]
for st,z in d.groupby('station'):
    c=C[st]; P=np.array([np.interp(w180(z.psi_deg.values+D),np.r_[G,180],np.r_[c,c[0]]) for D in DG]); E=((z.s_L6.values-P)**2).mean(1); k=E.argmin(); E0=E[np.argmin(np.abs(DG))]
    # leave-one-out 식 교차검증: 짝/홀 pose로 Δ를 맞추고 반대쪽에서 평가
    o=np.argsort(z.psi_deg.values); a,b=o[::2],o[1::2]; Ea=((z.s_L6.values[a]-P[:,a])**2).mean(1); Eb=((z.s_L6.values[b]-P[:,b])**2).mean(1); i0=np.argmin(np.abs(DG))
    cv=((Eb[Ea.argmin()]+Ea[Eb.argmin()])/2)/((Ea[i0]+Eb[i0])/2)
    S.append(dict(station=st,block=z.physical_block.iloc[0],r=z.r_m.iloc[0],dx=z.dx_m.iloc[0],fit=DG[k],mse0=E0,msefit=E[k],expl=1-E[k]/E0,cv_expl=1-cv,Da=DG[Ea.argmin()],Db=DG[Eb.argmin()]))
S=pd.DataFrame(S).sort_values('dx'); S.to_csv(B+'audit/P6b_scratch/station_fit_audit.csv',index=False); bl=S.groupby('block')[['mse0','msefit']].mean()
print(S.round(3).to_string()); print('station fit: min/max',S.fit.min(),S.fit.max(),'SD',S.fit.std(),'median',S.fit.median(),'| 블록 평균 몫',1-bl.msefit.mean()/bl.mse0.mean(),'| station 단순평균 몫',1-S.msefit.mean()/S.mse0.mean(),'| 교차검증(짝/홀) 블록 몫',1-((1-S.cv_expl)*S.mse0).groupby(S.block).mean().mean()/bl.mse0.mean(),'| 짝-홀 Δ 차이 SD',(S.Da-S.Db).std())
print('r<1.5 음수 비율',(S[S.r<1.5].fit<0).mean(),len(S[S.r<1.5]),'r>=2.4 양수 비율',(S[S.r>=2.4].fit>0).mean(),len(S[S.r>=2.4]))
