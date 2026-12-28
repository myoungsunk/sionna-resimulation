import pandas as pd, numpy as np, sys; pd.set_option('display.width',250,'display.max_rows',300); O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']
if sys.argv[1]=='speed':
    d=pd.read_csv('/home/user/w/v2/res/b6_speed.csv.gz'); m=d.groupby(['speed','interval','world','arm','drive'])[['head','xy']].median().reset_index(); t=m.pivot_table(index=['speed','interval'],columns=['arm','world'],values='head'); print(t.round(2).to_string()); print(m.pivot_table(index=['speed','interval'],columns=['arm','world'],values='xy').round(1).to_string()); print(d.groupby(['speed','interval']).n.mean().unstack().round(0)); print('port skew rms s',d.groupby('speed')['skew'].mean().round(4).to_dict())
    for (v,T),q in m.groupby(['speed','interval']):
        z=q.pivot_table(index='drive',columns=['arm','world'],values='head').loc[O]; b=m[(m.speed==.02)&(m.interval==.3)].pivot_table(index='drive',columns=['arm','world'],values='head').loc[O]; o=[]
        for w in('W1','W2'): e=z['DR+range','W1']-z['DR+range+s',w]; o.append((round(e.mean(),2),int((e>0).sum()),round((z['DR+range+s',w]-b['DR+range+s',w]).mean(),2)))
        print(v,T,'gain over range (mean, n/8), change from base: W1',o[0],'W2',o[1],'HELPS',all(a>0 and n>=6 for a,n,_ in o),'LIMIT',all(c>1 for *_,c in o))
else:
    d=pd.read_csv('/home/user/w/v2/res/b6_body.csv.gz'); m=d.groupby(['dx','person','world','arm','drive'])[['head','xy']].median().reset_index(); print(m.pivot_table(index=['dx','person'],columns=['arm','world'],values='head').round(2).to_string()); print(d.groupby(['dx'])[['ds','blocked','rng_p95','excluded']].mean().round(3)); print(d.groupby(['drive','dx'])[['ds','blocked','rng_p95','excluded']].first().round(3).to_string())
    for x,q in m.groupby('dx'):
        z=q.pivot_table(index='drive',columns=['person','arm','world'],values='head').loc[O]
        for w in('W1','W2'): e=z['person','DR+range+s',w]-z['no person','DR+range+s',w]; h=z['person','DR+range','W1']-z['person','DR+range+s',w]; print(x,w,'rise with person %.2f (max %.2f)'%(e.mean(),e.max()),e.round(2).tolist(),'| gain over range with person %.2f %d/8'%(h.mean(),(h>0).sum()))
