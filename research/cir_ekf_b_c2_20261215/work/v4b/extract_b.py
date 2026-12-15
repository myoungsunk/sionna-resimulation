from pathlib import Path
import json,ast,csv,sys,hashlib
import pandas as pd,numpy as np
v=Path(__file__).resolve().parent;w=v.parent;p=w/'v4';out=v/'run'
sys.path[:0]=[str(w),str(p)]
from make_sim import sha,dump,utc
J=lambda f:json.loads(f.read_bytes())
j=J(v/'manifest.json');m=J(p/'manifest.json');assert j['prepare_status']=='PASS'
ref=w.parent/'outputs/CIR_v4_interface'
for path,tag in [(w/'gemini_full/absorber_03.npz','absorber_03.npz'),(w/'diag/full/absorber_03_diag.npz','diag/full/absorber_03_diag.npz'),(w/'diag/calibration/rx_indexed_correction.json','diag/calibration/rx_indexed_correction.json'),(w/'diag/R5_pose_PRIMARY.csv','diag/R5_pose_PRIMARY.csv'),(p/'cir_v4_extract_and_fit.py','cir_v4_extract_and_fit.py')]:
 assert sha(path)==m['checksums'][tag]
import cir_v4_extract_and_fit as ext
r5=ref/'R5_range_direct_PRIMARY.csv'
assert sha(r5)==J(ref/'source_checks.json')['output_sha256'][r5.name]
baseline=J(p/'cir_v4_out/01_v4_extract_and_loso_report.json')
assert sha(p/'cir_v4_out/01_v4_extract_and_loso_report.json')==J(p/'checked_results.json')['sha256']['01_v4_extract_and_loso_report.json']
curve=ext.fit_causal_range_model(r5,pd.read_csv(w/'diag/R5_pose_PRIMARY.csv'))
assert {k:curve[k] for k in baseline['causal_range_model']}==baseline['causal_range_model']
tpl=ext.build_absorber_64_templates(w/'gemini_full',w/'diag')
pbs=[ext.prep_mp_passband(tb,L=tpl['L']) for tb in tpl['bins']]
lut=ext.build_causal_geom2p_lut(tpl,ridge=0.05)
params=ext.load_rx_params(w/'diag')
x=ext.load_pair(v/'converted/meas/B.npz');d=ext.align_diag_by_frame_id(x,ext.load_diag(v,'B',len(x['frame_id'])))
sel=np.flatnonzero(d['primary_used'])
rep_c2=x['repeat_port'][sel].astype(np.int64);has_c2=x['has_cir'][sel]
orig=Path(j['stage'])/'inputs/ekf_export/rf_txn_B.csv'
b=pd.read_csv(v/'rf_txn_B_recal.csv');use=b.s_common_valid;keep=b[use]
for k in ['txn','begin_us']:np.testing.assert_array_equal(x[k][sel],keep[k])
assert len(sel)==2695 and has_c2.all() and not keep.duplicated(['txn','begin_us']).any()
raw=keep.range_direct_m.to_numpy(float)
db,stats=ext.extract_6_methods_dbm(x,d,sel,raw,tpl,pbs,lut,curve,params)
t=ast.parse((p/'cir_v4_extract_and_fit.py').read_bytes())
func,=[node for node in ast.walk(t) if isinstance(node,ast.FunctionDef) and node.name=='_c2_agg']
exec(compile(ast.Module([func],[]),'<v4 same mW aggregation>','exec'))
sv={k:_c2_agg(db[k]) for k in ext.METHODS}
assert all(np.isfinite(y).all() and (abs(y)<=1).all() for y in sv.values())
np.testing.assert_array_equal(sv['PRIMARY'],keep.s_PRIMARY.to_numpy())
def rows(f):
 with f.open('r',encoding='utf-8-sig',newline='') as a:return list(csv.reader(a))
fixed=rows(orig);count=0
path=out/'rf_txn_B_v4.csv'
assert len(fixed)==2787 and len(fixed[0])==34
with path.open('w',encoding='utf8',newline='') as f:
 wr=csv.writer(f);wr.writerow(fixed[0]+['s_CURRENT']+['s_'+n for n in ext.METHODS]+['s_common_valid'])
 for idx,r in enumerate(fixed[1:]):
  if use.iat[idx]:
   assert int(r[0])==x['txn'][sel[count]] and int(r[5])==x['begin_us'][sel[count]]
   wr.writerow(r+[r[16]]+[sv[n][count] for n in ext.METHODS]+[True]);count+=1
  else:wr.writerow(r+['']*7+[False])
assert count==2695 and [r[:34] for r in rows(path)]==fixed
c=pd.read_csv(path);pd.testing.assert_frame_equal(c.iloc[:,:34],pd.read_csv(orig),check_exact=True)
for col in ['s_CURRENT','s_PRIMARY','s_common_valid']:pd.testing.assert_series_equal(c[col],b[col],check_exact=True)
assert np.all(c.filter(regex='^s_(?!common_valid)').notna().values==use.to_numpy()[:,None])
diag={}
for k,y in sv.items():
 dif=np.diff(y)[np.diff(x['txn'][sel])==1]
 diag[k]=dict(n_valid_joined=len(y),vs_PRIMARY_corr=float(np.corrcoef(y,sv['PRIMARY'])[0,1]),vs_PRIMARY_bias=float(np.mean(y-sv['PRIMARY'])),jitter_rms_over_sqrt2=float(np.sqrt(np.mean(dif**2)/2)),jitter_mad_over_sqrt2=float(np.median(abs(dif-np.median(dif)))*1.4826/np.sqrt(2)))
report={k:baseline[k] for k in ['causal_range_model','r5_extraction','r5_26station_models']}
report.update(run='B',route='R13 b_loop3, partial second lap',scope='Fixed v4 R5 tables reused byte for byte. B results only. Scale is a common per-run CIR normalization, as in C2. R2 and box are distinct start times.',r5_source='C2 v4 extraction / archived stage model + EQ5. Timing under r5_extraction refers to that run.',b_extraction=dict(stats,primary_txn_repro_max_err=0,b_csv_rows=len(b),b_common_valid_rows=count,ok_transactions=int(b.ok.eq(True).sum()),missing_rx_transactions=[int(z) for z in j['recal']['missing_rx_txns'].split()],invalid_range_n=int((~((raw>.5)&(raw<15))).sum())),b_pre_ekf_diagnostics=diag,inputs={'raw_sha256':j['recal']['raw_sha256'].split(' | '),'B.npz':j['checksums']['B.npz'],'B_diag.npz':j['checksums']['B_diag.npz'],'reference_recal':j['checksums']['rf_txn_B_recal.csv'],'stage_commits':j['upstream'],'lineage':j['input_lineage'],'fixed_R5_tables':{n:sha(out/n) for n in ['station_model_v4.csv','zone_table_v4.csv']}})
dump(out/'01_v4_extract_and_loso_report.json',report)
j['checksums'][path.name]=sha(path);j['checksums']['extract_b.py']=sha(Path(__file__))
j.update(extraction_end=utc(),extraction_status='PASS',range_sha256=sha(r5))
dump(v/'manifest.json',j)
print(report['b_extraction'])

