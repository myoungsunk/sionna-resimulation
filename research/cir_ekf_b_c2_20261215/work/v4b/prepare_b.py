from pathlib import Path
import sys,os,time,datetime,platform,hashlib,json,io,csv,shutil
import numpy as np,pandas as pd
v=Path(__file__).resolve().parent;w=v.parent;prev=w/'v4'
sys.path[:0]=[str(w),str(w/'recal'),str(prev)]
from make_sim import save,sha,dump,utc
import drive_recal as dr, recal
J=lambda f:json.loads(f.read_bytes())
ref=J(w/'ekf_refs/recal_manifest.json');prior=J(prev/'manifest.json')
stage=Path(os.path.expandvars(ref['source_paths']['baseline_stage']))
out=v/'run';out.mkdir(exist_ok=True)
j=dict(question='CIR-v4-B-loop-R13',role='IMPLEMENTER',scope='Historical B partial loop. Same 6 methods, R5 tables, 3 noise regimes and gate as C2. No tuning, no adoption. R2 primary comparison, box sensitivity.',run='ab2f442c-179c-4efb-b225-e79f4e15bcf7',start=utc(),python=sys.version,numpy=np.__version__,pandas=pd.__version__,upstream=prior['upstream'],input_lineage=prior['input_lineage'],governance=prior['governance'],commands=['python -B -X utf8 work/v4b/prepare_b.py','python -B -X utf8 work/v4b/extract_b.py'],stage=str(stage),preparation=sha(Path(__file__)),checksums={})
dump(v/'manifest.json',j)
for k,h in j['governance'].items():assert sha(Path.home()/'.codex/research-governance'/k)==h
def pin(f,h):
 d=sha(f);assert d==h,(f,d,h);j['checksums'][f.name]=d
for n,h in prior['checksums'].items():
 if n.startswith('stage/'):pin(stage/n[6:],h)
 if n.startswith('cir_v4_'):pin(prev/n,h)
 if n in ['absorber_03.npz','diag/full/absorber_03_diag.npz','diag/R5_pose_PRIMARY.csv','diag/calibration/rx_indexed_correction.json']:
  pin(w/n if n.startswith('diag/') else w/'gemini_full'/n,h)
for n,h in ref['upstream_data_pins'].items():
 if n.startswith('B/') or n=='ekf_export/rf_txn_B.csv':
  b=(stage/'inputs'/n).read_bytes()
  assert h in [hashlib.sha256(b).hexdigest()]+[hashlib.sha1(f'blob {len(u)}\0'.encode()+u).hexdigest() for u in (b,b.replace(b'\r\n',b'\n'))],n
  j['checksums']['stage/inputs/'+n]=hashlib.sha256(b).hexdigest()
for n in ['station_model_v4.csv','zone_table_v4.csv']:
 p=prev/'ekf_input'/n
 pin(p,J(prev/'extraction_checked.json')['output_sha256'][str(p.relative_to(prev))])
 shutil.copyfile(p,out/n)
for n in ['drive_recal.py','recal.py']:pin(w/'recal'/n,ref['file_receipts'][n]['sha256'])
for n in ['ekf_recal_summary.csv','drive_residuals_recal.csv']:pin(w/'ekf_refs'/n,ref['file_receipts']['out/'+n]['sha256'])
ev,obs=dr.process('B',True)
assert ev['gate']=='PASS' and ev['common_s']==2695 and ev['missing_rx']==5 and ev['successful_two_port']==2700
p=v/'rf_txn_B_recal.csv'
with p.open('w',encoding='utf8',newline='') as handle:
 wr=csv.DictWriter(handle,fieldnames=list(obs[0]));wr.writeheader();wr.writerows(obs)
pin(p,ref['file_receipts']['out/'+p.name]['sha256'])
j['recal']=ev
print('B baseline hash and clocks PASS',flush=True)
base=stage/'inputs/ekf_export/rf_txn_B.csv'
assert base.read_bytes().replace(b'\r\n',b'\n')==(dr.EXPORT/base.name).read_bytes().replace(b'\r\n',b'\n')
# Isolate the original exporter, binding its drive support to R13 B only.
sys.argv=[str(w/'make_measured.py'),str(w),str(v/'converted')]
import make_measured as mm
j['checksums']['make_measured.py']=sha(w/'make_measured.py')
j['checksums']['make_sim.py']=sha(w/'make_sim.py')
def bread(name):
 assert name=='B'
 for ix,(fn,h) in enumerate(dr.RAW['B'][1].items()):
  raw=dr.RAW['B'][0]/fn
  buf=raw.read_bytes();assert hashlib.sha256(buf).hexdigest()==h
  mm.paths.append(dict(source_id=ix,path=fn,sha256=h))
  for event,data in mm.frames(buf):yield ix,event,data,None
