import numpy as np,pandas as pd
from scipy.stats import spearmanr
from pathlib import Path
tab=Path(__file__).resolve().parent/'tables'
def r(n):return pd.read_csv(tab/(n+'.csv'))
def w(d,n):d.to_csv(tab/(n+'.csv'),index=False,float_format='%.12g')
def rho(a,b):return spearmanr(a,b).statistic
x=r('s3_windows')
assert (x.Jeff<=x.Jrot+1e-7).all() and (x.Jeff>=0).all()
g=x.query("seconds==30")
globalres=x.groupby(['model','seconds'])[['Jrot','Jeff','Jiid','Jkappa']].median().reset_index()
w(globalres,'s3_info_summary')
g=g[g.model!='B'].copy()
g['bound_deg']=np.rad2deg(np.sqrt(1/g.Jeff.clip(1e-20)))
g['mult_iid_over_corr']=g.Jiid/g.Jrot
g['corr_over_kappa']=g.Jrot/g.Jkappa
z=r('s6_reset_seeds')
for m in ['C','D','E']:z['gain_'+m]=z.B-z[m]
z['diffDE']=z.D-z.E
z=z.groupby(['drive','block']).median(numeric_only=True).reset_index()
u=r('s6_windows').query('seconds==30')
d=g.merge(z,on=['drive','block']).merge(u,on=['drive','block','model','seconds'],validate='one_to_one').merge(r('s5_motion'),on=['drive','seconds','block'])
d['reset_gain']=[t['gain_'+t['model']] for _,t in d.iterrows()]
w(d,'s6_combined')
t=d[d.model=='E']
print('E windows',len(t),'stats',t[['mult_iid_over_corr','corr_over_kappa','predicted','realized']].median())
print('ALL medians',g.groupby('model')[['Jeff','bound_deg']].median())
print('paired by window',z[['B','C','D','E','gain_C','gain_D','gain_E','diffDE']].median(),(z[['gain_C','gain_D','gain_E','diffDE']]>0).sum())
print('macro mean',z.groupby('drive').mean(numeric_only=True)[['B','C','D','E','gain_C','gain_D','gain_E','diffDE']].mean())
print('within log',t.groupby('drive').reset_gain.median())
rows=[]
for model in ['C','D','E']:
 for n,b in d[d.model==model].groupby('drive'):
  for factor in ['Jrot','Jeff','Jiid','predicted','rms_resid','abs_hp']:
   for target in ['reset_gain','paired_gain_deg','realized']:
    rows.append([model,n,factor,target,len(b),rho(b[factor],b[target])])
a=pd.DataFrame(rows,columns=['model','drive','factor','outcome','n','spearman'])
w(a,'s6_corr')
j=a[a.model=='E'].groupby(['factor','outcome']).spearman.agg(['median','mean','min','max',lambda v:sum(v>0)])
print('E corr',j.round(3))
print('E corr per drive',a[(a.model=='E')&(a.outcome=='reset_gain')].pivot(index='drive',columns='factor',values='spearman').round(3))
s=t.copy()
s['group']=s.groupby('drive').Jeff.transform(lambda v:pd.qcut(v,3,labels=False))
w(s.groupby(['drive','group'])[['Jeff','reset_gain','gain_D','diffDE','paired_gain_deg']].median().reset_index(),'s6_tertiles')
print(s.groupby(['drive','group'])[['Jeff','reset_gain','gain_D','diffDE','paired_gain_deg']].median().groupby('group').mean())
a=r('s4_joint')
w(a.groupby(['drive','model','weight','seconds','deg'])[['hit','gaussian_p','margin','distance2']].mean().groupby(['model','weight','seconds','deg']).mean().reset_index(),'s4_summary')
print('E5 vs 60',r('s4_summary').query("model=='E' and weight=='corr'")[['seconds','deg','hit','gaussian_p']].round(3).to_string(index=False))
keep=[]
for file in ['s7_synth','s7_mount','s7_select']:
 dat=r(file);key='policy' if file.endswith('select') else 'mount_deg'
 q=dat.groupby(['drive',key])[['head_deg','xy_cm']].agg('mean' if file=='s7_synth' else 'median').reset_index()
 q['type']=file;q['setting']=q[key].astype(str);keep.append(q[['type','setting','drive','head_deg','xy_cm']])
a=pd.concat(keep)
w(a,'s7_drives');w(a.groupby(['type','setting'])[['head_deg','xy_cm']].mean().reset_index(),'s7_summary')
print('motion type',t.assign(turn=t.omega_deg>=2).groupby('turn')[['Jeff','Jrot','mult_iid_over_corr','corr_over_kappa','reset_gain']].median())
print('number turns',(t.omega_deg>=2).sum())
print('no loop grouped',t[~t.drive.isin(['B','Loop'])][['Jeff','reset_gain']].median())
print('Jeff vs C', (g[g.model=='E'].Jeff.to_numpy()>g[g.model=='C'].Jeff.to_numpy()).sum(),(g[g.model=='E'].Jeff.to_numpy()>g[g.model=='D'].Jeff.to_numpy()).sum())
print('pos',r('s3_position').groupby('sigma_m')[['meanJ','median_ratio']].mean())
print('overall',r('s6_gain_seeds').groupby('drive').median().mean())
print('roll',r('s7_phase').groupby('mount_deg').mean(numeric_only=True).iloc[::9].round(3))
