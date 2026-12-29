from pathlib import Path
import pandas as pd,numpy as np
p=Path(__file__).resolve().parent/'results'
s=pd.read_csv(p/'all_seeds.csv')
gr=['drive','seed']
assert (s.groupby(gr)[['init_x_m','init_y_m','init_yaw_rad','grid']].nunique()==1).all().all()
drives=s.drive.unique().tolist()
def route(n):
 return {'B':'Loop','c2orig':'Zigzag'}.get(n,n)
m=s.groupby(['drive','arm'],sort=False).median(numeric_only=True).drop(columns=['seed','init_x_m','init_y_m','init_yaw_rad'])
m.to_csv(p/'by_drive.csv')
agg=m.groupby(level=1,sort=False).mean().drop(columns=['grid'])
agg.to_csv(p/'by_arm.csv')
print(agg.round(4).to_string())
pairs=[('B','C'),('B','D'),('B','E'),('C','E'),('C','D'),('D','E'),('A','E'),('A','B'),('C0','E'),('B','C0'),('Cv','E'),('B','Cv'),('Dv','E'),('Dpool','E'),('Dflat','E'),('Dplus','E'),('EglobalOffset','E'),('B','Dv'),('B','Dflat'),('B','Dpool')]
allrows=[]; summary=[]; dlist=[]; tlist=[]
for met in ['heading_deg','xy_cm','rf_heading_deg','rf_xy_cm']:
 a=s.pivot(index=gr,columns='arm',values=met)
 wide=a.groupby(level=0).median().loc[drives]
 wide.to_csv(p/('drive_'+met+'.csv'))
 for i,j in pairs:
  diff=a[i]-a[j];w=diff.gt(0).groupby(level=0).sum()
  x=pd.DataFrame(dict(pre=wide[i],post=wide[j],paired=diff.groupby(level=0).median(),seeds_improved=w)).loc[drives]
  for k,b in x.iterrows():
   dlist.append(dict(drive=k,metric=met,contrast=i+'-'+j,**b.to_dict()))
  v=x.groupby(route,sort=False).mean()
  for lock,ss in [('logs8',x),('no_Loop_B',x.drop(index=['Loop','B'])),('routes6',v),('routes5_no_Loop',v.drop(index='Loop')),('no_Loop',x.drop(index='Loop'))]:
   av=ss.mean()
   summary.append(dict(metric=met,contrast=i+'-'+j,subset=lock,n=len(ss),pre=av.pre,post=av.post,delta=av.pre-av.post,reduction_pct=100*(1-av.post/av.pre),paired_median=ss.paired.median(),paired_min=ss.paired.min(),paired_max=ss.paired.max(),groups_positive=(ss.paired>0).sum(),seeds_positive=int(w.sum()) if lock=='logs8' else np.nan))
 for skip in drives:
  sub=wide.drop(skip)
  tlist.append(dict(metric=met,excluded=skip,**sub.mean().to_dict()))
 for key,b in a.iterrows():
  allrows.append(dict(metric=met,drive=key[0],seed=key[1],**{i+'-'+j:b[i]-b[j] for i,j in pairs}))
pd.DataFrame(allrows).to_csv(p/'paired_seeds.csv',index=False)
d=pd.DataFrame(dlist); d.to_csv(p/'paired_drives.csv',index=False)
y=pd.DataFrame(summary);y.to_csv(p/'contrasts.csv',index=False)
pd.DataFrame(tlist).to_csv(p/'leave_one_drive_out.csv',index=False)
print(y[(y.metric=='heading_deg')&(y.subset=='logs8')].round(4).to_string(index=False))
print(y[(y.metric=='xy_cm')&(y.subset=='logs8')].head(9).round(4).to_string(index=False))
print(y[(y.metric=='heading_deg')&(y.subset=='routes5_no_Loop')].head(7).round(4).to_string(index=False))
for metric in ['heading_deg','xy_cm']:
 print(d[d.metric==metric].pivot(index='drive',columns='contrast',values='paired').loc[drives,['B-C','B-D','B-E','C-E','D-E','B-Cv','Cv-E','Dv-E']].round(4))

