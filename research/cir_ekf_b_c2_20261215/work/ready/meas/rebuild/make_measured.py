"""CIR-DUAL-20261215 | Offline export of paired I/Q from read-only Git and Git LFS files.
Usage: python make_measured.py [INPUT_ROOT] [OUTPUT_ROOT] [C2_ICP_DIRECTORY]
INPUT_ROOT contains source.json and src/ with the paths in it. See measured_checks.json.
"""
from make_sim import *
import io,zipfile,collections,struct,zlib,math
here=Path(__file__).resolve().parent
root=Path(sys.argv[1]) if len(sys.argv)>1 else here
out=Path(sys.argv[2]) if len(sys.argv)>2 else here/'ready'
icp=Path(sys.argv[3]) if len(sys.argv)>3 else here/'pose'
dest=out/'meas';dest.mkdir(exist_ok=True,parents=True)
(out/'start').mkdir(exist_ok=True,parents=True)
info=manifest(Path(__file__));info['source_repo']='myoungsunk/sionna-resimulation'
sources=info['sources']={}
def src(s):
    p,= [k for k in source if k.endswith(s)]
    f=root/'src'/p;meta=source[p]
    assert sha(f)==meta['sha256'] and f.stat().st_size==meta['size']
    sources[p]=meta
    return f
source=json.loads((root/'source.json').read_bytes())
DTU=63897600000.
TS=1./998400000
def val(x):
    return float(x) if x not in (None,'') else np.nan
def csvrows(b):
    return csv.DictReader(io.StringIO(b.decode('utf-8-sig')))
def truth(v):
    return v in (True,'True','true','1',1)
W=struct.Struct('<IBBHIIII')
def frames(buf):
    pos=0
    while pos<len(buf):
        m,v,kind,h,seq,n,r,crc=W.unpack_from(buf,pos)
        assert m==0x35424652 and v==1 and h==24
        end=pos+h+n+r
        assert end<=len(buf)
        assert zlib.crc32(buf[pos+h:end],zlib.crc32(buf[pos:pos+20]))==crc
        b=pos+h
        if b'"RESULT"' in buf[b:b+min(n,150)]:
            obj=json.loads(buf[b:b+n])
            if obj.get('event')=='RESULT' and obj.get('role')=='tag':yield obj,buf[b+n:end]
        else: assert b'"RESULT"' not in buf[b:b+n]
        pos=end
def r5ref():
    db={}
    for e in csvrows(src('/rf_probes_r5.csv').read_bytes()):
        if e['cir_used']!='1':continue
        key=(int(e['rx_hw']),int(e['txn']),e['probe'])
        assert key not in db
        db[key]=(float(e['fp_dbm']),float(e['fp_index']),e['record_name'],e['rf_dir'])
    return db
def stream(name):
    if name=='C2':
        f=src('/tag_raw.rfb5'); paths.append(dict(source_id=0,path=str(f.relative_to(root/'src').as_posix())))
        for o,b in frames(f.read_bytes()):yield 0,o,b,None
    elif name=='R5_sweep':
        with zipfile.ZipFile(src('CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip')) as z:
            sums={r[66:]:r[:64] for r in z.read('SHA256SUMS.txt').decode().splitlines()}
            for fid,r in enumerate(csvrows(z.read('R5_station_sweep/INDEX.csv'))):
                stop()
                paths.append(dict(source_id=fid,**r))
                buf=z.read(r['path'])
                assert hashlib.sha256(buf).hexdigest()==sums[r['path']]
                for o,b in frames(buf): yield fid,o,b,r
    else:
        isabs=name=='absorber_03'
        f=src('PART2_of_2.zip' if isabs else 'PART1_of_2.zip')
        with zipfile.ZipFile(f) as z:
            sub='03/1.absorber-25 cm.zip' if isabs else '02/1. reflection-25 cm.zip'
            nested=z.read(sub);hexhash=hashlib.sha256(nested).hexdigest()
            assert hexhash==next(e['sha256'] for e in json.loads(z.read('manifest.json')) if e['filename']==Path(sub).name)
        with zipfile.ZipFile(io.BytesIO(nested)) as q:
            for fid,mp in enumerate(sorted(n for n in q.namelist() if n.endswith('/run_manifest.json'))):
                folder=mp.rsplit('/',1)[0]+'/'
                m=json.loads(q.read(mp))
                paths.append(dict(source_id=fid,path=sub+'::'+folder,inner_zip_sha256=hexhash,session=m['session'],label=m['label'],gt_distance_m=m['gt_distance_m']))
                assert m['gt_distance_m']==1.040024
                def records(n):return csvrows(q.read(folder+n+'.csv'))
                b=q.read(folder+'cir_iq.bin')
                index=collections.defaultdict(list)
                for e in records('rx_records'):
                    if int(e['cir_bytes']):
                        assert int(e['cir_bytes'])==3968 and truth(e['cir_crc_ok'])
                        assert int(e['session'])==m['session']
                        e.update(wire_cir_offset=int(e['cir_offset']),cir_samples=992)
                        index[int(e['txn'])].append(e)
                seen=set()
                for tx in records('transactions'):
                    if tx['role']!='tag':continue
                    txn=int(tx['txn'])
                    assert txn not in seen
                    seen.add(txn)
                    o=dict(session=m['session'],txn=txn,begin_us=int(tx['begin_us']),ok=truth(tx['ok']),rx=index.get(txn,[]),probe_sequence='ABA',config=m['config'])
                    yield fid,o,b,None
                assert set(index)<=seen
