from pathlib import Path
import json, csv, math, collections, shutil, hashlib, datetime as dt
import numpy as np
w=Path(__file__).resolve().parent
src=w/'gemini_cir_v2_output'
out=w.parent/'outputs'/src.name
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def reject(s):raise ValueError(s)
def check_cols(rr,fields):
    for v in rr:
        assert None not in v and all(math.isfinite(float(v[k])) for k in fields)
files='01_tracks_134_v2_report.json 02_r5_v2_station_summary.csv 03_c2_txn_methods.csv'.split()
assert sorted(p.name for p in src.iterdir())==files
j=json.loads((w/'v2_inputs.json').read_bytes())
assert sha(w/'cir_tracks_134_v2.py')==j['script_sha256']
q=json.loads((src/files[0]).read_bytes(),parse_constant=reject)
sim,b,r,c=[q[k] for k in ['track1_v2_simulation','track2_v2_power_templates','track3_v2_r5_sweep','track4_c2_driving']]
old=json.loads((w/'gemini_cir_output/02_tracks_123_report.json').read_bytes())
assert set(sim)=={'R2_aB_m45','R5_aA_m45'}
for name,res in sim.items():
    N=j['checks'][name+'.npz']['rows']
    assert res['n_frames']==N and len(res['vs_s_los'])==11 and set(res['vs_s_los'])==set(res['vs_s_los_band'])
    assert all(v['n']==N for k in ['vs_s_los','vs_s_los_band'] for v in res[k].values())
    assert abs(old['track1_simulation'][name]['methods']['baseline_30pct_tap']['mae']-res['vs_s_los']['baseline_30pct_tap']['mae'])<5.01e-6
assert b['edge_mode']=='physical_dBm_edges' and b['edges_dBm']==[-89,-86.5,-84] and sum(m['n_probes'] for m in b['bins'])==b['n_probes_total']
assert (r['n_rows_total'],r['n_primary_used'])==(29509,26090)
assert (c['n_rows_total'],c['n_primary_used'])==(1415,1407)
methods=set(r['methods'])
assert len(methods)==8 and methods==set(c['methods']) and 'CIR_pwradapt_5tap_rxcal' in methods
p=rows(w/'diag/R5_pose_PRIMARY.csv');ref=collections.Counter(row['station_id'] for row in p if row['eligible_recal']=='True')
assert len(ref)==22 and sum(ref.values())==895
st=rows(src/files[1])
assert len(st)==len(ref)*len(methods)==len(set((v['method'],v['station_id']) for v in st))==176
num='dx_m n_poses s0 eta psi0_deg h4_amp h6_amp rms_2psi loso_rms'.split()
check_cols(st,num)
for name,v in r['methods'].items():
    assert v['n_stations']==22 and v['n_poses_used']==895 and all(math.isfinite(k) for k in v['sigma_loso'].values())
    assert {row['station_id']:int(row['n_poses']) for row in st if row['method']==name}==dict(ref)
def sta(rr,key):return {v['station_id']:np.array([float(v[k]) for k in num]) for v in rr if v['method']==key}
prior=sta(rows(w/'gemini_cir_output/03_r5_station_summary.csv'),'CSV_s_PRIMARY')
new=sta(st,'PRIMARY_rebuilt')
st_err=max(float(np.max(abs(prior[k]-new[k]))) for k in ref)
assert st_err<1e-10
with np.load(w/'diag/full/R5_sweep_diag.npz',allow_pickle=False) as diag, np.load(w/'gemini_full/R5_sweep.npz',allow_pickle=False) as x:
    m=diag['primary_used'];idx=diag['primary_pose_row'][m];fp=np.round(diag['fp_primary_dbm'][m],4);rep=x['repeat_port'][m]
    a=np.where(rep==0,fp[:,[0,2]].mean(axis=1),fp[:,0])
    bb=np.where(rep==1,fp[:,[1,2]].mean(axis=1),fp[:,1])
    sv=np.tanh((a-bb)*math.log(10.)/20)
    errors=[abs(float(row['s_PRIMARY'])-float(np.mean(sv[idx==int(row['pose_row'])]))) for row in p if row['s_PRIMARY']]
    assert len(errors)==895 and max(errors)<1e-6
cc=rows(src/files[2])
assert len(cc)==1407 and len(set(v['txn'] for v in cc))==1407 and len(set(v['frame_id'] for v in cc))==1407
assert set(cc[0])==methods|{'frame_id','txn','s_PRIMARY_ref','dx_m','yaw_deg'}
check_cols(cc,cc[0].keys())
def col(k):return np.array([float(v[k]) for v in cc])
with np.load(w/'diag/full/C2_diag.npz',allow_pickle=False) as diag,np.load(w/'gemini_full/C2.npz',allow_pickle=False) as x:
    m=diag['primary_used']
    for k in ['txn','frame_id']:np.testing.assert_array_equal(x[k][m],col(k))
    np.testing.assert_array_equal(col('s_PRIMARY_ref'),diag['s_PRIMARY'][m])
    np.testing.assert_array_equal(col('PRIMARY_rebuilt'),diag['s_PRIMARY'][m])
    np.testing.assert_allclose(col('dx_m'),x['x_map_m'][m]-5.3586,rtol=0,atol=5.001e-6)
    np.testing.assert_allclose(col('yaw_deg'),x['yaw_deg'][m],rtol=0,atol=5.001e-5)
assert c['primary_repro_max_abs_err']==0
for name,v in c['methods'].items():
    assert v['n_valid']==1407
    assert abs(np.mean(abs(col(name)-col('s_PRIMARY_ref')))-v['vs_PRIMARY_mae'])<5.51e-6
    assert all(math.isfinite(f) for key in ['model_res_rms_matched_sweep','model_res_rms_primary_sweep'] for f in v[key].values())
out.mkdir(exist_ok=True,parents=True)
for name in files:
    if (out/name).exists():assert sha(out/name)==sha(src/name)
    else:shutil.copyfile(src/name,out/name)
    assert (out/name).read_bytes()==(src/name).read_bytes()
j['outputs']={name:dict(bytes=(out/name).stat().st_size,sha256=sha(out/name)) for name in files}
j['checks_done']=dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(),simulation='2x11 methods, dual references, frame coverage and prior baseline',templates=b['n_probes_total'],stations=len(ref),R5_rows=len(st),C2_rows=len(cc),R5_max_abs_error=max(errors),R5_primary_station_max_diff_vs_previous_table=st_err,C2_max_abs_error=c['primary_repro_max_abs_err'],zones=c['zone_counts'],csv_check='all row IDs, column sets, finite fields, PRIMARY and transaction MAEs, exact file copies',limits='C2 output is observation-level. Not an EKF run. Matrix Pencil uses baseline on exception and does not log fallback counts. No result adoption.')
(w/'v2_verified.json').write_bytes(json.dumps(j,indent=2,ensure_ascii=False).encode('utf8'))
print(j['outputs'],j['checks_done'])
