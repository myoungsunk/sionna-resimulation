from pathlib import Path
import zipfile, io, json, hashlib, csv, numpy as np, shutil
base=Path(__file__).resolve().parent
d=base/'diag'
o=base.parent/'outputs'
t=o/'CIR_text'
def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_bytes())
def dump(n,v):(d/n).write_bytes((json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode('utf8'))
def rows(p):return list(csv.DictReader(io.StringIO(p.read_text(encoding='utf-8-sig'))))
def csvout(p,ls):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(ls[0]));w.writeheader();w.writerows(ls)
meta=load(d/'diagnostic_checks.json')
interface=load(d/'interface_check.json')
assert meta['status']==interface['status']=='PASS'
bench=[]
for n,part in [('absorber_03',2),('reflection_02',1)]:
    src=rows(base/'ready'/'meas'/(n+'_sources.csv'))
    assert len(src)==17
    name=src[0]['path'].split('::')[0]
    p=next((base/'src'/'research').rglob(f'*PART{part}*.zip'))
    with zipfile.ZipFile(p) as outer:content=outer.read(name)
    assert {r['inner_zip_sha256'] for r in src}=={sha(content)}
    with zipfile.ZipFile(io.BytesIO(content)) as q:
        for r in src:
            file,folder=r['path'].split('::')
            assert file==name
            data=q.read(folder+'run_manifest.json')
            m=json.loads(data)
            assert m['gt_distance_m']==float(r['gt_distance_m'])==1.040024
            assert int(r['session'])==int(m['session']) and r['label']==m['label']
            a=m['anchor_tx_power']
            bench.append(dict(dataset=n,source_id=r['source_id'],session=r['session'],label=m['label'],gt_distance_m=m['gt_distance_m'],gt_note=m['gt_note'],tx_level=a['level'],tx_step_db=a['step_db'],tx_gain_db=a['gain_db'],tx_reg=a['reg'],manifest_sha256=sha(data),inner_zip_sha256=sha(content)))
csvout(d/'bench_sessions.csv',bench)
print('sessions',len(bench),set(r['gt_note'] for r in bench))
p=Path('work/pose/SOURCE_MANIFESTS')
sc=p/'scene_f6/SCENE.json';pc=p/'POSE_MANIFEST.json'
scene=load(sc);pose=load(pc)
g=dict(measured_datasets=list(meta['results']),logical_control={'A':1,'B':0},logical_check='All received probes with a stored CIR passed ctrl, port_match and settled checks. Use repeat_port for the third slot.',
       physical_wiring_same_across_sets=None,polarization_A_deg=None,polarization_B_deg=None,
       null_meaning='Not established by the available records. Simulation polarization angles cannot identify the measured ports.',
       bench=dict(datasets=['absorber_03','reflection_02'],source='bench_sessions.csv from 34 run_manifest.json files. Join on (dataset,source_id,session).',
                  gt_distance_m=1.040024,distance_status='User supplied, not independently surveyed',tx_height_m=None,rx_height_m=None,
                  reflector_position_xyz_m=None,reflector_normal=None,reflection_excess_delay_s=None,meaning_of_25cm=None,
                  note='The 25 cm text is a dataset label. No reflector plane, excess delay or antenna height derived.'),
       corridor_model=dict(datasets=['C2','R5_sweep'],use='Model context only. Coordinates and assumptions are not an antenna wiring survey or bench geometry. Do not apply C2 trajectory translation to R5.',
          pose_data={'C2':'C2.csv: x_map_m, y_map_m, yaw_deg','R5_sweep':'R5_pose_PRIMARY.csv: x_m, y_m, psi_deg by source_id for matched sources. Retain station, rf_dir, nominal_deg and raw_sha256.'},
          scene_source_status=scene['status'],frame=scene['frame'],anchor=scene['anchor'],tag=scene['tag'],
          map={k:scene['map'][k] for k in ('left_wall_xy_m','right_wall_xy_m','ceiling_height_m','front_curtain_x_m')},
          model_assumptions=scene['model_assumptions'],C2_pose_manifest={k:pose[k] for k in ['rt_anchor_xyz_m','analysis_anchor_xy_m','horizontal_tag_offset_m','tag_z_m','coordinate_translation_m']},
          sources={'F6_RF_PACKAGE_MEASTRAJ_20261212/SOURCE_MANIFESTS/'+str(f.relative_to(p).as_posix()):sha(f.read_bytes()) for f in [sc,pc]}))
dump('geometry.json',g)
(d/'calibration').mkdir(exist_ok=True)
files='rx_indexed_correction.json bench_curve_fits.csv bench_medians.csv bench_fp_recompute.csv fit_bench_curves.py recal.py'.split()
refs=[]
for b,c in zip(['recal_b64.json','bench_b64.json'],meta['reference_commits']):
    for rec in load(base/b):
        n=rec['file'];path=rec['path'];src=base/'recal'/n
        a=src.read_bytes()
        assert hashlib.sha1(f'blob {len(a)}\0'.encode()+a).hexdigest()==rec['sha']
        assert sha(a)==meta['reference_sha256'][n]
        refs.append(dict(commit=c,path=path,git_blob=rec['sha'],sha256=sha(a),url=f'https://github.com/myoungsunk/sionna-resimulation/blob/{c}/{path}',included_as='calibration/'+n if n in files else None))
        if n in files:shutil.copyfile(src,d/'calibration'/n)
