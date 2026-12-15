from pathlib import Path
import numpy as np, csv, json, datetime as dt, hashlib, re, math, shutil, collections
w=Path(__file__).resolve().parent
src=w/'gemini_cir_output';out=w.parent/'outputs'/'gemini_cir_output'
files='01_meta_and_cal_bundle.txt 02_tracks_123_report.json 03_r5_station_summary.csv 04_cir_waveforms_pack.csv'.split()
def read(p):return p.read_text(encoding='utf8')
def bad(s):raise ValueError(s)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
    with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def check_rows(data,cols):
    for r in data:
        assert None not in r and all(r.values())
        assert all(math.isfinite(float(r[k])) for k in cols)
j=json.loads((w/'gemini_run.json').read_bytes())
assert sorted(p.name for p in src.iterdir())==files
meta,rep,st,wave=[src/n for n in files]
text=read(meta)
paths=re.findall('^===== (.+) =====$',text,flags=re.M)
assert len(set(paths))==9 and 'TRUNCATED' not in text
assert text=='\n'.join('===== '+p+' =====\n'+read(w/'diag'/p)+'\n' for p in paths)
r=json.loads(read(rep),parse_constant=bad)
a,b,c=[r[k] for k in ['track1_simulation','track2_bench_diagnostics','track3_r5_sweep']]
assert len(a)==2
for n,count in [('R2_aB_m45',979),('R5_aA_m45',1415)]:
    assert a[n]['n_frames']==count and len(a[n]['methods'])==6 and {m['n'] for m in a[n]['methods'].values()}=={count}
    with np.load(w/'gemini_full'/(n+'.npz'),allow_pickle=False) as x:
        err=x['abs_error_before']
        assert abs(a[n]['methods']['baseline_30pct_tap']['mae']-err.mean())<1e-12
assert b['absorber_template']['n_used']>3000 and b['reflection_vs_absorber']['n_used']>3000
assert (c['n_rows_total'],c['is_sample_only'],c['n_primary_used'])==(29509,False,26090) and c['primary_pose_repro_max_abs_err']<1e-6
ms=c['methods']
assert len(ms)==9 and all(m['n_stations']==22 and m['n_poses_used']==895 and all(math.isfinite(q) for q in m['sigma_loso'].values()) for m in ms.values())
stations=rows(st);waves=rows(wave)
check_rows(stations,'dx_m n_poses s0 eta psi0_deg h4_amp h6_amp rms_2psi loso_rms'.split())
check_rows(waves,'rel_tap re im mag ref_mag'.split())
ids=collections.Counter(p['station_id'] for p in rows(w/'diag'/'R5_pose_PRIMARY.csv') if p['eligible_recal']=='True')
assert len(stations)==198 and len(set((v['method'],v['station_id']) for v in stations))==198
for m in ms:
    assert {v['station_id']:int(v['n_poses']) for v in stations if v['method']==m}==dict(ids)
sr={(v['method'],v['station_id']):v for v in stations}
np.testing.assert_allclose([[float(sr[(m,i)][k]) for i in ids for k in 's0 eta h4_amp h6_amp rms_2psi loso_rms'.split()] for m in ['CSV_s_PRIMARY']],[[float(sr[('PRIMARY_rebuilt',i)][k]) for i in ids for k in 's0 eta h4_amp h6_amp rms_2psi loso_rms'.split()]],rtol=0,atol=1e-12)
counts=collections.Counter(r['dataset'] for r in waves)
assert set(counts)==set(a)|{'absorber_03','reflection_02','R5_sweep'}
assert counts['absorber_03']==counts['reflection_02']==31 and counts['R5_sweep']==204
by=collections.defaultdict(list)
for r in waves:
    by[(r['dataset'],r['group'],r['port'])].append(int(r['rel_tap']))
for (n,g,p),values in by.items():
    assert values==list(range(*((-4,21) if n in a else (-2,15) if n=='R5_sweep' else (-6,25))))
for n in [*a,'R5_sweep']:
    with np.load(w/'gemini_full'/(n+'.npz'),allow_pickle=False) as x:
        fp=x['fp_index'];raw=x['cir'] if n in a else x['iq']
        for r in waves:
            if r['dataset']!=n:continue
            i=int(r['group'].split('_')[1]);port=int(r['port'] in ['P1_m45','B']);k=int(r['rel_tap'])+int(fp[i] if n in a else fp[i,port])
            val=raw[i,port,k%raw.shape[2]] if n in a else complex(*raw[i,port,k])
            assert abs(complex(float(r['re']),float(r['im']))-val)<1.e-6
        del raw
out.mkdir(exist_ok=True,parents=True)
for fn in files:
    if (out/fn).exists():assert (src/fn).read_bytes()==(out/fn).read_bytes()
    else:shutil.copyfile(src/fn,out/fn)
    assert (src/fn).read_bytes()==(out/fn).read_bytes()
j['files']={n:dict(bytes=(out/n).stat().st_size,sha256=sha(out/n)) for n in files}
j['outputs_check']=dict(timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),station_rows=len(stations),waveform_rows=len(waves),waveform_counts=counts,n_meta=len(paths),repro_max=c['primary_pose_repro_max_abs_err'],checks='Metadata roundtrip, strict JSON and counts, simulation baseline, matched PRIMARY and 22 station IDs, unique complete CSV, finite numbers, waveform group windows and simulation/R5 complex samples, byte-identical copy',warning='reflection_02 re/im encode A/B residual magnitudes. Matrix Pencil threshold selects 219 tones, not 255. No physical path identification or method validation.')
(w/'gemini_verified.json').write_bytes(json.dumps(j,ensure_ascii=False,indent=2).encode('utf8'))
print(j['files'],j['outputs_check'],sum(v['bytes'] for v in j['files'].values()))
