from pathlib import Path
import sys, csv, hashlib, json, datetime as dt, platform
import numpy as np
w=Path(__file__).resolve().parent
out=w.parent/'outputs'/'CIR_v2_analysis';out.mkdir(exist_ok=True)
p=w.parent/'outputs'/'gemini_cir_v2_output'
def sha(f):
    with f.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def rd(f):
    with f.open(encoding='utf-8-sig',newline='') as file:return list(csv.DictReader(file))
def wr(fn,rr):
    with (out/fn).open('w',encoding='utf-8-sig',newline='') as file:
        t=csv.DictWriter(file,fieldnames=list(rr[0]));t.writeheader();t.writerows(rr)
def js(x):return json.loads(x.read_bytes())
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def dump(p,obj):p.write_bytes(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False,default=lambda x:x.item()).encode('utf8'))
v=js(w/'v2_verified.json')
audit=dict(question='CIR-134-V2-COMPARE-20261215',role='IMPLEMENTER',scope='Descriptive comparison of frozen outputs, offline self-check. No new method training, EKF or independent audit. No adoption.',source='myoungsunk/sionna-resimulation, frozen v2 products of local script. No local Git checkout.',governance=v['governance'],lineage=v['input_lineage'],source_run=v['run_id'],source_code=v['script_sha256'],start=now(),args=sys.argv,python=sys.version,numpy=np.__version__,platform=platform.platform(),script=sha(Path(__file__)),inputs={},checks={},contract=['Within-simulation raw frame aggregation of 30/15/10 percent and FP offset estimates against tap/band vs v2 summaries. Pool MAE and squared RMSE by frame count for the remaining six methods.','R5 LOSO pooled by pose count, equal-station sensitivity, 22 paired scores.','Rebuild C2 method-specific & common PRIMARY prediction from station coefficients. Compare on the same 1407 rows. Consecutive transaction differences only.','Exploratory deletion diagnostics: remove one station score without refitting, or one of 10 sequential nearly equal C2 blocks, no independence or significance claim.'])
assert all(sha(Path.home()/'.codex/research-governance'/k)==h for k,h in v['governance'].items())
assert sha(w/'cir_tracks_134_v2.py')==v['script_sha256']
for nm,ref in v['outputs'].items():
    h=sha(p/nm);assert h==ref['sha256'];audit['inputs'][nm]=h
for nm in ['R2_aB_m45.npz','R5_aA_m45.npz','C2.npz','diag/geometry.json']:
    f=w/nm if '/' in nm else w/'gemini_full'/nm
    assert sha(f)==v['inputs'][nm];audit['inputs'][nm]=v['inputs'][nm]
dump(w/'v2_compare_manifest.json',audit)
r=js(p/'01_tracks_134_v2_report.json');ss=rd(p/'02_r5_v2_station_summary.csv');cc=rd(p/'03_c2_txn_methods.csv')
sim=r['track1_v2_simulation'];r5=r['track3_v2_r5_sweep']['methods'];c2=r['track4_c2_driving']['methods'];methods=list(r5)
assert len(methods)==8 and set(methods)==set(c2) and len(cc)==1407 and len(ss)==176
base,three=methods[:2]
assert base=='PRIMARY_rebuilt' and three=='CIR_3tap_rxcal'
def rms(x):return np.sqrt(np.mean(x*x))
def gain(b,x):return 100*(1-x/b)
def nums(z,k):return np.array([float(row[k]) for row in z])
def checkclose(x,y,t=5.0001e-6):assert abs(x-y)<t,(x,y,t)
cases=list(sim);refs=['vs_s_los','vs_s_los_band']
sm=list(sim[cases[0]][refs[0]]);assert len(sm)==11
raw={};deltas=[];n=np.array([sim[k]['n_frames'] for k in cases])
for case in cases:
    with np.load(w/'gemini_full'/(case+'.npz'),allow_pickle=False) as x:
        ab=np.abs(x['cir']);N=ab.shape[0];ii=np.arange(N)
        env=ab[ii,np.argmax(ab.max(axis=2),axis=1)]
        pf=np.fft.fft(x['pulse']);idx=np.abs(pf)>.05*abs(pf).max();assert idx.sum()==219
        pwr=np.mean(np.abs(np.fft.fft(x['cir_los'],axis=-1)[:,:,idx]/pf[idx])**2,axis=2)
        targets=[x['s_los'],(pwr[:,0]-pwr[:,1])/pwr.sum(axis=1)]
        assert N==sim[case]['n_frames']
        for mi,key in enumerate(sm[:5]):
            if mi<3:tap=np.argmax(env>=([.30,.15,.10][mi]*env.max(axis=1))[:,None],axis=1)
            else:tap=(x['fp_index']-(mi-2))%ab.shape[2]
            pp=ab[ii,:,tap]**2;est=(pp[:,0]-pp[:,1])/pp.sum(axis=1)
            if mi==0:
                np.testing.assert_array_equal(tap,x['fp_index']);np.testing.assert_allclose(est,x['s'],rtol=0,atol=1e-12)
            for ref,target in zip(refs,targets):
                e=abs(est-target);raw[case,ref,key]=e
                checks={'mae':e.mean(),'rmse':rms(e),'p95':np.percentile(e,95),'median':np.median(e)}
                for col,val in checks.items():checkclose(val,sim[case][ref][key][col])