assert {s.name for s in (d/'calibration').iterdir()}==set(files)
dump('references.json',dict(files=refs,scope='Original calibration Python sources are references. They were not executed or refitted. fit_bench_curves.py needs the original in3, in4 and in5 sets. Curve parameters correct FP estimates using RX level. They are not validated as a complex I/Q gain or adopted as a filter change. See diagnostic_checks.json for the packaging self-check.'))
spec={'source':'Same frame_id, source_id, session and txn as the corresponding unpacked NPZ. Use sample/ for CIR_quickstart_128.zip, full/ for CIR_measured_IQ.zip. Raw captures use a different format.',
    'slot_axis':['A','B','repeat'], 'missing':'Mask absent slots with has_cir before computing. Unrecorded new integer diagnostics use -1, floating diagnostics use NaN. The original NPZ fields retain their own fill values.',
    'field_notes':{'fp_raw':'raw fixed-point FP_INDEX = 64 * fp_index in diagnostic NPZ only. In fit_bench_curves.py and bench_medians.csv fp_raw instead denotes uncorrected FP power (dBm).','f1,f2,f3':'FP_AMPL1, FP_AMPL2, FP_AMPL3 (per reception)','rxpacc':'RXPACC (per reception)','fp_dbm_uncorrected':'10*log10((f1**2 + f2**2 + f3**2)/rxpacc**2) - 113.77','rx_dbm_uncorrected':'10*log10(cir_pwr*131072/rxpacc**2) - 113.77. Cast integers to float64 before squaring or multiplying. 83 received R5 probes lack a finite RX level.','fp_dbm,rx_dbm':'Firmware estimate from uncorrected p in dBm: p + 2.3334*max(p + 88, 0).','fp_primary_dbm':'PRIMARY candidate in calibration/recal.py using fp_dbm_uncorrected and rx_dbm_uncorrected. C2 and R5 only.','cir_saturated_samples':'Reported count for a received CIR. Zero does not exclude RF compression, -1 means unavailable. No AGC register found in checked per-reception records.','primary_pose_row':'R5 only. Index into pose_row of R5_pose_PRIMARY.csv. -1 means there is no reference row. Check eligible_recal and s_PRIMARY as well.','primary_used':'Used for a published PRIMARY label. Independent of valid_pair and s_from_probe_csv selection.','s_primary_txn_rebuilt':'Recomputed only on primary_used. For R5 this is a component of the station-angle average, not a published per-frame label.','s_PRIMARY':'C2 NPZ and C2_txn_PRIMARY.csv have transaction values. R5_pose_PRIMARY.csv has station-angle values. Neither is same-frame LoS truth.'},
    'R5_aggregation':'For txn_ok and all three finite fp_primary_dbm, round each with Python round(float(v),4), average dBm within port, compute tanh((A-B)*ln(10)/20), average over transactions in the same matched source (>=15). Use the full data to reproduce published pose means.',
    'C2_aggregation':'For eligible transactions convert unrounded corrected dBm to mW first, average within each port and round (A-B)/(A+B) to 5 decimals.','arrays':{}}
for n in meta['results']:
    with np.load(d/'sample'/(n+'_diag.npz'),allow_pickle=False) as s,np.load(d/'full'/(n+'_diag.npz'),allow_pickle=False) as f:
        assert set(s.files)==set(f.files)
        spec['arrays'][n]={}
        for j,k in [(s,'start'),(f,'meas')]:
            with np.load(base/'ready'/k/(n+'.npz'),allow_pickle=False) as orig:
                for u in set(j.files)&set(orig.files):np.testing.assert_array_equal(j[u],orig[u])
        for key in f.files:
            a,b=s[key],f[key]
            np.testing.assert_array_equal(a,b[s['frame_id']]);assert a.dtype==b.dtype
            spec['arrays'][n][key]=dict(dtype=str(b.dtype),sample=list(a.shape),full=list(b.shape))
        ok=f['has_cir'];np.testing.assert_array_equal(f['fp_raw'][ok],64*f['fp_index'][ok])
        assert (f['cir_saturated_samples'][ok]==(0 if n in ['C2','R5_sweep'] else -1)).all()
        if n=='R5_sweep':
            r=rows(d/'R5_pose_PRIMARY.csv')
            idx=f['primary_pose_row']; valid=idx>=0
            np.testing.assert_array_equal(f['source_id'][valid],np.array([int(row['source_id']) for row in r])[idx[valid]])
            print(n,'no matched pose',sum(~valid),'qty FPs',ok.sum(),'noninteger',np.count_nonzero(f['fp_index'][ok]%1))
            for row in r:
                if row['s_PRIMARY']:
                    sel=(idx==int(row['pose_row']))&f['primary_used']
                    assert sel.sum()==int(row['n_transactions_common']) and abs(f['s_primary_txn_rebuilt'][sel].mean()-float(row['s_PRIMARY']))<1e-6
        print(n,len(f['frame_id']),len(s['frame_id']),len(s.files),'OK')
dump('diagnostic_schema.json',spec)
print('all sets match')

