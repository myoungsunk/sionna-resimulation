import json,sys,hashlib
from pathlib import Path
import numpy as np,pandas as pd
import cir_purification_v5 as v
a=Path(__file__).resolve().parent
root=a.parent/'publish'/'research/cir_ekf_b_c2_20261215'
old=root/'work/v4/ekf_input'
e=a/sys.argv[1]
J=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r=J(e/'receipt.json')
assert r['completed']>r['started'] and r['input_manifest']==sha(a/'manifest.json')
for k,h in r['sha256'].items(): assert sha(e/k)==h
base=J(e/'01_v5_bench_r5_ekf_report.json')
assert base['methods']==list(v.METHODS)
assert base['r5_extraction']['n_probes_valid']==78270
b=base['bench_absorber_and_reflection']
assert set(b['absorber_P0_P8_linearity'])==set(v.METHODS)
assert all(row['n_P_steps']==9 for row in b['absorber_P0_P8_linearity'].values())
assert len(b['selfcals'])==3
print('Bench checks',b.keys(),[(k,y['n_fit']) for k,y in b['selfcals'].items()])
st=pd.read_csv(e/'02_v5_r5_station_summary.csv')
assert len(st)==182 and not st.duplicated(['method','station']).any() and set(st.method)==set(v.METHODS)
print('Station nulls',st.isna().sum().to_dict())
assert np.isfinite(st.select_dtypes('number')).all().all()
z=pd.read_csv(e/'zone_table_v5.csv')
assert len(z)==42 and set(z.calibration)==set(v.METHODS) and not z.duplicated(['calibration','zone','model']).any()
assert (z.groupby(['calibration','model']).n_poses.sum()==895).all()
assert np.isfinite(z.select_dtypes('number')).all().all()
np.testing.assert_allclose(z.R_ss,z.loso_s_rms**2+z.sigma_p**2,rtol=0,atol=1e-14)
stp=pd.read_csv(e/'station_sweep_points_v5.csv')
sel=stp.eligible_recal==True
assert sel.sum()==895
for name in v.METHODS:
 s=stp.loc[sel,'s_'+name]
 assert np.isfinite(s).all() and s.abs().max()<=1
record=dict(folder=e.name,sha256=r['sha256'],drive={},R5={})
for f,keys,cs in [('station_model',['station'],v.COEFFICIENTS),('zone_table',['model','zone'],['R_ss','loso_s_rms','sigma_p'])]:
 new=pd.read_csv(e/(f+'_v5.csv'));ref=pd.read_csv(old/(f+'_v4.csv'))
 for curr,orig in [('PRIMARY','PRIMARY'),('V4_Deconv_MP_indep','Deconv_MP_indep')]:
  df1=new[new.calibration==curr].set_index(keys).sort_index()[cs]
  df2=ref[ref.calibration==orig].set_index(keys).sort_index()[cs]
  assert df1.index.equals(df2.index)
  err=abs(df1-df2).max().max()
  print(f,curr,err)
  record['R5'][f+'_'+curr]=float(err)
  if curr=='PRIMARY':assert err<=1e-10
for run,n in [('B',2695),('C2',1407)]:
 d=pd.read_csv(e/f'rf_txn_{run}_v5.csv')
 ref=pd.read_csv((old if run=='C2' else root/'work/v4b/run')/f'rf_txn_{run}_v4.csv')
 pd.testing.assert_frame_equal(d.iloc[:,:34],ref.iloc[:,:34],check_exact=True,check_dtype=False)
 val=d.s_common_valid
 assert val.sum()==n and val.equals(ref.s_common_valid)
 assert base['drives'][run]['extraction']['n_probes_valid']==n*3
 for m in v.METHODS:
  assert np.array_equal(d['s_'+m].notna(),val) and (d.loc[val,'s_'+m].abs()<=1).all()
 err=(d.s_PRIMARY-ref.s_PRIMARY).abs()
 err4=(d.s_V4_Deconv_MP_indep-ref.s_Deconv_MP_indep).abs()
 print(run,n,err.max(),err4.max(),(err4>0).sum())
 record['drive'][run]={'primary_max_abs':float(err.max()),'v4_max_abs':float(err4.max()),'v4_num_diff':int((err4>0).sum()),'valid_rows':n}
 assert err.max()==0
(a/'extract_check.json').write_text(json.dumps(record,indent=2))

