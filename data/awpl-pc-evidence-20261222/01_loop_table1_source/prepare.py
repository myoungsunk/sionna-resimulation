from pathlib import Path
import sys,os,json,hashlib,platform,datetime,tempfile,subprocess
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
W=D.parents[1]/'work'
stage=W/'publish/research/cir_ekf_b_c2_20261215/stage'
raw=Path(r'D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127\run3_fafb_20261128\fusion_fafb13_20261206\R30_RAW_UPLOAD_20261214\stage')
r30=W/'r30'
rec=W/'publish/research/awpl_rxlevel_recal_mw_20261213/out'
r5=D.parent/'AWPL_C6_figures/data'
files={}
def digest(p):
    with p.open('rb') as f: h=hashlib.file_digest(f,'sha256').hexdigest()
    files[str(p)]=h
    return h
def read(p):
    digest(p)
    return pd.read_csv(p)
def data(p):
    digest(p)
    return json.loads(p.read_bytes())
def store(name,**items):
    np.savez_compressed(D/(name+'.npz'),**items)
lock=data(r30/'lock.json')
srcmeta=data(r30/'manifest.json')
for k,h in lock['inputs'].items():
    if k.startswith('stage/'): assert digest(stage.parent/k)==h,k
for k,h in srcmeta['governance'].items():
    assert digest(Path.home()/'.codex/research-governance'/k)==h
