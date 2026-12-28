"""Same verdicts with repeated routes joined. B = Loop route, c2orig = Zigzag route."""
import pandas as pd, numpy as np
O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']; RT={'B':'Loop','c2orig':'Zigzag'}; RO=['Loop','Zigzag','b_seam055','c2a','c2s','c2t']; W='/home/user/w/'
rt=lambda x: x.groupby(lambda n: RT.get(n,n)).mean().loc[RO]
def verdict(e,need):
    v=e.to_numpy(); n=len(v); lo,hi=np.quantile(v[np.random.default_rng(1).integers(0,n,(10000,n))].mean(1),[.025,.975]); w=int((v>0).sum()); return v.mean(),lo,hi,w,'s' if lo>0 and w>=need else 'baseline' if hi<0 and w<=n-need else 'none'
def judge(d):
    s=d[d.arm=='s'].set_index('drive'); R={}
    for (a,l),z in d[~d.arm.isin(['DR','range','s'])].groupby(['arm','level'],sort=False):
        P={k:q.set_index('drive').loc[O,['head','xy']].astype(float) for k,q in z.groupby('kappa')}; b8=min(P,key=lambda k:P[k]['head'].mean()); b6=min(P,key=lambda k:rt(P[k])['head'].mean()); r=dict(kappa8=b8,kappa6=b6)
        for c in('head','xy'):
            sc=s.loc[O,c].astype(float); r[c,'8']=verdict(P[b8][c]-sc,6); r[c,'6']=verdict(rt(P[b6][c]-sc),5); r[c,'6k8']=verdict(rt(P[b8][c]-sc),5); r[c,'mean8']=P[b8][c].mean(); r[c,'mean6']=rt(P[b6][c]).mean()
        R[a,l]=r
    return R
both=lambda a,b: a if a==b else 'none'
T=[]
SETS=[('measured','old','v2',['b5_step2','b5_sweep']),('measured','new','v3',['b5_step2','b5_sweep']),('RT','old',None,None),('RT','new',None,None)]
for src,flt,v,fs in SETS:
    J=[[judge(pd.read_csv(f'{W}{v}/res/{f}.csv'))] for f in fs] if src=='measured' else [[judge(pd.read_csv(f'{W}v3/res/b5rt_{flt}_{w}.csv')) for w in('S1','S2')]]
    for tab,js in zip(fs or ['rt'],J):
        for k in js[0]:
            for c in('head','xy'):
                r=dict(data=src,filter=flt,table=tab,arm=k[0],level=k[1],metric=c,kappa8=js[0][k]['kappa8'],kappa6=js[0][k]['kappa6'],mean8=js[0][k][c,'mean8'],mean6=js[0][k][c,'mean6'])
                for u in('8','6','6k8'):
                    q=[j[k][c,u] for j in js]
                    r[f'verdict_{u}']=q[0][4] if len(q)==1 else both(q[0][4],q[1][4])
                    for i,x in enumerate(q): t='' if len(q)==1 else f'_S{i+1}'; r|={f'gain_{u}{t}':x[0],f'lo_{u}{t}':x[1],f'hi_{u}{t}':x[2],f'wins_{u}{t}':x[3],f'v_{u}{t}':x[4]}
                T.append(r)
t=pd.DataFrame(T); t['changed']=t.verdict_8!=t.verdict_6; t['changed_kappa8']=t.verdict_8!=t.verdict_6k8; t.to_csv('/home/user/w/v4/res/ROUTES_old_vs_new.csv',index=False)
pd.set_option('display.width',260,'display.max_rows',400,'display.max_columns',40)
print(t.groupby(['data','filter','table']).agg(n=('changed','size'),changed=('changed','sum'),changed_kappa8=('changed_kappa8','sum')))
x=t[t.changed]; print(x[['data','filter','arm','level','metric','verdict_8','verdict_6','verdict_6k8','gain_8','wins_8','gain_6','lo_6','hi_6','wins_6','gain_6_S1','lo_6_S1','hi_6_S1','wins_6_S1','gain_6_S2','lo_6_S2','hi_6_S2','wins_6_S2']].round(2).to_string(index=False))
# thresholds
q=t[t.arm.isin(['phi','beta'])&t.level.str.startswith('bias')].copy(); q['b']=q.level.str.split().str[1].astype(float); H=[]
for key,z in q.groupby(['data','filter','arm','metric'],sort=False):
    z=z.sort_values('b'); r=dict(zip(['data','filter','arm','metric'],key))
    for u in('8','6','6k8'):
        V=z[f'verdict_{u}'].tolist(); B=z.b.tolist(); r['s_from_'+u]=next((B[i] for i in range(len(V)) if all(a=='s' for a in V[i:])),np.nan); r['base_to_'+u]=next((B[i] for i in range(len(V)-1,-1,-1) if all(a=='baseline' for a in V[:i+1])),np.nan)
        for t_ in ('',) if key[0]=='measured' else ('_S1','_S2'):
            y=z[f'gain_{u}{t_}'].to_numpy(); i=np.flatnonzero((y[:-1]<0)&(y[1:]>=0)); r[f'cross_{u}{t_}']=B[i[0]]-y[i[0]]*(B[i[0]+1]-B[i[0]])/(y[i[0]+1]-y[i[0]]) if len(i) else np.nan
    H.append(r)
h=pd.DataFrame(H); h.to_csv('/home/user/w/v4/res/THRESHOLDS_old_vs_new.csv',index=False); print(h.round(2).to_string(index=False))
m=t[(t.metric=='head')&t.arm.isin(['phi','beta'])&t.level.str.startswith('bias')]; print(m[['data','filter','arm','level','verdict_8','verdict_6']].pivot_table(index=['data','filter','arm'],columns='level',values='verdict_6',aggfunc='first').to_string())
a=t[(t.arm.str.startswith('anc')|t.arm.str.startswith('two'))]; print(a[(a['filter']=='new')&(a.metric=='head')][['data','table','arm','level','mean8','mean6','verdict_8','verdict_6','wins_8','wins_6','gain_6','lo_6','hi_6']].round(2).to_string(index=False))
