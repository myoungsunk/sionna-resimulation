from pathlib import Path
import json,csv,shutil,hashlib
import numpy as np,pandas as pd
w=Path('work/v4');o=w/'cir_v4_out';i=Path('outputs/CIR_v4_interface'); run=w/'ekf_input'
j=json.loads((o/'01_v4_extract_and_loso_report.json').read_bytes())
for k in ['r5_extraction','c2_extraction','causal_range_model']:print(k,j[k])
r=j['r5_26station_models']
assert r['eq5_source']=='upstream_archive_exact' and r['used_upstream_model'] and r['n_stations']==26
m=list(r['methods']);assert len(m)==6
assert j['r5_extraction']['n_txns']==26090 and j['r5_extraction']['n_probes_valid']==78270
assert j['r5_extraction']['primary_pose_repro_max_err']<1e-10 and j['c2_extraction']['primary_txn_repro_max_err']<1e-10
assert j['c2_extraction']['c2_common_valid_rows']==1407 and j['c2_extraction']['n_probes_valid']==4221
vals={}
for name,key,cols,count in [('station_model',['station'],['c0','a','b','e0','ea','eb'],26),('zone_table',['model','zone'],['loso_s_rms','sigma_p','R_ss','n_poses'],6)]:
 f=pd.read_csv(o/(name+'_v4.csv'))
 assert len(f)==count*6 and not f.duplicated(['calibration']+key).any() and set(f.calibration)==set(m)
 assert np.isfinite(f[cols]).all().all()
 a=f[f.calibration.eq('PRIMARY')].set_index(key).sort_index()[cols]
 b=pd.read_csv(i/'out'/(name+'_recal.csv')).query("calibration=='PRIMARY'").set_index(key).sort_index()[cols]
 assert a.index.equals(b.index)
 print(name,(a-b).abs().max().to_dict())
 vals[name]=(a-b).abs().max().to_dict()
 np.testing.assert_allclose(a,b,atol=1e-10,rtol=0)
 if name=='zone_table':
  assert f.kappa_s_sweep.gt(0).all() and np.isfinite(f.kappa_s_sweep).all()
  print(f.query("model=='M5'").pivot(index='calibration',columns='zone',values='loso_s_rms'))
  np.testing.assert_allclose(f.R_ss,f.loso_s_rms**2+f.sigma_p**2,atol=1e-13,rtol=0)
  assert f.n_poses.eq(f.zone.map(dict(near=215,mid=288,far=392))).all()
pt=pd.read_csv(o/'station_sweep_points_v4.csv')
assert pt.eligible_recal.sum()==895 and len(pt)==899 and not pt.duplicated(['station','rf_dir']).any()
for k in m:
 assert pt['s_'+k].notna().equals(pt.eligible_recal) and pt['packet_std_'+k].notna().equals(pt.eligible_recal)
 assert pt['s_'+k].abs().max()<=1
base=i/'inputs/ekf_export/rf_txn_C2.csv'
file='rf_txn_C2_v4.csv'
a=pd.read_csv(base)
b=pd.read_csv(o/file)
assert list(a)==list(b)[:34] and len(a)==len(b)==1524
pd.testing.assert_frame_equal(a[['txn','begin_us']],b[['txn','begin_us']],check_exact=True)
pd.testing.assert_frame_equal(b[['s_CURRENT','s_PRIMARY','s_common_valid']],pd.read_csv(i/'out/rf_txn_C2_recal.csv')[['s_CURRENT','s_PRIMARY','s_common_valid']],check_exact=True)
for k in m:
 assert b['s_'+k].notna().equals(a.ok.eq(True)) and b['s_'+k].abs().max()<=1
dif=a.compare(b.iloc[:,:34])
print('roundtrip',dif.shape, list(dif.columns))
assert set(dif.columns.get_level_values(0))<={'t_begin_wall_ns','t_begin_mono_ns'}
run.mkdir(exist_ok=True)
for n in ['station_model_v4.csv','zone_table_v4.csv']:shutil.copyfile(o/n,run/n)
def rows(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f))
bs=rows(base);ds=rows(o/file)
assert len(bs)==len(ds)==1525 and len(bs[0])==34
with (run/file).open('w',newline='',encoding='utf8') as f:
 csv.writer(f,lineterminator='\n').writerows([c+d[34:] for c,d in zip(bs,ds,strict=True)])
x=rows(run/file)
assert [row[:34] for row in x]==bs and [row[34:] for row in x]==[row[34:] for row in ds]
chk=pd.read_csv(run/file);pd.testing.assert_frame_equal(chk.iloc[:,:34],a,check_exact=True)
pd.testing.assert_frame_equal(chk.iloc[:,34:],b.iloc[:,34:],check_exact=True)
vals.update(csv_mismatches=len(dif),fields=list(set(dif.columns.get_level_values(0))),original_fields='Copied 34 original string fields after verifying keys. All 8 appended fields unchanged.',output_sha256={str(p.relative_to(w)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*o.glob('*'),*(run/f for f in [file,'station_model_v4.csv','zone_table_v4.csv'])]})
(w/'extraction_checked.json').write_text(json.dumps(vals,indent=2))
print('INPUT READY')

