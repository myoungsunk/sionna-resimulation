from common6 import *
from cir_purification_v6 import METHODS,MODELS,ZONES,COEFFICIENTS
c=a/'cal-2'
for k,h in read(c/'receipt.json')['sha256'].items():ck(c/k,h)
t=read(c/'01_v6_bench_r5_r13_r30_report.json')
print(t['r5_extraction'])
z=csv(c/'zone_table_v6.csv')
oldz=csv(old/'frozen/zone_table_v5.csv')
s=csv(c/'station_model_v6.csv')
olds=csv(old/'frozen/station_model_v5.csv')
assert z.shape[0]==42 and not z.duplicated(['model','zone','calibration']).any() and np.isfinite(z.select_dtypes('number')).all().all()
assert len(s)==182 and not s.duplicated(['station','calibration']).any()
for cm,om in refmet.items():
 for new,orig,sub,col in [(z,oldz,['model','zone'],['loso_s_rms','sigma_p','kappa_s_sweep']),(s,olds,['station'],COEFFICIENTS)]:
  l=new[new.calibration==cm].sort_values(sub)[col].to_numpy()
  r=orig[orig.calibration==om].sort_values(sub)[col].to_numpy()
  print(cm,col,np.max(abs(l-r)))
  if cm=='PRIMARY':np.testing.assert_allclose(l,r,atol=1e-12,rtol=0)
np.testing.assert_allclose(z.R_ss,z.loso_s_rms**2+z.sigma_p**2,rtol=0,atol=1e-12)
np.testing.assert_allclose(z.kappa_s_sweep,(1+z.c1_lag1_loso)/(1-z.c1_lag1_loso),rtol=0,atol=1e-12)
assert all(len(set(g.kappa_s_sweep))==1 and g.n_poses.sum()==895 for _,g in z.groupby(['calibration','model']))
zz=z[z.model=='M5'].pivot(index='calibration',columns='zone',values='loso_s_rms').loc[list(METHODS),list(ZONES)]
zz['k']=z[(z.model=='M5')&(z.zone=='near')].set_index('calibration').kappa_s_sweep
zz['ratio']=7.309*zz.k/zz.k.iloc[0]
print(zz.round(5))
save(a/'cal_checked.json',dict(cal=c.name,receipt=sha(c/'receipt.json'),metrics=zz.to_dict(),script=sha(Path(__file__))))
