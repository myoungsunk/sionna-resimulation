"""CIR-DUAL-20261215. Rebuild two archived S3 inputs, with same-pose LoS targets.
Pass the rf_github_20261211 directory and output directory as the two optional arguments.
"""
import csv,datetime as dt,hashlib,json,sys,os,platform
from pathlib import Path
import numpy as np
from zipfile import ZipFile,ZIP_DEFLATED
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def stop():
    p=os.getenv('MANAGED_PROCESS_STOP_FILE')
    if p and Path(p).exists():sys.exit(2)
def save(path,arr):
    with ZipFile(path,'w',compression=ZIP_DEFLATED,compresslevel=2) as z:
        for k,v in arr.items():
            stop()
            with z.open(k+'.npy','w',force_zip64=True) as f:np.lib.format.write_array(f,np.asarray(v),allow_pickle=False)
    with np.load(path,allow_pickle=False) as q:
        assert set(q.files)==set(arr)
        for k,v in arr.items():np.testing.assert_array_equal(q[k],v,err_msg=k)
def write_csv(path,cols):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f);w.writerow(cols);w.writerows(zip(*cols.values(),strict=True))
def dump(path,d):
    path.write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False,default=lambda x:x.item())+'\n',encoding='utf8')
def utc():return dt.datetime.now(dt.timezone.utc).isoformat()
def manifest(script):
    return dict(question='CIR-DUAL-20261215',role='IMPLEMENTER',scope='Offline data conversion and self-check only',start_utc=utc(),
        python=sys.version.split()[0],numpy=np.__version__,platform=platform.system(),script=script.name,script_sha256=sha(script),
        governance_sha256={'COMMON_CONTRACT.md':'a5cca7d8a8d5f20f4a89ea9b6509da0b8d7506626aac4a47fa1d27891ff5ebdb','ROLE_IMPLEMENTER.md':'2380fb1fe7302870a6c2d825cc2e65a73e91138677e095b4e51db43ab9ea90da'},
        command='python -X utf8 '+script.name,results={})
