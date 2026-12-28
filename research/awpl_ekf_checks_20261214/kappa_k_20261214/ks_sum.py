import pickle,glob,numpy as np,pandas as pd
rows=[]
for f in glob.glob('dec/rvks_*.pkl'):
    r=pickle.load(open(f,'rb')); tag=f.split('rvks_')[1].split('_')[0]; i=r['info']; a=r['arms']['H2']
    rows.append(dict(tag=tag,run=i['run'],K=i['K'],OFF=i['OFF'],h=np.median(a['head']),p=np.median(a['xy']),hs=a['head'],ps=a['xy']))
for f in glob.glob('dec/rvdec_*.pkl'):
    r=pickle.load(open(f,'rb')); i=r['info']; a=r['arms']['H2']
    rows.append(dict(tag='fix',run=i['run'],K=i['K'],OFF=i['OFF'],h=np.median(a['head']),p=np.median(a['xy']),hs=a['head'],ps=a['xy']))
D=pd.DataFrame(rows)
for run in ('b_loop3_rf','C2'):
    print('==',run)
    for tag in ('fix','kk'):
        for K in (1,2,3,4,7):
            g=D[(D.run==run)&(D.tag==tag)&(D.K==K)]
            print(tag,K,'head %.2f [%.2f-%.2f]  pos %.1f [%.1f-%.1f]'%(g.h.median(),g.h.min(),g.h.max(),g.p.median(),g.p.min(),g.p.max()))
    for tag in ('x2','x4','x7','x16'):
        g=D[(D.run==run)&(D.tag==tag)]; print(tag,'head %.2f pos %.1f'%(g.h.iloc[0],g.p.iloc[0]))
    # seed-level: 1/1 fixed vs 1/7 fixed
    s1=D[(D.run==run)&(D.tag=='fix')&(D.K==1)].hs.iloc[0]
    s7=np.vstack(D[(D.run==run)&(D.tag=='fix')&(D.K==7)].hs.values)  # 7 x 20
    print('1/1 seeds med %.2f IQR %.2f-%.2f range %.2f-%.2f'%(np.median(s1),*np.percentile(s1,[25,75]),s1.min(),s1.max()))
    print('1/7 all (offset x seed) med %.2f IQR %.2f-%.2f range %.2f-%.2f'%(np.median(s7),*np.percentile(s7,[25,75]),s7.min(),s7.max()))
    m7=np.median(s7,0); print('per-seed: 1/7(median over offsets) < 1/1 in %d/20 seeds; paired diff median %.2f'%((m7<s1).sum(),np.median(m7-s1)))
    print('offset medians 1/7 vs 1/1 seed IQR:',np.round(np.median(s7,1),2))
pd.DataFrame([{k:v for k,v in r.items() if k not in('hs','ps')} for r in rows]).to_csv('dec/ks_runs.csv',index=False)
