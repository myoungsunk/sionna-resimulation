import os,sys,json,hashlib,subprocess,zipfile,sqlite3,struct,shutil,ast
from pathlib import Path
import pandas as pd,numpy as np,scipy
import as_supplied as e
a=Path(__file__).resolve().parent
root=a.parent/'publish/research/cir_ekf_b_c2_20261215'
repo=a.parents[1]
f6=Path(os.environ["CIR_CAMPAIGN_ROOT"])
fus=f6/'fusion_fafb13_20261206'
raw=fus/'R30_RAW_UPLOAD_20261214/stage'
maps=fus/'MAP_REF_UPLOAD_20261214/stage/map_reference'
zpath=next((a.parent/'src').glob('*.zip'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sums(p,blob):
 b=(p/'SHA256SUMS').read_bytes()
 assert hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==blob
 return {l[66:]:l[:64] for l in b.decode().splitlines()}
def ck(p,h):
 assert sha(p)==h,p
 return h
def header_counts(db):
 with sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True) as c:
  def stamps(topic):
   return np.array([s*10**9+ns for s,ns in (struct.unpack_from('<iI',x[0],4) for x in c.execute('select substr(data,1,12) from messages where topic_id=(select id from topics where name=?) order by timestamp',(topic,)))])
  i,o=stamps('/imu'),stamps('/odom')
  agree=np.intersect1d(i,o)
  assert np.all(np.diff(i)>0) and np.all(np.diff(o)>0)
  return [len(i),len(o),len(agree)]
def main():
 sm=sums(raw,'8395d89f5328e998c986c9c3b98a5bb3be5d69bd')
 mm=sums(maps,'fb5a28e65413856039f9a511206ce284f068fb7a')
 mf=json.loads((a/'manifest.json').read_bytes())
 ck(a/'as_supplied.py',mf['supplied_sha256'])
 ck(fus/'MAP_REFERENCE_R30_20261214/mapref.py',mm['tools/mapref.py'])
 inputs={'R30_SHA256SUMS':sha(raw/'SHA256SUMS'),'map_SHA256SUMS':sha(maps/'SHA256SUMS'),zpath.name:ck(zpath,'e0dfe034ba89efdf9fd4431300829d4cfcc762fcc912fa85fd8094f52ffed5f0')}
 vm=json.loads((a.parent/'v5/manifest.json').read_bytes())
 for k,h in vm['inputs'].items():
  if k.startswith('stage/') or 'absorber_03' in k or 'rx_indexed_correction.json' in k:
   inputs[k]=ck(root/k,h)
 old=a.parent/'v5/extract-1'
 frozen=a/'frozen';frozen.mkdir(exist_ok=True)
 h_old=json.loads((a.parent/'v5/extract_check.json').read_bytes())['sha256']
 for name in ['station_model_v5.csv','zone_table_v5.csv','01_v5_bench_r5_ekf_report.json']:
  ck(old/name,h_old[name]);src=old/name
  if name.endswith('json'):
   src=repo/'outputs/cir_v5_out'/name
   ref=json.loads(src.read_bytes())
   for k in ['template','bench_absorber_and_reflection','r5_extraction']:
    assert ref[k]==json.loads((old/name).read_bytes())[k]
   assert ref['r5_extraction']['scale_cir_to_reg']==1.008314
  shutil.copyfile(src,frozen/name)
  inputs['frozen/'+name]=sha(frozen/name)
 runs={}
 plan={}
 sys.path.insert(0,str(a.parent/'publish/research/awpl_meas_ekf_bc2_20261211/rs'))
 import r2derive
 disc=e.discover_r30_rfb5_pieces(zpath)
 assert set(disc)==set(e.DEFAULT_R30_RUNS)
 cuts={'b_loop3':5,'b_seam055':5,'c2a':1,'c2orig':1,'c2s':1,'c2t':2}
 with zipfile.ZipFile(zpath) as z:
  for r in e.DEFAULT_R30_RUNS:
   short=r[4:]; k=short+'_rf'; end=cuts[short]
   csv='ekf_export/rf_txn_'+k+'.csv'; db=k+'/collection/rosbag/rosbag_0.db3'
   plan[r]=dict(stage_run=k,base_csv=str(raw/csv))
   for n in [db,csv,k+'/events.jsonl',k+'/collection/capture/rf_stream/route_001/clock_fit.json','ekf_export/bagread.py']:
    inputs['r30/'+n]=ck(raw/n,sm[n])
   ns=header_counts(raw/db)
   S=r2derive.step_start_events(str(raw),k)
   x=pd.read_csv(raw/csv);ok=x.loc[x.ok==True]
   assert x.shape[1]==34 and x.txn.is_unique and ok.begin_us.notna().all() and np.all(np.diff(ok.t_begin_mono_ns)>0)
   io=[]
   for n in disc[r]:
    blob=z.read(n); h=hashlib.sha256(blob).hexdigest()
    assert h==sm[k+'/collection/capture/'+n.split('/'+r+'_rf/')[1]]
    inputs[n]=h
    io.append(n)
   if short!='b_seam055':
    path='trajectories/'+short+'_no_curtain.csv'
    inputs[path]=ck(maps/path,mm[path])
    d=pd.read_csv(maps/path);assert d.fit_accepted.eq(1).all()
    d=d[['t_mono_s','x_m','y_m','yaw_rad','rms_m','x_facing']].copy()
   else:
    path='map-1/seam.json'
    inputs[path]=ck(a/path,json.loads((a/'map-1/receipt.json').read_bytes())['sha256']['seam.json'])
    j=json.loads((a/path).read_bytes());assert j['scans']==j['fitted'] and j['map_x_max_m']==11.5
    d=pd.DataFrame([(round(q['t_mono'],6),*[round(v,5) for v in q['ref']],round(q['rms'],5),q['x_facing']) for q in j['track']])
   d.columns=['t','x','y','yaw','rms','x_facing']
   assert np.isfinite(d.values).all() and np.all(np.diff(d.t)>0)
   d.yaw=np.unwrap(d.yaw)
   tx=ok.t_begin_mono_ns*1e-9
   outside=int(np.sum((tx<d.t.min())|(tx>d.t.max())))
   d.to_csv(a/(k+'_map.csv'),index=False)
   r2=round(S[end+1],3)
   info=dict(stage_run=k,alignment_end_step=end,r2_mono=r2,p01_mono=max(float(tx.min()),float(d.t.min()))-.5,first_departure=round(S[1],3),n_rows=len(x),ok=len(ok),clock_checks=json.loads((raw/k/'collection/capture/rf_stream/route_001/clock_fit.json').read_bytes())['acceptance'],imu_odom_shared=ns,ref_input=path,ref_sha256=sha(a/(k+'_map.csv')),n_scans=len(d),min_x_facing=int(d.x_facing.min()),max_rms_m=float(d.rms.max()),outside=outside,rfb5=io)
   print(k,len(x),len(ok),ns,'R2',r2,'outside',outside,'first positions',[(round(float(np.interp(S[i],d.t,d.x)),2),round(float(np.interp(S[i],d.t,d.y)),2)) for i in range(1,6)])
   runs[r]=info
 (a/'mapping.json').write_text(json.dumps(plan,indent=2))
 lock=dict(inputs=inputs,runs=runs,setup=sha(Path(__file__)),mapping=sha(a/'mapping.json'),numpy=np.__version__,scipy=scipy.__version__,pandas=pd.__version__,python=sys.version,clock='Pi monotonic, R2 from earliest DEPARTURE/MOTION after alignment; P01 per common_rs.bases. No R1 specified for R30.',source='Frozen R5 scale, no R30 tuning; original P001 body frame from no-curtain map, no R13 LiDAR yaw shift.')
 (a/'lock.json').write_text(json.dumps(lock,indent=2))
if __name__=='__main__':main()