def make(p,out):
    run=manifest(Path(__file__))
    audit=json.loads((p/'download_audit.json').read_bytes())
    orig={r['path']:r for r in audit['files']}
    packets=json.loads((p/'input_inventory_96.json').read_bytes())
    freqmeta=json.loads((p/'time_alignment_audit.json').read_bytes())['frequency_grid']
    packet_hash={e['rf']['path']:e['rf']['sha256'] for e in packets['conditions']}
    freqs=np.load(p/'freqs_hz.npy',allow_pickle=False)
    assert sha(p/'freqs_hz.npy')==freqmeta['sha256']
    assert len(freqs)==257 and np.all(np.diff(freqs)==1950000) and freqs[0]==6250400000
    n=len(freqs); taps=4*n;Ts=1/(taps*1950000.)
    run.update(frequency_grid=freqmeta,source_repo='myoungsunk/sionna-resimulation',source_commit=audit['git_sha'],
        observation_py_sha256='95079dc044a31d94a1aa7f771fb0d59093d15571bcc4752167ad93e47837dbab',
        method='S3 TX0. Symmetric Hann across 257 frequencies, append 771 zeros, IFFT x 257. No noise. 30% of strongest branch peak amplitude. Common zero-based FP tap. s=(P1-P2)/(P1+P2). Native LoS uses its own detector on the archived shortest-path H.',
        pulse='pulse[0:] is the exact transform of H=1 on this grid, not separately measured RF.',
        Ts_s=Ts,B_Hz=float(np.ptp(freqs)),checks='Exact fp_index and pose_id. max abs error for s < 1e-12 and range < 1e-10 m. Entire saved NPZ read back and compared to arrays.')
    window=np.hanning(n)
    for case in ('R2_aB_m45','R5_aA_m45'):
        sources={}; info=dict(sources=sources);run['results'][case]=info
        def checked(filename):
            rec=orig[filename];assert sha(p/filename)==rec['sha256']
            sources[filename]=dict(sha256=rec['sha256'],url=rec['url'])
            return p/filename
        poses=json.loads(checked('rf_poses_'+case[:2]+'.json').read_bytes())
        data=dict(Ts_s=Ts,B_Hz=float(np.ptp(freqs)),frequency_hz=freqs,tap_time_s=Ts*np.arange(taps),
            pulse=np.fft.ifft(window,n=taps)*n,window=window,port_labels=np.array(['RX+45','RX-45']),tx_index=0,probe_gap_ms=0.)
        for lab,suf,prefix in [('full','','H_'),('los','_los','H_LoS_')]:
            name='packets/'+case+'_'+lab+'_rf.npz'; h=sha(p/name)
            assert h==packet_hash[name];sources[name]={'sha256':h}
            with np.load(p/name,allow_pickle=False) as ref:
                ids=ref['rf_pose_id'];N=len(ids)
                assert np.array_equal(ids,np.arange(N)) and np.array_equal(ref['rf_t'],ids*.2)
                assert len(set(ids))==N
                xyz=np.array([[poses[i]['x'],poses[i]['y'],poses[i]['yaw_body_deg']] for i in ids])
                np.testing.assert_allclose(xyz[:,:2],ref['gt'][:,:2],atol=1e-6,rtol=0)
                dyaw=np.deg2rad(xyz[:,2])-ref['gt'][:,2]
                assert abs(np.angle(np.exp(1j*dyaw))).max()<np.deg2rad(1e-5)
                if not suf:
                    data.update(frame_id=ids,pose_id=ids,t_s=ref['rf_t'],port_time_s=np.column_stack([ref['rf_t']]*2),
                      dt_B_minus_A_ms=np.zeros(N),gt_xy_yaw_rad=ref['gt'],anchor_xyz_m=ref['anchor_xyz'],robot_z_m=ref['robot_z_m'])
                else:
                    for k,other in [('pose_id','rf_pose_id'),('gt_xy_yaw_rad','gt'),('t_s','rf_t')]:
                        np.testing.assert_array_equal(data[k],ref[other])
                H=np.load(checked(prefix+case+'.npy'),mmap_mode='r',allow_pickle=False)
                assert H.shape==(len(poses),257,2,2) and np.isfinite(H).all()
                col=H[ids,:,:,0].transpose(0,2,1)
                cir=np.fft.ifft(col*window,n=taps,axis=2)*n
                assert np.isfinite(cir).all()
                mag=np.abs(cir);k=mag.max(axis=2).argmax(axis=1)
                best=mag[np.arange(N),k,:];fp=(best>=.30*best.max(axis=1)[:,None]).argmax(axis=1)
                power=mag[np.arange(N),:,fp]**2
                s=(power[:,0]-power[:,1])/power.sum(axis=1)
                np.testing.assert_array_equal(fp,ref['fp_tap'])
                err=np.max(np.abs(s-ref['z'][:,1]));dr=np.max(np.abs(fp*Ts*299792458-ref['z'][:,0]))
                assert err<1e-12 and dr<1e-10
                data.update({'cir'+suf:cir,'fp_index'+suf:ref['fp_tap'],'s'+suf:ref['z'][:,1],'range'+suf+'_m':ref['z'][:,0]})
                info[lab]=dict(raw_poses=len(H),frames=N,not_in_existing_timeline=len(H)-N,fp_mismatch=0,s_max_abs_error=err,range_max_error_m=dr)
        data['abs_error_before']=np.abs(data['s']-data['s_los'])
        colnames='frame_id pose_id t_s dt_B_minus_A_ms fp_index fp_index_los s s_los abs_error_before range_m range_los_m'.split()
        for part,idx in [('sim',slice(None)),('start',slice(0,128))]:
            folder=out/part;folder.mkdir(exist_ok=True,parents=True)
            fields={k:v[idx] if np.ndim(v)>0 and len(v)==N else v for k,v in data.items()}
            save(folder/(case+'.npz'),fields)
            write_csv(folder/(case+'.csv'),{k:fields[k] for k in colnames})
        print(case,info['full'],info['los'],flush=True)
    run['end_utc']=utc();run['status']='PASS'
    dump(out/'sim'/'simulation_checks.json',run)
if __name__=='__main__':
    here=Path(__file__).resolve().parent
    make(Path(sys.argv[1]) if len(sys.argv)>1 else Path('rf_github_20261211'),Path(sys.argv[2]) if len(sys.argv)>2 else here/'ready')
