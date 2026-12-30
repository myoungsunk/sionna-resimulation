import pandas as pd,numpy as np
from pathlib import Path
x=np.linspace(-140,20,16001)
def fw(z,x0,w):return z-.95*w*np.logaddexp(0,(z-x0)/w)
grid=fw(x,-79.678,7.989)
def recal(fp,rx):
  u=np.interp(rx,grid,x)-2.697
  return fp+u-fw(u,-84.693,5.927)
if __name__=='__main__':
 a=pd.read_csv('input/ports.csv.gz')
 t=pd.read_csv('input/rt.csv')
 poses=pd.read_csv('input/poses.csv')
 t=t.merge(poses,left_on=['attempt','psi_deg'],right_on=['station','psi_deg'],validate='1:1')
 aa=a[(a.txn_ok==1)&(a.probe!='POLL')].merge(t[['station','rf_dir','pose_row']],left_on=['new_name','rf_dir'],right_on=['station','rf_dir'])
 def unc(z):return np.where(z<=-88,z,(z+88)/3.3334-88)
 aa=aa[np.isfinite(aa.fp_dbm)&np.isfinite(aa.rx_dbm)].copy()
 aa['db']=recal(unc(aa.fp_dbm),unc(aa.rx_dbm));aa['mw']=10**(aa.db/10)
 p=pd.read_csv('input/polarization.csv')
 aa=aa[aa.groupby(['pose_row','txn']).db.transform('count')==3]
 for var in ['db','mw']:
  z=aa.groupby(['pose_row','txn','route'])[var].mean().unstack().dropna()
  if var=='db':z=10**(z/10)
  r=((z.A-z.B)/(z.A+z.B)).rename('new').reset_index().merge(p,how='outer')
  print(var,len(z),len(p),len(r),r.isna().sum().to_dict(),(r.new-r.s).abs().quantile([0,.5,.9,.99,1]).to_dict(), r.iloc[0].to_dict())
  h=r.groupby('pose_row').new.mean()-poses.set_index('pose_row').s_PRIMARY
  print('pose',h.abs().quantile([.5,.9,1]).to_dict())
  if var=='db':
   assert len(z)==len(p)==len(r)==26090 and len(h)==895 and np.isfinite(h).all() and h.abs().max()<4e-6
