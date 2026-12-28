import pickle,glob,numpy as np,pandas as pd
rows=[];kept={}
for f in sorted(glob.glob('/home/user/work/rv/dec/rvdec_*.pkl')):
    r=pickle.load(open(f,'rb')); i=r['info']; kept[(i['run'],i['K'],i['OFF'])]=r['kept']
    d=dict(run=i['run'],K=i['K'],OFF=i['OFF'],nA=i['nA'],nB=i['nB'],n_leg_all=i['n_leg_all'],n_txn_box=i['n_txn'],n_r=i['n_r'],t_box=i['t_box_rel'],dur=i['dur_s'])
    for a in ('H0','H1','H2'): d[a+'_h']=np.median(r['arms'][a]['head']); d[a+'_p']=np.median(r['arms'][a]['xy'])
    rows.append(d)
D=pd.DataFrame(rows).sort_values(['run','K','OFF']); D.to_csv('/home/user/work/rv/dec/dec_runs.csv',index=False)
pd.set_option('display.width',250); print(D.round(2).to_string(index=False))
# union check
for run in ('b_loop3_rf','C2'):
    full=kept[(run,1,0)]
    for K in (2,3,4,7):
        u=sum((kept[(run,K,o)] for o in range(K)),[])
        print(run,K,'union==orig',sorted(u)==full,'dups',len(u)-len(set(u)),'n',len(u),len(full))
S=D.groupby(['run','K']).agg(**{f'{a}_{m}_{s}':(f'{a}_{m}',s) for a in ('H0','H1','H2') for m in ('h','p') for s in ('median','min','max')},nr=('n_r','median'),ntx=('n_txn_box','median')).reset_index()
S.to_csv('/home/user/work/rv/dec/dec_summary.csv',index=False); print(S.round(1).to_string(index=False))
