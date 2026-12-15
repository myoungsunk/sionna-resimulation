from pathlib import Path
import csv, json, math, hashlib, datetime as dt, shutil, collections
w=Path(__file__).resolve().parent
src=w/'gemini_cir_v3_output';out=w.parent/'outputs'/src.name
v2=out.parent/'gemini_cir_v2_output'
files=['01_measured_upperbound_v3_report.json','02_r5_v3_station_summary.csv','03_measured_angle_templates.csv']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def reject(x):raise ValueError(x)
def js(p):return json.loads(p.read_bytes(),parse_constant=reject)
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def valid(rr,ex):
    assert all(None not in r and all(v and (k in ex or math.isfinite(float(v))) for k,v in r.items()) for r in rr)
j=js(w/'v3_manifest.json');j['managed_run']=js(w/'v3_process_completion.json')
assert j['managed_run']['exit_code']==0 and j['managed_run']['creator']==j['run_id'] and j['code']==sha(w/'cir_measured_upperbound_v3.py')
assert sorted(s.name for s in src.iterdir())==files
report=js(src/files[0]);R=report['measured_v3'];S=report['simulation_ffd_eq_mp']
assert set(S)=={'R2_aB_m45','R5_aA_m45'}
prior=js(v2/'01_tracks_134_v2_report.json')
for name,N in [('R2_aB_m45',979),('R5_aA_m45',1415)]:
    assert S[name]['n_frames']==N
    for key in ['vs_s_los','vs_s_los_band']:
        v=S[name][key];assert len(v)==3 and all(t['n']==N for t in v.values())
        assert v['baseline_30pct']==prior['track1_v2_simulation'][name][key]['baseline_30pct_tap']
ref='PRIMARY_rebuilt'
r5=R['r5_methods'];c2=R['c2_methods']
assert len(r5)==11 and len(c2)==6
assert 0<R['r5_pose_coherence_factor_median']<=1
assert c2[ref]['res_rms_primary_sweep']==prior['track4_c2_driving']['methods'][ref]['model_res_rms_primary_sweep']
assert c2[ref]['jitter_rms_over_sqrt2']==prior['track4_c2_driving']['methods'][ref]['consec_jitter_rms_over_sqrt2']
for m,r in c2.items():
    assert all(math.isfinite(num) for key in ['res_rms_primary_sweep','res_rms_matched_sweep'] for num in r[key].values())
    assert all(math.isfinite(r[key]) for key in ['vs_PRIMARY_corr','vs_PRIMARY_bias','jitter_rms_over_sqrt2','jitter_mad_over_sqrt2'])
st=rows(src/files[1]);angles=rows(src/files[2])
valid(st,['method','station_id']);valid(angles,['station_id'])
rr=rows(w/'diag/R5_pose_PRIMARY.csv')
counts=collections.Counter(i['station_id'] for i in rr if i['eligible_recal']=='True')
assert len(st)==242 and len(counts)==22 and sum(counts.values())==895
assert {(i['method'],i['station_id']) for i in st}=={(m,k) for m in r5 for k in counts}
for m,row in r5.items():
    z=[i for i in st if i['method']==m]
    assert {i['station_id']:int(i['n_poses']) for i in z}==dict(counts)
    assert row['n_poses_used']==895 and row['n_stations']==22
    for k,lo,hi in [('near',0,.8),('mid',.8,2),('far',2,math.inf)]:
        sel=[i for i in z if lo<=abs(float(i['dx_m']))<hi]
        err=math.sqrt(sum(float(i['loso_rms'])**2*int(i['n_poses']) for i in sel)/sum(int(i['n_poses']) for i in sel))
        assert abs(row['sigma_loso'][k]-err)<5.001e-6
v2rows=rows(v2/'02_r5_v2_station_summary.csv')
old={i['station_id']:i for i in v2rows if i['method']==ref}
diff=max(abs(float(z[k])-float(old[z['station_id']][k])) for z in st if z['method']==ref for k in z if k not in ['method','station_id'])
assert diff<1.e-12
assert len(angles)==286 and {(r['station_id'],int(r['rel_tap'])) for r in angles}=={(k,t) for k in counts for t in range(-2,11)}
ad={i['station_id']:i for i in R['r5_station_pulse_shape_morphing']};assert set(ad)==set(counts)
for a in angles:
    row=ad[a['station_id']];assert row['theta_deg']==float(a['theta_deg']) and row['dx_m']==float(a['dx_m'])
    assert abs(math.degrees(math.atan2(abs(float(a['dx_m'])),1.568))-float(a['theta_deg']))<.051
    assert min(float(a[k]) for k in ['mag_A','mag_B','mag_absLow'])>=0
dmap={z['station_id']:float(z['dx_m']) for z in st if z['method']==ref}
offset={k:round(ad[k]['dx_m']-dmap[k],6) for k in ad if abs(ad[k]['dx_m']-dmap[k])>.0001}
out.mkdir(exist_ok=True,parents=True)
for n in files:
    if not (out/n).exists():shutil.copyfile(src/n,out/n)
    assert (src/n).read_bytes()==(out/n).read_bytes()
j['outputs']={n:dict(bytes=(out/n).stat().st_size,sha256=sha(out/n)) for n in files}
j['result']=dict(status='PASS',verified_at=dt.datetime.now(dt.timezone.utc).isoformat(),R5_methods=len(r5),stations=len(counts),poses=sum(counts.values()),C2_methods=len(c2),station_rows=len(st),angle_rows=len(angles),primary_station_max_diff_v2=diff,template_dx_minus_summary_dx_by_repeated_id_m=offset,checks='v2 simulation and measured baseline, complete CSV pair sets/finite values, angle profiles, zonal LOSO reconstruction, strict JSON, byte-for-byte outputs. Join tables on station_id. No claim of an empirical +15 dB gain or physically measured FFD.')
(w/'v3_verified.json').write_bytes(json.dumps(j,indent=2,ensure_ascii=False).encode('utf8'))
print(j['result']);print(j['outputs'])