for p in (W/'ekf_refs/run_recal_ekf.py',W/'cont/ekf_v3_model_continuity_test.py', Path(__file__),r5/'B_paired_RMSE.csv',W/'abl/00_upstream_run_ekf5f_snapshot.txt'):digest(p)
sys.path[:0]=[str(W/'ekf_refs'),str(W/'cont')]
import run_recal_ekf as old
import ekf_v3_model_continuity_test as cont
with tempfile.TemporaryDirectory(dir=D) as tmp:
    rs=old.baseline(stage,Path(tmp))
    assert rs.src.strip()==(W/'abl/00_upstream_run_ekf5f_snapshot.txt').read_text().strip()
    ST=rs.ST.copy()
    co=read(rec/'station_model_recal.csv').query("calibration=='PRIMARY'").set_index('station').loc[ST.station]
    ST[old.COEFFICIENTS]=co[old.COEFFICIENTS].values
    st=cont.merge_26_to_22_stations(ST)
    model=rs.Model4(st,'M4','elev')
    st.to_csv('stations.csv',index=False)
    print('grid',len(ST),len(st), 'b', model.c,'anchor',rs.AXd,rs.AYd)
    table=read(r5/'A_input.csv')
    zone=read(rec/'zone_table_recal.csv').query("model=='M4' and calibration=='PRIMARY'")
    print('archived_v4_RR',rs.RR['elev'],'R5_PRIMARY',table.V_r_m2.values)
    np.testing.assert_allclose(table.V_r_m2,zone.R_rr,atol=1e-12,rtol=0)
    np.testing.assert_allclose(table.V_s,zone.R_ss,atol=1e-12,rtol=0)
    assert np.all(table.kappa_s==8.76) and np.all(table.kappa_r==6.98)
    H=1.568
    c1=st.r_med-np.sqrt(st.dx**2+st.dy**2+H**2)
    q=np.hypot(st.dx,st.dy)/np.sqrt(st.dx**2+st.dy**2+H**2)
    coeff=np.polyfit(q,c1,1)[::-1]
    np.testing.assert_allclose(coeff,model.c,atol=1e-12,rtol=0)
    store('model',AXd=rs.AXd,AYd=rs.AYd,H=H,rrr_v4=rs.RR["elev"],beta=coeff,rss=table.V_s.values,rrr=table.V_r_m2.values,knots=table.d_m.values)
    stagec=stage/'inputs'
    for p in [stagec/'C2/collection/rosbag/rosbag_0.db3',stagec/'ekf_export/rf_txn_C2.csv',stagec/'C2/collection/capture/lidar_estimate.jsonl',stagec/'C2/collection/capture/rf_stream/route_001/clock_fit.json',stage/'work/mapicp_C2.pkl',rec/'rf_txn_C2_recal.csv',raw/'b_loop3_rf/collection/rosbag/rosbag_0.db3',raw/'b_loop3_rf/collection/capture/rf_stream/route_001/clock_fit.json',raw/'ekf_export/rf_txn_b_loop3_rf.csv']:digest(p)
    def save_inputs(name,U,Tr,X,t0,t1):
        v=read(Path(r'AWPL\figures\ekf_results_20261214')/f'ekf_timeseries_{name}.csv')
        clock=U[U.t.between(t0,t1)].t.values
        z=X[X.t.between(t0,clock[-1])];t=z.t.to_numpy()
        np.testing.assert_allclose(t-t[0],v.t_s,atol=5.01e-5,rtol=0)
        assert (z.pair_leg.eq('A')==np.isfinite(z.range_direct_m)).all()
        assert (z.pair_leg.eq('A')==(z.txn%2==0)).all()
        if name=='Loop':
            # Two original paper map ICP scans bracketing initial odometry, from prior Table I reproduction.
            first=np.array([[18530.419112073003,1.2528199850339563,0.0027305910299462634,0.007929702941548086],[18530.519816646,1.2540069575554291,0.0012836719046101838,0.008553701140253923]])
            assert first[0,0]<=clock[0]<first[1,0]<t[0]
            d=pd.DataFrame(dict(t=t,x=v.dx_gt_m+rs.AXd,y=v.dy_gt_m+rs.AYd,yaw=np.unwrap(np.deg2rad(v.yaw_gt_deg))))
            Tr=pd.concat([pd.DataFrame(first,columns=['t','x','y','yaw']),d],ignore_index=True)
        angles=(np.rad2deg(np.interp(t,Tr.t,Tr.yaw))-v.yaw_gt_deg+180)%360-180
        np.testing.assert_allclose(angles,0,atol=5.01e-6)
        for k,p,delta in [('x','dx_gt_m',rs.AXd),('y','dy_gt_m',rs.AYd)]:
            np.testing.assert_allclose(np.interp(t,Tr.t,Tr[k])-delta,v[p],atol=5.01e-6,rtol=0)
        print(name,t0,t1,len(U),len(X),len(Tr),len(X.query('@t0<=t<=@t1')))
        assert all(all(np.diff(a.t)>0) for a in [U,Tr,X])
        store(name,U=U[['t','ds','wz']].values,txn=X.txn.to_numpy(dtype=int),X=X[['t','s','range_direct_m']].values,Tr=Tr[['t','x','y','yaw']].values,win=[t0,t1])
    u,t,x,o=old.drive_input(rec,stage,rs,'C2')
    start=t[(t.t>26000)&(t.t<26020)].nsmallest(1,'y').iloc[0].t
    end=min(t.t.max(),x.t.max())
    save_inputs('Zigzag',u,t,x.assign(s=o[:,1]),start,end)
    rs.SR=str(raw)
    rs.use_run('b_loop3_rf')
    tr=read(r30/'b_loop3_rf_map.csv')
    assert digest(r30/'b_loop3_rf_map.csv')==lock['runs']['r30_b_loop3']['ref_sha256']
    u=rs.inputs('b_loop3_rf')
    x=rs.txn('b_loop3_rf').query('ok==True').copy()
    x.loc[x.pair_leg!='A','range_direct_m']=np.nan
    f=r30/'r30_b_loop3__extract-2/rf_txn_r30_b_loop3_v5.csv'
    o=read(f).query('ok==True')
    assert digest(f)==data(f.parent/'receipt.json')['sha256'][f.name]
    for col in ['txn','begin_us','t_begin_mono_ns']:np.testing.assert_array_equal(x[col],o[col])
    assert len(u)==31942 and len(x)==4887
    save_inputs('Loop',u,tr,x.assign(s=o.s_PRIMARY.values),18530.419112073003,x.t.max())
    cal=dict(b0_m=model.c[0],b1_m=model.c[1],b0_26_m=rs.Model4(ST,'M4','elev').c[0],b0_fixed_in_drive=True)
repo=W/'publish'
git=lambda *a:subprocess.check_output(['git','--no-optional-locks','-C',str(repo),*a],text=True).strip()
meta=dict(question='C6-R-distance-20261216',role='IMPLEMENTER, self-check',created=datetime.datetime.now().astimezone().isoformat(),sha256=files,python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,cwd=str(D),repository=srcmeta['repo'],commit=git('rev-parse','HEAD'),branch=git('branch','--show-current'),source_changes=git('status','--short','--','research/cir_ekf_b_c2_20261215/stage/code'),data=srcmeta['upstream'],calibration=cal,command='python -B prepare.py',source=srcmeta['source_commit'],contract='C6 M4 PRIMARY box 20 paired seeds. Interpolate Rrr/Rss by x only, horizontal radius, slant range with transformed knots. Same gates, priors, input and mean. Held endpoint variances. Evaluate against saved 6-decimal paired scores before use. No adoption or independent audit.')
(D/'inputs.json').write_text(json.dumps(meta,indent=2))