def c2pose():
    p='C2/RF_MEASUREMENTS.csv'
    hashes={v:k for k,v in (line.split(maxsplit=1) for line in (icp/'SHA256SUMS').read_text().splitlines())}
    assert sha(icp/p)==hashes[p]
    info['C2_ICP']={'source':'F6_RF_PACKAGE_MEASTRAJ_20261212/'+p,'sha256':hashes[p],'method':'Existing measured-trajectory ICP pose joined by txn, start time and s checked. No new truth reconstruction.'}
    return {int(e['txn']):e for e in csvrows((icp/p).read_bytes())}
def export(name,capacity):
    print('Processing',name,utc(),flush=True)
    global paths
    paths=[];c2=name=='C2';r5=name=='R5_sweep';bench=not (c2 or r5)
    data={}
    def init(key,dtype,fill,cols=0):
        data[key]=np.full((capacity,cols) if cols else capacity,fill,dtype=dtype)
    for key in ('session','txn','source_id','begin_us','repeat_port'):init(key,'i8',-1)
    for key in ('fp_index','fp_dbm'):init(key,'f8',np.nan,3)
    for key in ('rx_hw','tx_planned','esp_us','switch_us','rxpacc','cir_slot','ctrl','cir_crc'):init(key,'i8',-1,3)
    for key in ('has_cir','settled','port_match'):init(key,bool,False,3)
    for key in ('s_existing','s_from_probe_csv'):init(key,'f8',np.nan)
    init('sequence','U3','')
    init('txn_ok',bool,False)
    # Layout: first A, first B, repeat of the starting port.
    iq=np.zeros((capacity,3,992,2),dtype='<i2')
    if c2:
        rows={int(e['txn']):e for e in csvrows(src('/rf_txn_C2.csv').read_bytes())}
        poses=c2pose()
        for key in ('t_begin_mono_ns','t_begin_wall_ns'):init(key,'i8',-1)
        for key in ('x_map_m','y_map_m','yaw_deg','x_lidar_csv_m','y_lidar_csv_m'):init(key,'f8',np.nan)
        init('icp_status','U32','')
    if r5:
        db=r5ref();nref=len(db)
        for key in ('angle_deg','measured_x','measured_y','measured_yaw'):init(key,'f8',np.nan)
        init('r5_csv_matched',bool,False,3)
        init('fp_dbm_csv','f8',np.nan,3)
    seen=set();modes=set();count=0
    for i,(fid,o,b,row) in enumerate(stream(name)):
        seq=o['probe_sequence']
        assert seq in ('ABA','BAB'),seq
        cfg=o['config']
        modes.add((cfg['mode'],cfg['probe_gap_us'],cfg['rate_kbps'],cfg['preamble'],cfg['period_us'],cfg['switch_us']))
        tx=o['txn'];key=(fid,o['session'],tx)
        assert key not in seen,key
        seen.add(key)
        data['sequence'][i]=seq;data['txn_ok'][i]=truth(o['ok'])
        data['source_id'][i]=fid;data['repeat_port'][i]=int(seq[0]=='B')
        for k in ('session','txn','begin_us'):data[k][i]=int(o[k])
        if c2:
            t=rows[tx]
            assert t['probe_sequence']==seq and int(t['begin_us'])==o['begin_us']
            data['s_existing'][i]=val(t['s'])
            for k in ('t_begin_mono_ns','t_begin_wall_ns'):
                if t[k]:data[k][i]=int(t[k])
            for k in ('x','y'):data[k+'_lidar_csv_m'][i]=val(t[k+'_m'])
            if tx in poses:
                loc=poses[tx]
                assert abs(float(loc['t_mono_s'])*1e9-int(t['t_begin_mono_ns']))<1 and abs(float(loc['s_meas'])-float(t['s']))<1e-10
                for k in ('x_map_m','y_map_m','yaw_deg'):data[k][i]=float(loc[k])
                data['icp_status'][i]=loc['icp_pose_status']
        if r5:
            for k in ('angle_deg','measured_x','measured_y','measured_yaw'):data[k][i]=val(row[k])
        for e in o['rx']:
            if not truth(e['received']) or 'cir_samples' not in e:continue
            typ=e['type']
            j=(('A1','B','A2') if seq=='ABA' else ('A','B1','B2')).index(typ)
            assert int(e['ctrl'])==int(typ.startswith('A'))
            assert not data['has_cir'][i,j]
            assert int(e['cir_samples'])==992 and int(e['cir_slot'])==([0,1,2] if seq=='ABA' else [1,0,2])[j]
            off=int(e['wire_cir_offset']);a=b[off:off+3968]
            assert off>=0 and len(a)==3968 and zlib.crc32(a)==int(e['cir_crc'])
            vals=np.frombuffer(a,'<i2').reshape(992,2)
            if not bench:assert int(np.square(vals,dtype=np.int64).sum())==int(e['cir_energy'])
            iq[i,j]=vals;data['has_cir'][i,j]=True
            for k in ('fp_index','fp_dbm','rx_hw','tx_planned','esp_us','switch_us','rxpacc','cir_slot','ctrl','cir_crc'):
                data[k][i,j]=e[k]
            for k in ('port_match','settled'):data[k][i,j]=truth(e[k])
            assert abs(float(e['fp_index'])-int(e['fp_raw'])/64.)<1e-6
            if r5:
                match=db.pop((int(e['rx_hw']),tx,typ),None)
                if match:
                    fp,idx,station,rf=match
                    assert abs(idx-float(e['fp_index']))<1e-4 and abs(fp-float(e['fp_dbm']))<.00011,(fp,idx,e['fp_dbm'],e['fp_index'])
                    data['r5_csv_matched'][i,j]=True;data['fp_dbm_csv'][i,j]=fp
        count=i+1
    N=count
    assert len(modes)==1 and N>0,modes
    mode,gap,rate,plen,period,sw=next(iter(modes))
    assert gap==(8000 if bench else 32000)
    data={k:v[:N] for k,v in data.items()};iq=iq[:N]
    valid=data['has_cir'];pair=valid[:,:2].all(axis=1)
    A=data['repeat_port']==0
    def feature(p):
        power=10**(p/10.)
        means=power[:,:2].copy()
        repeat=np.isfinite(power[:,2])
        idx=np.where(repeat)[0];br=data['repeat_port'][idx]
        means[idx,br]=(means[idx,br]+power[idx,2])/2.
        return (means[:,0]-means[:,1])/(means[:,0]+means[:,1])
    s=feature(data['fp_dbm'])
    assert np.array_equal(np.isfinite(s),pair)
    p0,p1=data['fp_dbm'][:,:2].T
    data['s_pair_only']=np.tanh(np.log(10.)*(p0-p1)/20.)
    data['s_fp']=s;data['s']=data['s_existing'].copy() if c2 else s.copy()
    def dt_ms(key):
        v=data[key]
        diff=(v[:,1]-v[:,0]+(1<<39))%(1<<40)-(1<<39)
        return np.where(pair,diff*1e3/DTU,np.nan)
    delta=dt_ms('rx_hw');plan=dt_ms('tx_planned')
    assert np.max(abs(abs(plan[pair])-gap/1000))<.001
    assert np.max(abs(delta[pair]-plan[pair]))<.01
    assert np.all((delta[pair]>0)==A[pair])
    data.update(frame_id=np.arange(N),valid_pair=pair,complete_triplet=valid.all(axis=1),dt_B_minus_A_ms=delta,tx_dt_B_minus_A_ms=plan)
    info_case=dict(frames=N,matched_pairs=int(pair.sum()),complete_triplets=int(valid.all(axis=1).sum()),unpaired=int((~pair).sum()),
        stored_probes=int(valid.sum()),crc_checked=int(valid.sum()),source_count=len(paths),source_files_no_tag_result=len(paths)-len(set(data['source_id'])),
        sequence_counts=dict(collections.Counter(data['sequence'].tolist())),probe_gap_ms=gap/1000,abs_gap_ms_min_median_max=np.percentile(abs(delta[pair]),[0,50,100]).tolist(),mode=mode,rate_kbps=rate,preamble=plen,period_us=period,switch_config_us=sw)
    if c2:
        assert np.array_equal(np.isfinite(data['s']),pair)
        err=abs(data['s'][pair]-s[pair])
        assert np.max(err)<=.000005000001
        assert np.isfinite(data['x_map_m']).sum()==len(poses)
        info_case.update(s_max_abs_error_to_csv=float(err.max()),icp_joined=len(poses),csv_not_in_tag_results=len(rows)-N)
    elif r5:
        ok=(data['r5_csv_matched']==valid).all(axis=1)&pair
        data['s_from_probe_csv']=np.where(ok,feature(data['fp_dbm_csv']),np.nan)
        err=abs(data['s_from_probe_csv'][ok]-s[ok])
        info_case.update(csv_probes=nref,csv_matched=nref-len(db),csv_unused=len(db),unmatched_raw_probes=int(valid.sum())-nref+len(db),csv_verified_pairs=int(ok.sum()),s_probe_csv_max_abs_error=float(err.max()))
    else:
        assert valid.sum()==(5058 if name=='absorber_03' else 5086)
        data['gt_distance_m']=np.full(N,1.040024)
    print(name,info_case,flush=True)
    info['results'][name]=info_case
    # Lossless integer I/Q. Slots 0,1 are A and B, slot 2 is the repeated probe.
    data.update(iq=iq,probe_gap_ms=gap/1000,Ts_s=TS,B_Hz=499200000.,tap_time_s=np.arange(992)*TS,
        tick_s=1/DTU,port_labels=np.array(['A_ctrl1','B_ctrl0','repeat']),switch_config_us=sw)
    assert np.isfinite(data['fp_dbm'][valid]).all() and np.isfinite(data['fp_index'][valid]).all()
    sample=np.flatnonzero(data['complete_triplet']&data['txn_ok'])[:128]
    for part,idx in [('start',sample),('meas',slice(None))]:
        folder=out/part
        v={k:a[idx] if np.ndim(a)>0 and len(a)==N else a for k,a in data.items()}
        save(folder/(name+'.npz'),v)
        cols={k:v[k] for k in 'frame_id source_id session txn begin_us sequence valid_pair complete_triplet txn_ok dt_B_minus_A_ms tx_dt_B_minus_A_ms s s_pair_only'.split()}
        for k in ('t_begin_mono_ns','t_begin_wall_ns','x_map_m','y_map_m','yaw_deg','icp_status','angle_deg','s_from_probe_csv','gt_distance_m'):
            if k in v and (k!='s_from_probe_csv' or r5):cols[k]=v[k]
        for k in ('has_cir','rx_hw','esp_us','fp_index','fp_dbm','cir_slot'):
            for j,l in enumerate(('A','B','repeat')):cols[k+'_'+l]=v[k][:,j]
        write_csv(folder/(name+'.csv'),cols)
        ids=set(v['source_id'])
        with (folder/(name+'_sources.csv')).open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(paths[0]));w.writeheader()
            w.writerows(r for r in paths if part=='meas' or r['source_id'] in ids)
    print('Read-back PASS',name,utc(),flush=True)
    dump(dest/'measured_checks.json',info)
if __name__=='__main__':
    for n,cap in [('C2',1600),('absorber_03',2000),('reflection_02',2000),('R5_sweep',34000)]:export(n,cap)
    info['end_utc']=utc();info['status']='PASS';dump(dest/'measured_checks.json',info)
