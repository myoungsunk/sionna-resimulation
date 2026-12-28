import pandas as pd, numpy as np; from pathlib import Path
O=Path(__file__).parents[1]/'out'; pd.set_option('display.width',230); pd.set_option('display.max_columns',40); import sys; W=sys.argv[1:] or ['0','1']; a=pd.concat([pd.read_csv(O/f'arms48_{w}.csv.gz') for w in W])
c=a.groupby(['arm','family','block'],sort=False).mean(numeric_only=True).reset_index(); B=c.groupby(['arm','block'],sort=False)[['H1','fixed','G']].mean(); g0=B.loc['base'].G; L=[]
for k,x in B.groupby('arm',sort=False):
    d=x.G.droplevel(0)-g0; G=x.G.mean(); v='main' if G>=0 and (x.G>0).sum()>=4 else 'contributes' if d.mean()>=.25*abs(g0.mean()) and (d>0).sum()>=5 else 'no'
    L.append(dict(arm=k,H1=x.H1.mean(),fixed=x.fixed.mean(),G=G,blocks_pos=(x.G>0).sum(),dG=d.mean(),blocks_up=(d>0).sum(),verdict=v,**c[c.arm==k][['nees','nis','nisrej']].mean()))
T=pd.DataFrame(L); T.to_csv(O/'summary48.csv',index=False,float_format='%.4g'); print(T.round(3).to_string(index=False)); print(a[a.arm=='base'].groupby('rep').size().iloc[0],'x reps',a.rep.nunique())
print(c[c.arm.isin(['H1','base','noise','kACF'])].groupby('arm')[['t0','t1','t2','t3','t4']].mean().round(2))
P=c.pivot_table(index='arm',columns='family',values='G',sort=False).round(2); print(P.to_string()); print(c.pivot_table(index='arm',columns='block',values='G',sort=False).round(2).to_string())
q=pd.concat([pd.read_csv(O/f'inputs48_{w}.csv') for w in W]); print(q.groupby('family').mean(numeric_only=True).round(3).to_string()); print(q.groupby('block').mean(numeric_only=True).round(3).to_string()); print(q.mean(numeric_only=True).round(3).to_dict())
