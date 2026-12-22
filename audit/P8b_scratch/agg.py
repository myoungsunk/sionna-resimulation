"""독립 재집계(저장 npz만 읽음). 저장소 루트에서 실행."""
import numpy as np, pandas as pd
from pathlib import Path
D=Path('research/pol_heading_causal_20261221'); R=D/'P8b/runs'
TEST=['A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18']; ALL=['B','C2']+TEST
def ld(m,run,arm):
    if arm in('P8_P1','P8_SEP','P8_B0','P8_B1') and m!='man':
        z=np.load(D/f'P8/runs/main/{m}/{run}__{arm[3:]}.npz'); return z['t'],z['head'].astype(float)
    z=np.load(R/m/f'{run}__{arm}.npz'); return z['t'],z['h'].astype(float)
def win(m,run): return np.load(R/m/f'{run}__AWPL.npz')['win']
def cut(m,run,arm):
    t,h=ld(m,run,arm); a,b=win(m,run); k=(t>=a-1e-9)&(t<=b+1e-9); return t[k],h[k]
rm=lambda h: np.sqrt((h**2).mean())
print('== 표 (pooled RMSE)')
arms=['AWPL_H0','AWPL_H1_kr1','AWPL_H1','AWPL','P8_P1','P8_SEP']
for m in ['2.3']:
    T=pd.DataFrame({a:{r:rm(cut(m,r,a)[1]) for r in ALL} for a in arms}); print(T.round(2).to_string()); print('test6 mean',T.loc[TEST].mean().round(2).to_dict())
print('Loop man',{a:round(rm(cut('man','Loop',a)[1]),2) for a in ['AWPL_H0','AWPL_H1_kr1','AWPL_H1','AWPL']})
print('seed-median Loop/C2 man',{(r,a):round(float(np.median(np.sqrt((cut('man',r,a)[1]**2).mean(0)))),3) for r in ('Loop','C2') for a in ('AWPL_H0','AWPL_H1','AWPL')})
# bootstrap: 내 구현(블록 = 시작에서 30 s), 다른 seed
rng=np.random.default_rng(777)
def blocks(m,run,a,c):
    ta,ha=cut(m,run,a); tc,hc=cut(m,run,c)
    ka=np.isin(np.round(ta,6),np.round(tc,6)); kc=np.isin(np.round(tc,6),np.round(ta,6)); t=ta[ka]; ea=(ha[ka]**2).mean(1); ec=(hc[kc]**2).mean(1)
    b=((t-t[0])//30).astype(int); n=np.bincount(b); return np.bincount(b,ea),np.bincount(b,ec),n,(len(ta),len(tc),ka.sum())
def d(q,idx): return np.sqrt(q[0][idx].sum(-1)/q[2][idx].sum(-1))-np.sqrt(q[1][idx].sum(-1)/q[2][idx].sum(-1))
def boot(m,a,c,runs,NB=4000):
    Q=[blocks(m,r,a,c) for r in runs]; pt=[float(d(q,np.arange(len(q[2])))) for q in Q]
    ci=[np.quantile(d(q,rng.integers(0,len(q[2]),(NB,len(q[2])))),[.025,.975]) for q in Q]
    g=np.zeros(NB)
    for b in range(NB):
        pick=rng.integers(0,len(Q),len(Q)); g[b]=np.mean([d(Q[i],rng.integers(0,len(Q[i][2]),len(Q[i][2]))) for i in pick])
    return pt,ci,np.mean(pt),np.quantile(g,[.025,.975]),[len(q[2]) for q in Q]
for m in ['2.3','1.8','0.0','man']:
    pt,ci,mu,g,nb=boot(m,'AWPL','AWPL_H0',TEST)
    v=['좋' if c[1]<0 else ('나' if c[0]>0 else '불') for c in ci]
    print(m,'AWPL-DR',[f'{r}:{p:+.2f}({c[0]:+.2f},{c[1]:+.2f}){x} nb{n}' for r,p,c,x,n in zip(TEST,pt,ci,v,nb)],'MEAN %.2f (%.2f,%.2f)'%(mu,*g),'n좋',v.count('좋'))
for a,c,runs,lab in (('AWPL','P8_P1',TEST,'t6'),('AWPL','P8_SEP',TEST,'t6'),('AWPL','AWPL_H1',TEST,'t6'),('AWPL','AWPL_H1_kr1',TEST,'t6'),('AWPL','AWPL_H0',ALL,'all8'),('AWPL','AWPL_H0',['B'],'B'),('AWPL','AWPL_H0',['C2'],'C2'),
    ('P8_P1','P8_SHUF_full',ALL,'all8'),('P8_P1','P8_SHUF_xbin',ALL,'all8'),('P8_SHUF_xbin','P8_SHUF_full',ALL,'all8'),('P8_P1','P8_SHUF_abin',ALL,'all8'),('P8_SHUF_abin','P8_SHUF_full',ALL,'all8'),
    ('P8_P1','P8_SHUF_full',TEST,'t6'),('P8_P1','P8_SHUF_xbin',TEST,'t6'),('P8_SHUF_xbin','P8_SHUF_full',TEST,'t6')):
    pt,ci,mu,g,nb=boot('2.3',a,c,runs); print(a,'-',c,lab,'MEAN %.2f (%.2f,%.2f)'%(mu,*g),[round(p,2) for p in pt])
pt,ci,mu,g,nb=boot('man','AWPL','AWPL_H0',['Loop']); print('Loop AWPL-DR',pt,ci)
# 사다리
print('== 사다리')
for m in ('2.3','man'):
    rows={}
    for r in ALL+(['Loop'] if m=='man' else []):
        def g(a):
            try: return rm(cut(m,r,a)[1])
            except FileNotFoundError:
                return rm(cut(m,r,{'Fd':'Fc','Rd':'Re'}[a])[1]) if a in('Fd','Rd') else np.nan
        v={a:g(a) for a in ('P8_P1','R1','Fa','Fb','Fc','Fd','Re','Rd','Rc','Rb','AWPL','AWPL_H0')}
        rows[r]=dict(kern=v['R1']-v['P8_P1'],Fa=v['Fa']-v['R1'],Fb=v['Fb']-v['Fa'],Fc=v['Fc']-v['Fb'],Fd=v['Fd']-v['Fc'],Fe=v['AWPL']-v['Fd'],
                     Re=v['Re']-v['R1'],Rd=v['Rd']-v['Re'],Rc=v['Rc']-v['Rd'],Rb=v['Rb']-v['Rc'],Ra=v['AWPL']-v['Rb'],R1=v['R1'],P1=v['P8_P1'],AWPL=v['AWPL'],sumF=v['AWPL']-v['R1'])
    L=pd.DataFrame(rows).T; print(m); print(L.round(2).to_string()); print('test6 mean',L.loc[TEST].mean().round(2).to_dict())
# SHUF: 칸당 표본 수는 shufbins.py