audit['checks']['sim_baseline_and_4_neighbors']='PASS on each original frame array and both references. 219 retained frequency bins.'
simrows=[]
for ref in refs:
    for case in cases+['pooled']:
        for i,k in enumerate(sm):
            stats={}
            if i<5:
                e=np.concatenate([raw[z,ref,k] for z in cases]) if case=='pooled' else raw[case,ref,k]
                if case=='pooled':raw[case,ref,k]=e
                prev=raw[case,ref,sm[0]]
                diff=e-prev
                stats=dict(mae=e.mean(),rmse=rms(e),p95=np.percentile(e,95),median=np.median(e),better=int(sum(diff<-1e-12)),unchanged=int(sum(abs(diff)<=1e-12)),worse=int(sum(diff>1e-12)),gt03=int(sum(e>.3)),source='frame_recalc')
            else:
                if case=='pooled':
                    av=np.array([[sim[f][ref][k][m] for m in ['mae','rmse']] for f in cases])
                    ma=np.average(av[:,0],weights=n);rm=np.sqrt(np.average(av[:,1]**2,weights=n));qt=['','']
                else:
                    s=sim[case][ref][k];assert s['n']==sim[case]['n_frames'];ma,rm=s['mae'],s['rmse'];qt=[s['p95'],s['median']]
                stats=dict(mae=ma,rmse=rm,p95=qt[0],median=qt[1],better='',unchanged='',worse='',gt03='',source='v2_summary_rounded')
            if i==0:refstats=stats
            simrows.append(dict(reference=ref,case=case,method=k,n=int(n.sum()) if case=='pooled' else sim[case]['n_frames'],**stats,mae_gain_pct=gain(refstats['mae'],stats['mae']),rmse_gain_pct=gain(refstats['rmse'],stats['rmse'])))
            if (case=='pooled' and (ref==refs[0] or i<=2)) or (i<3 and case!='pooled'):
                print(ref,case,k,*[round(float(stats[c]),6) if stats[c]!='' else '' for c in ['mae','rmse','p95','median','better','unchanged','worse','gt03']],round(simrows[-1]['mae_gain_pct'],3),round(simrows[-1]['rmse_gain_pct'],3))
wr('simulation.csv',simrows)
summ={};st={}
zones=['near','mid','far']
def masks(dx):return [abs(dx)<.8,(abs(dx)>=.8)&(abs(dx)<2),abs(dx)>=2]
def pooled(x,weights):return np.sqrt(np.average(x*x,weights=weights))
folds=[]
for m in methods:
    z=sorted([i for i in ss if i['method']==m],key=lambda v:float(v['dx_m']))
    ids=[row['station_id'] for row in z];dx=nums(z,'dx_m');ww=nums(z,'n_poses');y=nums(z,'loso_rms')
    assert len(set(ids))==len(ids)==22 and ww.sum()==895 and np.all(np.diff(dx)>=.05)
    if m==base:ids0=ids;wt=ww;u=y;dx0=dx
    assert ids==ids0 and np.array_equal(ww,wt) and np.array_equal(dx,dx0)
    zm=masks(dx)
    zonal={k:pooled(y[mask],ww[mask]) for k,mask in zip(zones,zm)}
    for k,val in zonal.items():checkclose(val,r5[m]['sigma_loso'][k])
    score=pooled(y,ww);loo=[gain(pooled(u[a],ww[a]),pooled(y[a],ww[a])) for a in np.logical_not(np.eye(len(y),dtype=bool))]
    summ[m]=dict(r5_loso=score,r5_gain=gain(pooled(u,wt),score),r5_equal_station_rms=rms(y),r5_better_stations=int(sum(y<u)),r5_drop1_gain_min=min(loo),r5_drop1_gain_max=max(loo),**{'r5_'+k:v for k,v in zonal.items()},r5_packet_sigma_rms=r5[m]['sigma_p_rms'],r5_packet_sigma_median=r5[m]['sigma_p_median'])
    for i,j in enumerate(ids):folds.append(dict(method=m,station=j,dx_m=dx[i],n_poses=int(ww[i]),loso_rms=y[i],primary=u[i],gain_pct=gain(u[i],y[i]),gain_without_station_pct=loo[i]))
    angle=np.deg2rad(2*nums(z,'psi0_deg'))
    st[m]=np.array([nums(z,'s0'),nums(z,'eta')*np.cos(angle),nums(z,'eta')*np.sin(angle)])
