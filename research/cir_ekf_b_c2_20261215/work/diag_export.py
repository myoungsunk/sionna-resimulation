"""CIR-DUAL-SCHEMA-20261215. Self-check on existing captures and archived labels only."""
import make_measured as mm
from make_sim import *
import collections, zipfile,io,math,shutil
base=Path(__file__).resolve().parent
stage=base/'diag'
work=base/'ready'
ref=base/'recal'
run=manifest(Path(__file__));run['question']='CIR-DUAL-SCHEMA-20261215'
run['scope']='No experiment or coefficient refit. Match raw received slots on source_id, session, txn, type, rx_hw and CIR CRC, compare labels to frozen CSV. Max allowed abs s deviation 1e-6. No new adoption.'
run['reference_commits']=['d74370a5bcdcb331b400d5a2402add79b313534d','75b7f65e8322135fc043e6b14058c37373e30b52']
run['reference_sha256']={p.name:sha(p) for p in ref.iterdir() if p.is_file()}
run['package_sha256']={n:sha(base.parent/'outputs'/n) for n in ('CIR_quickstart_128.zip','CIR_measured_IQ.zip')}
run['input_sha256']={s:sha(base/s) for s in ['make_measured.py','make_sim.py','source.json']}
def rows(p):
    with open(p,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def csvout(path,data):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def outarr(name,arr,idx):
    count=len(arr['frame_id'])
    assert len(set(arr['frame_id']))==count
    for key,inds in [('full',np.arange(count)),('sample',idx)]:
        p=stage/key;p.mkdir(exist_ok=True)
        f=p/(name+'_diag.npz')
        x={k:v[inds] for k,v in arr.items()}
        save(f,x)
        preview={}
        for k,v in x.items():
            if v.ndim==1:preview[k]=v[:3]
            elif v.ndim==2:
                for j,label in enumerate(['A','B','repeat']):preview[k+'_'+label]=v[:3,j]
        if key=='sample':write_csv(p/(name+'_diag_first3.csv'),preview)
def curve(fp,rx):
    a=json.loads((ref/'rx_indexed_correction.json').read_bytes())['params_sr0.05_sf0.05']
    def f(x,c,w,s):return x-(1-s)*w*np.logaddexp(0.,(x-c)/w)
    grid=np.linspace(-140.,20.,16001)
    est=np.interp(rx,f(grid,a['x0r'],a['wr'],a['sr']),grid)-a['k']
    with np.errstate(invalid='ignore'):
        return fp+ (est-f(est,a['x0f'],a['wf'],a['sf']))
def current(fp):return np.where(fp>-88,fp+2.3334*(fp+88),fp)
def sweep_s(vals,rep):
    x=np.array([[round(float(a),4) for a in r] for r in vals])
    means=x[:,:2].copy()
    ii=np.arange(len(rep))
    means[ii,rep]=.5*(x[ii,rep]+x[:,2])
    return np.tanh((means[:,0]-means[:,1])*math.log(10.)/20.)
def drive_s(vals,rep):
    x=np.power(10.,vals/10.);p=x[:,:2].copy()
    ii=np.arange(len(rep));p[ii,rep]=.5*(p[ii,rep]+x[:,2])
    return np.round((p[:,0]-p[:,1])/p.sum(axis=1),5)
def check_r5(x,res,arr):
    zfile=next((base/'src').glob('*.zip'))
    with zipfile.ZipFile(zfile) as z:h={s[66:]:s[:64] for s in z.read('SHA256SUMS.txt').decode().splitlines()}
    srcrows=rows(work/'meas/R5_sweep_sources.csv')
    byhash=collections.defaultdict(list)
    for r in srcrows:byhash[h[r['path']]].append(int(r['source_id']))
    db=rows(ref/'station_sweep_points_recal.csv')
    assert len(set(t['raw_sha256'] for t in db))==len(db)==899
    sid=x['source_id'];ok=x['txn_ok'];rep=x['repeat_port']
    assert np.all(x['complete_triplet'][ok])
    eligible=ok & np.isfinite(arr['fp_primary_dbm']).all(1)
    cur=sweep_s(current(arr['fp_dbm_uncorrected']),rep)
    pri=sweep_s(arr['fp_primary_dbm'],rep)
    arr['primary_pose_row']=np.full(len(sid),-1,dtype=np.int32)
    arr['primary_used']=np.zeros(len(sid),dtype=bool)
    arr['s_primary_txn_rebuilt']=np.full(len(sid),np.nan)
    verified=[];miss=[]
    for j,r in enumerate(db):
        fid,=byhash[r['raw_sha256']]
        sel=sid==fid;good=sel&eligible
        assert (ok&sel).sum()==int(r['n_transactions_current']) and good.sum()==int(r['n_transactions_common']),(fid,good.sum(),r)
        assert (good.sum()>=15)==bool(r['s_PRIMARY'])
        c=cur[sel&ok].mean()
        cc=abs(c-float(r['s_CURRENT']))
        assert cc<1.e-6,(fid,cc)
        rec=dict(pose_row=j,source_id=fid,**{k:r[k] for k in 'station station_id rf_dir psi_deg nominal_deg x_m y_m dx_m n_transactions_current n_transactions_common missing_rx_transactions eligible_recal s_CURRENT s_PRIMARY s_SENS raw_sha256'.split()},s_CURRENT_rebuilt=c,err_CURRENT=cc,s_PRIMARY_rebuilt='',err_PRIMARY='')
        arr['primary_pose_row'][sel]=j
        if r['s_PRIMARY']:
            val=pri[good].mean();err=abs(float(r['s_PRIMARY'])-val)
            assert err<1.e-6,(fid,err)
            arr['primary_used'][good]=True
            arr['s_primary_txn_rebuilt'][good]=pri[good]
            rec.update(s_PRIMARY_rebuilt=val,err_PRIMARY=err)
        else:miss.append([r['station'],r['rf_dir'],int(good.sum())])
        verified.append(rec)
    res.update(primary_reference_unit='station and angle (not per-frame)',poses=len(verified),primary_verified=sum(r['err_PRIMARY']!='' for r in verified),max_abs_error_PRIMARY=max(r['err_PRIMARY'] for r in verified if r['err_PRIMARY']!=''),max_abs_error_CURRENT=max(r['err_CURRENT'] for r in verified),primary_used_transactions=int(arr['primary_used'].sum()),no_label_under_15=miss)
    csvout(stage/'R5_pose_PRIMARY.csv',verified)
def check_c2(x,res,arr):
    records={int(r['txn']):r for r in rows(ref/'rf_txn_C2_recal.csv') if r['s_PRIMARY']}
    a=np.array([float(records[tx]['s_PRIMARY']) if tx in records else np.nan for tx in x['txn']])
    valid=np.isfinite(a)
    assert valid.sum()==len(records)==1407 and np.array_equal(valid,x['txn_ok'])
    assert all(int(records[tx]['begin_us'])==t for tx,t in zip(x['txn'][valid],x['begin_us'][valid]))
    p=drive_s(arr['fp_primary_dbm'],x['repeat_port'])
    err=float(abs(p[valid]-a[valid]).max())
    assert err<1.e-6
    arr['s_PRIMARY']=a;arr['primary_used']=valid;arr['s_primary_txn_rebuilt']=np.where(valid,p,np.nan)
    res.update(primary_reference_unit='transaction',primary_verified=int(valid.sum()),max_abs_error_PRIMARY=err)
    write_csv(stage/'C2_txn_PRIMARY.csv',dict(frame_id=x['frame_id'],txn=x['txn'],begin_us=x['begin_us'],s_CURRENT=x['s'],s_PRIMARY=a,s_PRIMARY_rebuilt=arr['s_primary_txn_rebuilt'],primary_used=valid))
def build(n):
    mm.paths=[]
    print(n,utc(),flush=True)
    with np.load(work/'meas'/(n+'.npz'),allow_pickle=False) as a:
        x={k:a[k] for k in a.files if k!='iq'}
    with np.load(work/'start'/(n+'.npz'),allow_pickle=False) as a:idx=a['frame_id']
    valid=x['has_cir'];N=len(valid)
    arr={k:x[k] for k in ('frame_id','source_id','session','txn','has_cir','rx_hw','ctrl','cir_slot','fp_index','rxpacc','fp_dbm','cir_crc')}
    ints='f1 f2 f3 std_noise fp_raw cir_pwr cir_saturated_samples'.split()
    floats='rx_dbm fp_dbm_uncorrected rx_dbm_uncorrected'.split()
    for k in ints:arr[k]=np.full(valid.shape,-1,dtype=np.int32)
    for k in floats:arr[k]=np.full(valid.shape,np.nan)
    agc=set();extracted=np.zeros_like(valid); seen=set()
    for i,(fid,o,raw,meta) in enumerate(mm.stream(n)):
        assert (fid,o['session'],o['txn'])==(x['source_id'][i],x['session'][i],x['txn'][i])
        agc.update(k for k in o if 'agc' in k.lower())
        for e in o['rx']:
            agc.update(k for k in e if 'agc' in k.lower())
            if not mm.truth(e['received']) or 'cir_samples' not in e:continue
            j={'A':0,'A1':0,'B1':1,'B':1,'B2':2,'A2':2}[e['type']]
            assert valid[i,j] and not extracted[i,j]
            for k in ('rx_hw','ctrl','rxpacc','cir_crc','cir_slot'):assert int(e[k])==x[k][i,j]
            assert int(e['fp_raw'])==x['fp_index'][i,j]*64
            assert float(e['fp_dbm'])==x['fp_dbm'][i,j]
            for k in ints:
                if e.get(k) not in (None,''):arr[k][i,j]=int(e[k])
            for k in floats:arr[k][i,j]=mm.val(e.get(k))
            extracted[i,j]=True
    assert i+1==N and np.array_equal(extracted,valid)
    assert np.all(arr['fp_raw'][valid]>=0)
    with np.errstate(divide='ignore',invalid='ignore'):
        p=10*np.log10(sum(arr[k].astype(float)**2 for k in ('f1','f2','f3'))/arr['rxpacc']**2)-113.77
        q=10*np.log10(arr['cir_pwr'].astype(float)*131072/arr['rxpacc']**2)-113.77
    errors={}
    for k,y in [('fp_dbm_uncorrected',p),('rx_dbm_uncorrected',q),('fp_dbm',current(p)),('rx_dbm',current(q))]:
        mask=valid&np.isfinite(arr[k]); assert np.all(np.isfinite(y[mask]))
        errors[k]=float(np.max(abs(y[mask]-arr[k][mask])))
    res=dict(rows=N,probes=int(valid.sum()),agc_keys=sorted(agc),fp_raw_64x_exact=True,rx_missing=int((valid&~np.isfinite(arr['rx_dbm_uncorrected'])).sum()),diagnostic_formula_max_abs_db=errors,reported_saturation_count_available=int((arr['cir_saturated_samples']>=0).sum()))
    print('formula checks',res,flush=True)
    assert max(errors.values())<1e-6
    if n in ('R5_sweep','C2'):
        arr['fp_primary_dbm']=curve(arr['fp_dbm_uncorrected'],arr['rx_dbm_uncorrected'])
        if n=='R5_sweep': check_r5(x,res,arr)
        else:check_c2(x,res,arr)
    run['results'][n]=res
    outarr(n,arr,idx)
    print('PASS',n,res,flush=True)
for name in ('absorber_03','reflection_02','C2','R5_sweep'):build(name)
run['source_capture_sha256']={k:v['sha256'] for k,v in mm.sources.items()}
run.update(status='PASS',end_utc=utc())
dump(stage/'diagnostic_checks.json',run)