def poses():
 p=mm.icp/'B/RF_MEASUREMENTS.csv'
 h,=[line.split(maxsplit=1)[0] for line in (mm.icp/'SHA256SUMS').read_text().splitlines() if line.split(maxsplit=1)[1]=='B/RF_MEASUREMENTS.csv']
 pin(p,h)
 rows=list(mm.csvrows(p.read_bytes()))
 d={int(r['txn']):r for r in rows};assert len(rows)==len(d)
 print('RF-measurement poses',len(rows));return d
mm.stream=bread;mm.c2pose=poses;mm.src=lambda n:base if n=='/rf_txn_C2.csv' else None
import inspect
source=inspect.getsource(mm.export).replace("c2=name=='C2'","c2=name=='B'")
assert "c2=name=='B'" in source
exec(compile(source,'<B input binding for make_measured.export>','exec'),vars(mm))
mm.export('B',2786)
p=v/'converted/meas/B.npz';j['checksums']['B.npz']=sha(p)
with np.load(p,allow_pickle=False) as f:x={k:f[k] for k in f.files if k!='iq'}
assert len(x['txn'])==len(set(x['txn']))==2772
m=x['has_cir'];seen=np.zeros_like(m)
d={k:x[k] for k in ('frame_id','source_id','session','txn','has_cir','rx_hw','ctrl','cir_slot','fp_index','rxpacc','fp_dbm','cir_crc')}
ints='f1 f2 f3 std_noise fp_raw cir_pwr cir_saturated_samples'.split()
floats='rx_dbm fp_dbm_uncorrected rx_dbm_uncorrected'.split()
for k in ints:d[k]=np.full(m.shape,-1,np.int32)
for k in floats:d[k]=np.full(m.shape,np.nan)
for i,(fid,o,raw,meta) in enumerate(bread('B')):
 assert (fid,o['session'],o['txn'])==(x['source_id'][i],x['session'][i],x['txn'][i])
 for rx in o['rx']:
  if not rx.get('received') or 'cir_samples' not in rx:continue
  slot={'A':0,'A1':0,'B1':1,'B':1,'B2':2,'A2':2}[rx['type']]
  assert m[i,slot] and not seen[i,slot]
  for k in ('rx_hw','ctrl','rxpacc','cir_crc','cir_slot'):assert int(rx[k])==x[k][i,slot]
  assert int(rx['fp_raw'])==x['fp_index'][i,slot]*64
  for k in ints:
   if rx.get(k) not in (None,''):d[k][i,slot]=int(rx[k])
  for k in floats:d[k][i,slot]=mm.val(rx.get(k))
  seen[i,slot]=True
assert np.array_equal(seen,m) and i+1==len(m)
with np.errstate(invalid='ignore',divide='ignore'):
 fp=10*np.log10(sum(d[k].astype(float)**2 for k in ('f1','f2','f3'))/d['rxpacc']**2)-113.77
 rx=10*np.log10(d['cir_pwr'].astype(float)*131072/d['rxpacc']**2)-113.77
 for k,y in [('fp_dbm_uncorrected',fp),('rx_dbm_uncorrected',rx)]:
  good=m & np.isfinite(d[k]);np.testing.assert_allclose(y[good],d[k][good],rtol=0,atol=1e-6)
 d['fp_primary_dbm']=recal.fp_recal(d['fp_dbm_uncorrected'],d['rx_dbm_uncorrected'])
 mask=x['txn_ok'] & m.all(1) & np.isfinite(d['fp_primary_dbm']).all(1)
 a=10**(d['fp_primary_dbm']/10)
 rr=x['repeat_port']
 A=np.where(rr==0,a[:,[0,2]].mean(1),a[:,0]);B=np.where(rr==1,a[:,[1,2]].mean(1),a[:,1])
 s=np.round((A-B)/(A+B),5)
base_df=pd.read_csv(v/'rf_txn_B_recal.csv');valid=base_df[base_df.s_common_valid]
assert mask.sum()==len(valid)==2695 and x['txn_ok'].sum()==2700
for k in ['begin_us','txn']:np.testing.assert_array_equal(x[k][mask],valid[k])
np.testing.assert_array_equal(s[mask],valid.s_PRIMARY)
d.update(primary_used=mask,s_PRIMARY=np.where(mask,s,np.nan),s_primary_txn_rebuilt=np.where(mask,s,np.nan))
save(v/'B_diag.npz',d)
j['checksums']['B_diag.npz']=sha(v/'B_diag.npz')
j['export']=mm.info['results']['B'];j['B_primary_max_abs_err']=float(abs(s[mask]-valid.s_PRIMARY).max())
j['valid_probes']=int(m[mask].sum());j['time_prepared']=utc();j['prepare_status']='PASS'
dump(v/'manifest.json',j)
print('B CIR and diagnostics ready',mask.sum(),j['valid_probes'])