print('zone counts',[(sum(a),sum(ww[a])) for a in zm])
audit['checks']['R5']='176 unique method-station combinations. Pooled zone LOSO verified against v2 to 5 decimal places.'
wr('R5_stations.csv',folds)
assert len(set(i['txn'] for i in cc))==1407 and np.array_equal(nums(cc,'s_PRIMARY_ref'),nums(cc,base))
txn=nums(cc,'txn').astype(int);fid=nums(cc,'frame_id').astype(int)
with np.load(w/'gemini_full/C2.npz',allow_pickle=False) as x:
    np.testing.assert_array_equal(x['txn'][fid],txn)
    off=js(w/'diag/geometry.json')['corridor_model']['C2_pose_manifest']['analysis_anchor_xy_m'][0]
    pos=x['x_map_m'][fid]-off;yaw=x['yaw_deg'][fid]
    np.testing.assert_allclose(pos,nums(cc,'dx_m'),rtol=0,atol=.0000051);np.testing.assert_allclose(yaw,nums(cc,'yaw_deg'),rtol=0,atol=.000051)
assert np.all(np.diff(txn)>0)
cseq=np.diff(txn)==1;cz=[np.ones(len(pos),bool)]+masks(pos)
blocks=np.array_split(np.arange(len(cc)),10)
def model(co):
    a,b,c=[np.interp(pos,dx,q) for q in co];t=np.deg2rad(2*yaw);return a+b*np.cos(t)+c*np.sin(t)
seg=[];allerr={}
for m in methods:
    v1=nums(cc,m);e=v1-model(st[m]);ep=v1-model(st[base]);allerr[m]=e
    assert np.all(np.isfinite(e)) and c2[m]['n_valid']==1407
    jit=rms(np.diff(v1)[cseq])/np.sqrt(2)
    checkclose(jit,c2[m]['consec_jitter_rms_over_sqrt2'],6e-6)
    for k,a in zip(['all']+zones,cz):
        checkclose(rms(e[a]),c2[m]['model_res_rms_matched_sweep'][k],5.6e-6)
        checkclose(rms(ep[a]),c2[m]['model_res_rms_primary_sweep'][k],5.6e-6)
    if m==base:orig=e;jit0=jit
    omit=[];gb=[]
    for i,ix in enumerate(blocks):
        a=np.ones(len(cc),bool);a[ix]=False
        omit.append(gain(rms(orig[a]),rms(e[a])));gb.append(gain(rms(orig[ix]),rms(e[ix])))
        seg.append(dict(method=m,block=i+1,txn_first=int(txn[ix[0]]),txn_last=int(txn[ix[-1]]),n=len(ix),primary=rms(orig[ix]),matched_rms=rms(e[ix]),gain_pct=gb[-1],gain_without_block_pct=omit[-1]))
    summ[m].update(c2_matched=rms(e),c2_gain=gain(rms(orig),rms(e)),c2_fixed_model=rms(ep),c2_fixed_gain=gain(rms(orig),rms(ep)),c2_jitter=jit,c2_jitter_gain=gain(jit0,jit),c2_jitter_mad=c2[m]['consec_jitter_mad_over_sqrt2'],**{'c2_'+k:rms(e[z]) for k,z in zip(zones,cz[1:])},c2_better_blocks=int(sum(np.array(gb)>0)),c2_drop1_gain_min=min(omit),c2_drop1_gain_max=max(omit))
    if m==three:print('3tap blocks',np.round(gb,3),'omit',np.round(omit,3))
    print(m,*[round(float(summ[m][k]),5) for k in ['r5_loso','r5_gain','r5_drop1_gain_min','r5_drop1_gain_max','c2_matched','c2_gain','c2_fixed_gain','c2_jitter_gain','c2_better_blocks','c2_drop1_gain_min','c2_drop1_gain_max']])
    print('zonal gains',*[round(gain(summ[base][s],summ[m][s]),3) for s in ['r5_near','r5_mid','r5_far','r5_packet_sigma_rms','c2_near','c2_mid','c2_far','c2_jitter_mad']])
print('pairs',sum(cseq))
wr('C2_blocks.csv',seg)
wr('measured.csv',[dict(method=m,**summ[m]) for m in methods])
audit['checks']['C2']='Checked predictions from station harmonics on common transactions, matched and fixed model and all zones vs report (within rounding).'
audit.update(end=now(),status='PASS',output_sha256={f.name:sha(f) for f in out.glob('*.csv')})
dump(w/'v2_compare_manifest.json',audit)
np.savez(w/'v2_plot.npz',e30=raw['pooled',refs[0],sm[0]],e15=raw['pooled',refs[0],sm[1]],e10=raw['pooled',refs[0],sm[2]],errors=np.stack([allerr[m] for m in methods]),txn=txn)

