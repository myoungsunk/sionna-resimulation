import pandas as pd, numpy as np; pd.set_option('display.width',250,'display.max_rows',300); O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']; d=pd.read_csv('/home/user/w/v2/res/b7.csv.gz'); d['skew']=d['skew'].astype(str)
m=d.groupby(['speed','interval','skew','world','arm','drive'])[['head','xy','nees']].median().reset_index(); V=lambda v,T,k,w,a,c='head': m[(m.speed==v)&(m.interval==T)&(m['skew']==k)&(m.world==w)&(m.arm==a)].set_index('drive')[c].loc[O]
for c in('head','xy'): print(c); print(m.pivot_table(index=['interval','speed'],columns=['skew','arm','world'],values=c).round(2).to_string())
print(d.groupby('speed')[['skew_rms','km']].mean().round(3))
for T in(.3,3.):
    for v in(.02,.1,.3,.5):
        o=[]
        for w in('W1','W2'):
            a=V(v,T,'32 ms',w,'DR+range+s'); r=V(v,T,'32 ms','W1','DR+range'); e=r-a; o.append(dict(rise=(a-V(.02,T,'32 ms',w,'DR+range+s')).mean(),skew=(a-V(v,T,'0',w,'DR+range+s')).mean(),gain=e.mean(),n=int((e>0).sum()),gain0=(r-V(v,T,'0',w,'DR+range+s')).mean()))
        print(T,v,*[{k:round(float(x),2) for k,x in q.items()} for q in o],'HURTS',all(q['rise']>1 for q in o),'SKEW',all(q['skew']>.5 for q in o),'HELPS',all(q['gain']>0 and q['n']>=6 for q in o))
for w in('W1','W2'): print(w,'per drive +s / range at .5'); print(pd.DataFrame({'s .02':V(.02,.3,'32 ms',w,'DR+range+s'),'s .1':V(.1,.3,'32 ms',w,'DR+range+s'),'s .3':V(.3,.3,'32 ms',w,'DR+range+s'),'s .5':V(.5,.3,'32 ms',w,'DR+range+s'),'r .02':V(.02,.3,'32 ms','W1','DR+range'),'r .5':V(.5,.3,'32 ms','W1','DR+range')}).round(2).T.to_string())
