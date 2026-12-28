import pandas as pd, numpy as np; pd.set_option('display.width',250,'display.max_rows',300); O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']; g=np.random.default_rng(1)
d=pd.read_csv('/home/user/w/v2/res/b2.csv.gz'); m=d.pivot_table(index=['cond','world','arm'],columns='drive',values='head')[O]; m['mean']=m.mean(axis=1); print(m.round(2).to_string()); x=d.pivot_table(index=['cond','world','arm'],columns='drive',values='xy')[O]; x['mean']=x.mean(axis=1); print(x.round(1).to_string()); print('ensemble NEES'); print(d.pivot_table(index=['cond','world','arm'],columns='drive',values='nees')[O].round(2).to_string())
W=d.set_index(['cond','drive','run','world','arm']); 
for v in('head','xy'):
    p=d.pivot_table(index=['cond','drive','run'],columns=['world','arm'],values=v)
    for ref in('DR+range','DR'):
        for c in('G1','G2','G3','G4'):
            for w in('W1','W2'):
                q=p.loc[c]; e=(q['W1',ref]-q[w,'DR+range+s']); t=e.groupby('drive').mean()[O]; b=t.to_numpy()[g.integers(0,8,(10000,8))].mean(1); lo,hi=np.quantile(b,[.025,.975]); r=pd.Series([t[['Loop','B']].mean(),t[['Zigzag','c2orig']].mean(),*t[['b_seam055','c2a','c2s','c2t']]]).to_numpy(); br=r[g.integers(0,6,(10000,6))].mean(1); rl,rh=np.quantile(br,[.025,.975]); pos=int((t>0).sum()); share=(e>0).groupby('drive').mean()[O]
                print(v,f'{ref} - (+s)',c,w,f'mean {t.mean():+.2f} [{lo:+.2f},{hi:+.2f}] routes [{rl:+.2f},{rh:+.2f}] positive {pos}/8 SIG {(lo>0 or hi<0) and max(pos,8-pos)>=7}',t.round(2).tolist(),'run share better',share.round(2).tolist())
