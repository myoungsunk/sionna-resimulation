import pandas as pd, numpy as np, warnings; warnings.simplefilter('ignore'); pd.set_option('display.width',250,'display.max_columns',40)
O='/mnt/project-files/kappa_fixed_paper_20261228/results/'; r=pd.read_csv(O+'real_all.csv.gz',keep_default_na=False); 
for c in('head','xy','ks','kr'): r[c]=r[c].astype(float)
D=['Loop','Zigzag','B','c2orig','b_seam055','c2a','c2s','c2t']; SIX=D[2:]; AR=['old','full','own','ownL']
# check against stored old values
o=pd.read_csv('/mnt/project-files/sparse_calibration_20261224/results/other_drives_all.csv',keep_default_na=False); m=r[(r.arm=='old')&r.set.isin(['ends3','other3'])].merge(o[['drive','start','stations','head','xy']],on=['drive','start','stations'],suffixes=('','_s')).drop_duplicates(['drive','start','stations']); print('old arm vs stored, max diff',(m['head']-m.head_s.astype(float)).abs().max(),(m.xy-m.xy_s.astype(float)).abs().max(),len(m))
bar=lambda st,a,v:(lambda t:(t[(t.set=='H0')].groupby('drive')[v].first(),t[(t.set=='H1')&(t.arm==('old' if a=='old' else 'full'))].groupby('drive')[v].first()))(r[r.start==st])
key=lambda s:'-'.join(map(str,s)); K=[-3.314,-3.004,-2.704,-2.411,-2.107,-1.817,-1.507,-1.204,-.898,-.604,-.288,0,.298,.618,.925,1.227,1.522,1.808,2.106,2.433,2.738,3.053]
tri=r[r.set.isin(['ends3','other3'])]; inn=[key((i,11,j)) for i in(8,9,10) for j in(12,13,14)]; sym={round((K[11+k]-K[11-k])/2,1):key((11-k,11,11+k)) for k in range(1,11)}
def med(st,a,q,v): t=r[(r.start==st)&(r.arm==a)&q]; return t.groupby('drive')[v].median()
G={'22':r.set=='nominal22','ends3':r.set=='ends3','inner3':tri.stations.isin(inn).reindex(r.index,fill_value=False),'nadir+end':r.set=='nadir_end','both ends':r.set=='both_ends','nadir':r.set=='nominal1'}
for st,DD in(('box',['Loop','Zigzag','B']),('data',D)):
    for v in('head','xy'):
        h0,h1o=bar(st,'old',v); h1n=bar(st,'full',v)[1]; T={('DR','-'):h0,('DR+range','old'):h1o,('DR+range','full'):h1n}
        for g,q in G.items():
            for a in AR: T[g,a]=med(st,a,q,v)
        t=pd.DataFrame(T).T[DD]; 
        if st=='data': t['mean8']=t[D].mean(axis=1); t['mean6']=t[SIX].mean(axis=1)
        print('\n',st,v); print(t.round(2).to_string())
print('\nrules, data start (and box)'); 
for st,DD in(('data',D),('box',['Loop','Zigzag','B'])):
    for a in AR:
        bh=np.minimum(*bar(st,a,'head')); bx=np.minimum(*bar(st,a,'xy')); w=lambda q:pd.concat([med(st,a,q,'head')<bh,med(st,a,q,'xy')<bx],axis=1).all(axis=1)[DD]; t=r[(r.start==st)&(r.arm==a)]; W=(t['head']<t.drive.map(bh))&(t.xy<t.drive.map(bx)); s=t.set=='ends3'
        print(st,a,{g:f"{w(q).sum()}/{len(DD)} loses:{[d for d in DD if not w(q)[d]]}" for g,q in G.items()},'| ends combos',f"{W[s].sum()}/{s.sum()}", f"six: {W[s&t.drive.isin(SIX)].sum()}/{(s&t.drive.isin(SIX)).sum()}",{d:int(W[s&(t.drive==d)].sum()) for d in DD})
print('\nsymmetric triplets, 8 drives'); T={}
for a in AR:
    bh=np.minimum(*bar('data',a,'head')); bx=np.minimum(*bar('data',a,'xy')); t=r[(r.start=='data')&(r.arm==a)]
    for d,k in sym.items(): q=t[t.stations==k].drop_duplicates('drive').set_index('drive').loc[D]; T[d,a]=(q['head'].mean(),q.xy.mean(),int(((q['head']<bh[D])&(q.xy<bx[D])).sum()),q.ks.mean(),q.kr.mean())
t=pd.DataFrame(T,index=['head','xy','win','ks','kr']).T.unstack(); print(t[['head','xy','win']].reindex(columns=AR,level=1).round(2).to_string()); print(t[['ks','kr']].round(1).to_string()); [print(a,'drops',(-t['head'][a].diff()).round(2).to_dict()) for a in AR]
R=pd.read_csv(O+'rt_all.csv.gz',keep_default_na=False); R['head']=R['head'].astype(float); R['xy']=R.xy.astype(float); g=R.groupby(['drive','set','stations','arm'])[['head','xy','ks']].median().reset_index(); print('\nRT'); T={}
for a in AR:
    b=lambda v:np.minimum(g[g.set=='H0'].set_index('drive')[v],g[(g.set=='H1')&(g.arm==('old' if a=='old' else 'full'))].set_index('drive')[v]); bh,bx=b('head'),b('xy')
    for d,k in [*sym.items(),('22',key(range(22)))]: q=g[(g.stations==k)&(g.arm==a)].set_index('drive').loc[D]; T[str(d),a]=(q['head'].mean(),q.xy.mean(),int(((q['head']<bh[D])&(q.xy<bx[D])).sum()),q.ks.mean())
t=pd.DataFrame(T,index=['head','xy','win','ks']).T.unstack(); print(t.reindex(columns=AR,level=1).loc[[*map(str,sym),'22']].round(2).to_string())
print('\nrandom sets, box'); q=r[r.set.str.startswith('random')&(r.start=='box')]; print(q.groupby(['drive','set','arm'])['head'].quantile([.05,.5,.95]).unstack().unstack('arm').swaplevel(axis=1).sort_index(axis=1).round(2).to_string()); q=tri[tri.start=='box']; print(q.groupby(['drive','arm'])['head'].quantile([.05,.5,.95]).unstack().round(2).to_string())
for a in('old','full','own'): t=r[(r.start=='data')&(r.arm==a)]; print(a,'ks,kr ends',t[t.set=='ends3'][['ks','kr']].median().round(1).tolist(),'inner',t[t.stations.isin(inn)][['ks','kr']].median().round(1).tolist())
