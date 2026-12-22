# 감사 독립 재구현: 장착각 = scan yaw - 진행 방향. 구간 정의를 문서와 다르게(시간 창, 직선 적합)도 해 봄.
import numpy as np, pandas as pd
T=pd.read_pickle('research/pol_heading_causal_20261221/audit/P6b_scratch/T.pkl'); d=np.degrees; rng=np.random.default_rng(1)
wr=lambda a:(np.asarray(a)+180)%360-180
def segs(D,win=3.0,mind=.05,maxturn=2.0,step=None):
    t,x,y,my=[D[c].values for c in('t','x','y','my')]; out=[]; i=0; n=len(t)
    while i<n:
        j=np.searchsorted(t,t[i]+win)
        if j>=n: break
        if t[j]-t[i]<win*1.6:
            dx,dy=x[j]-x[i],y[j]-y[i]; dist=np.hypot(dx,dy); turn=d(my[i:j+1].max()-my[i:j+1].min())
            if dist>mind and turn<maxturn:
                yawm=np.mean(my[i:j+1]); c=np.arctan2(dy,dx); a=wr(d(yawm-c)); back=abs(a)>90
                if back: a=wr(a-180)
                # 경로 길이 대 변위(직선성)
                pl=np.hypot(np.diff(x[i:j+1]),np.diff(y[i:j+1])).sum()
                out.append(dict(t=t[i],a=a,dist=dist,back=back,yaw=wr(d(yawm)),x=x[i],turn=turn,v=dist/(t[j]-t[i]),straight=dist/pl,
                    f=np.cos(yawm)*dx+np.sin(yawm)*dy,l=-np.sin(yawm)*dx+np.cos(yawm)*dy)); i=j; continue
        i+= 1 if step is None else step
    return pd.DataFrame(out)
def est(q):  # 벡터 합(거리 가중)
    s=np.sign(q.f); return -d(np.arctan2((q.l*s).sum(),(q.f*s).sum()))
def boot(Q,B=2000):  # run 계층 부트스트랩
    rs=list(Q); o=[]
    for _ in range(B):
        o.append(est(pd.concat([Q[r].iloc[rng.integers(0,len(Q[r]),len(Q[r]))] for r in rng.choice(rs,len(rs))])))
    return np.quantile(o,[.025,.975])
def report(name,**kw):
    filt=kw.pop('filt',None); Q={r:segs(D,**kw) for r,D in T.items()}
    if filt: Q={r:q[filt(q)] for r,q in Q.items()}
    Q={r:q for r,q in Q.items() if len(q)>3}
    A=pd.concat(Q.values()); pr={r:est(q) for r,q in Q.items()}
    lo,hi=boot(Q,800); print('%-34s n=%4d pooled %.2f [%.2f,%.2f] unweighted-mean %.2f median %.2f | run: '%(name,len(A),est(A),lo,hi,A.a.mean(),A.a.median())+' '.join('%s %.2f'%(r[:7],v) for r,v in pr.items())+' | runSD %.2f'%np.std(list(pr.values()),ddof=1)); return Q
Q=report('base 3s/5cm/2deg')
print(pd.concat(Q.values()).straight.describe())
A=pd.concat(Q.values(),keys=Q.keys()).reset_index(level=0).rename(columns={'level_0':'run'})
print('frac +x',(A.yaw.abs()<45).mean(),'n back',A.back.sum(),'seg a SD',A.a.std(),'corr(a,turn-signed n/a)')
# 구간 내 회전 부호와의 관계(곡선 구간 편향): signed yaw rate
for r,D in T.items():
    pass
# signed dyaw 민감도: a vs 구간 yaw 변화(부호)
def segs2(D,h=30):
    t,x,y,my=[D[c].values for c in('t','x','y','my')]; k=np.arange(0,len(t)-h,h); dx=x[k+h]-x[k]; dy=y[k+h]-y[k]; m=(my[k+h]+my[k])/2
    f=np.cos(m)*dx+np.sin(m)*dy; l=-np.sin(m)*dx+np.cos(m)*dy; dyw=d(my[k+h]-my[k]); ok=(t[k+h]-t[k]<5)&(np.hypot(f,l)>.05)&(np.abs(dyw)<2)
    return pd.DataFrame(dict(f=f,l=l,dyaw=dyw,a=-d(np.arctan2(l*np.sign(f),np.abs(f)))))[ok]
B=pd.concat([segs2(D) for D in T.values()]); print('grid-seg n',len(B),'pooled',est(B),'slope a vs dyaw (deg/deg)',np.polyfit(B.dyaw,B.a,1),'pos dyaw',est(B[B.dyaw>0]),'neg dyaw',est(B[B.dyaw<0]),'|dyaw|<0.5',est(B[B.dyaw.abs()<.5]))
