from pathlib import Path
import pandas as pd,numpy as np
r=Path(__file__).resolve().parent
p=r/'results'
a=pd.read_csv(p/'baseline.csv').set_index('drive')
b=pd.read_csv(r/'score1s_eight_drives.csv').set_index('drive')
q=b.columns.drop('check_hist')
assert (a[q].apply(lambda col:col.map(lambda x: float('%.6g'%x)))==b[q]).all().all()
assert a['check_hist'].max()<1e-9 and a.grid.sum()==5545
s=pd.read_csv(p/'primary_seeds.csv')
assert len(s)==800 and not s.duplicated(['drive','arm','seed']).any()
assert s.groupby(['drive','seed'])[['grid','init_x_m','init_y_m','init_yaw_rad']].nunique().eq(1).all().all()
assert s.rej_s.max()==0 and s.rej_r.max()==0
g=s.groupby(['arm','drive'])[['heading_deg','xy_cm']].median().groupby('arm').mean()
np.testing.assert_allclose(g.heading_deg,[9.9588,8.0222,9.0273,4.8197,2.9396],atol=.00006)
np.testing.assert_allclose(g.xy_cm,[35.4675,27.5697,32.6273,15.7713,13.0283],atol=.00006)
x=s.pivot(index=['drive','seed'],columns='arm',values='heading_deg')
for l,ns,nr in [('B',147,8),('C',158,8),('D',129,7)]:
 d=x[l]-x['E']
 assert (d>0).sum()==ns and (d.groupby(level=0).median()>0).sum()==nr
k=pd.read_csv(p/'correction_by_seed.csv')
assert k.identity_error_deg.max()<1e-10 and k.groupby('drive').updates.first().sum()==18071
z=pd.read_csv(p/'rf_prediction.csv').pivot(index='drive',columns='arm',values='rmse_s')
assert (z.E<z.D).all() and (z.D<z.C).all()
j=pd.read_csv(p/'kernel_checks.csv')
assert j.max_abs_heading.max()<1e-10 and j.max_abs_position.max()<1e-10
print('Verified 144 reference fields, 800 primary runs, all primary contrasts and the E heading-update identity.')

