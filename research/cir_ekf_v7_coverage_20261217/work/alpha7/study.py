"""CIR-v7-alpha. Run from workspace, using existing locked v7 inputs; no hardware."""
from pathlib import Path
import sys,os,inspect,textwrap
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent/'v7'))
from common7 import *
cal=a/'cal-2'
alphas=[1.,0.,.25,.5,.75]
def names(u):return ['SG%03d'%round(u*100),'RX%03d'%round(u*100)]
methods=ms[:4]+sum([names(u) for u in alphas],[])
legacy=dict(zip(methods[:6],ms))
def init():
 def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
 vm=read(a/'manifest.json'); prior=read(a/'replay_lock.json')
 for n,h in vm['governance'].items():ck(Path.home()/'.codex/research-governance'/n,h)
 for files in [vm['code'],prior['code']]:
  for n,h in files.items():ck(a/n,h)
 ck(prev/'common6.py',vm['helpers']['common6']);ck(prev/'replay6.py',prior['adapt'])
 ck(old/'mapping.json',lock['mapping']);ck(old/'lock.json',vm['prior_lock']);ck(v5/'manifest.json',vm['prior_stage'])
 assert git('rev-parse','HEAD')==vm['upstream'] and git('branch','--show-current')==vm['branch'] and not git('status','--porcelain','--untracked-files=no')
 for n,h in prior['sources'].items():
  ck(a/n/'receipt.json',h);verify(a/n)
 for r in routes:verify(a/(r+'-ekf-1'))
 m={k:vm[k] for k in ['repo','branch','governance','r30_raw_commit','cir_commit','prior_lock','prior_stage','role','upstream','dirty']}
 m.update(question='CIR-v7-alpha-5-R5-R13-R30',run=sys.argv[2],thread=os.environ['CODEX_THREAD_ID'],created=stamp(),versions=[sys.version,np.__version__,pd.__version__,scipy.__version__],study=sha(p/'study.py'),prereq=sha(a/'replay_lock.json'),v7_sources=prior['sources'],v7_replay={r:sha(a/(r+'-ekf-1')/'receipt.json') for r in routes},routes=routes,methods=methods,legacy=legacy,alphas=alphas,
 contract='Only intervention in apply_strong_port_guided_los_transfer is multiplying signed (delta-hw)/Ts by alpha in weak prediction, retain unscaled 3ns guard, unchanged prediction bounds & ridge, common raw balanced |td| and |slip| <2 tap audit mask. SG and SG with original RX backoff. Reuse frozen template/selfcal, hw, empirical R5 scale. Per-method M5 26-station LOSO and 22-station C6 v7 EKF. Baseline compare at alpha=1 plus controls: exact drive s, 1e-10 R5, 1e-8 seed metrics. Descriptive full R2 seed 10..29 median per run, mean per-run percentage reductions vs PRIMARY, v6RX, CFAR, alpha1. No tuning or claims of true LoS, internal state identity, adoption, independent testing or clock accuracy.',ekf=vm['contract'])
 assert not (p/'contract.json').exists()
 save(p/'contract.json',m);print(m['run'],m['thread'],m['methods'],flush=True)
def launch():
 m=read(p/'contract.json')
 assert m['run']==os.environ['MANAGED_PROCESS_RUN_ID'] and m['thread']==os.environ['MANAGED_PROCESS_THREAD_ID']
 ck(p/'study.py',m['study']);ck(a/'replay_lock.json',m['prereq'])
 assert os.environ['OPENBLAS_NUM_THREADS']=='1'
 out=p/sys.argv[-1];out.mkdir()
 log=dict(resource=os.environ['MANAGED_PROCESS_ID'],run=m['run'],started=stamp(),time=time.time(),manifest=sha(p/'contract.json'),cmd=sys.argv,threads=1,code=sha(Path(sys.argv[0])),checks={})
 save(out/'receipt.json',log)
 return out,log
def stopcheck():
 if Path(os.environ['MANAGED_PROCESS_STOP_FILE']).exists():raise SystemExit(2)
def independent(target,strong,fpA,fpB,delta,hw,alpha):
 # B relative to A is -(delta-hw)/Ts. Both predictions must lie on this line.
 expected=(hw-delta)*alpha*(63897600000./(64*1e9))
 assert abs(((target-strong) if fpA>=fpB else (strong-target))-expected)<1e-12
def instrument(out):
 ns=vars(v)
 for f in ('batched_mp_cfar_and_poles','apply_strong_port_guided_los_transfer'):
  src=(cal/(f+'.py')).read_text(encoding='utf8')
  if f.startswith('apply'):
   edits=[('t1_strong - slip_taps','t1_strong - ALPHA * slip_taps'),('t1_strong + slip_taps','t1_strong + ALPHA * slip_taps'),('td[ok_a] - pd_a[ok_a]','td[ok_a] - ALPHA * pd_a[ok_a]'),('        if not np.isfinite(t1_weak_pred)', '        if np.isfinite(t1_weak_pred): independent(t1_weak_pred,t1_strong,fpA,fpB,d_ns,hw_BA_ns,ALPHA)\n        if not np.isfinite(t1_weak_pred)'),('        n_applied += 1','        GUIDED[i]=True\n        n_applied += 1')]
   for x,y in edits:
    assert src.count(x)==1;src=src.replace(x,y)
   ns['independent']=independent
  (out/(f+'.py')).write_text(src,encoding='utf8')
  exec(compile(src,f+'.py','exec'),ns)
 # Cache the inputs to the guide; the decomposition is independent of alpha.
 src=inspect.getsource(v.extract_6_methods_v7)
 i=src.index('    e_sg, diag_sg ='); j=src.index('    t_sg =',i)
 k=src.index('    dbm_sg =');l=src.index('    # Transaction-level',k)
 n=src.index('    dbm_sg_rxb =');o=src.index('    del_ok =',n)
 edited=src[:i]+src[j:k]+src[l:n]+'    def transfer():\n'+textwrap.indent(src[i:j]+src[k:l]+src[n:o],'    ')+'        return dbm_sg,dbm_sg_rxb,diag_sg\n    return [dbm_prim,dbm_v6,dbm_v6_rxb,dbm_cf],transfer,diag_mp,scale_use\n'
 (out/'extract.py').write_text(edited,encoding='utf8')
 exec(compile(edited,'extract.py','exec'),ns)
def run(part,out,log):
 ck(cal/'receipt.json',read(p/'contract.json')['v7_sources'][cal.name]);verify(cal)
 with (cal/'frozen.pkl').open('rb') as f:tpl,sc,params,hw,scal=pickle.load(f)
 assert hw==.1017 and scal==1.008314
 if part=='R5':
  for k,h in read(v5/'manifest.json')['inputs'].items():ck(root/k,h)
  for k,h in lock['inputs'].items():
   if k.startswith('r30/'):ck(raw/k[4:],h)
   if k==zpath.name:ck(zpath,h)
  for r in routes[2:]:ck(old/(nick[r]+'_map.csv'),lock['runs'][r]['ref_sha256'])
  log.update(verified_inputs=True,eq5=sha(stage/'eq5/eq5_code.zip'))
  x=v.load_pair(cir/'R5_sweep.npz');d=v.align_diag_by_frame_id(x,v.load_diag('R5_sweep',len(x['frame_id']),[diag]))
  poses=pd.read_csv(diag/'R5_pose_PRIMARY.csv')
  assert v.estimate_r5_hardware_delay_offset_ns(x,d,poses,params)==read(next(cal.glob('01*.json')))['r5_hardware_delay_hw_BA']
  prior=read(next(cal.glob('01*.json')))['r5_extraction']
 else:
  assert part in routes
  ck(p/'R5-1'/'receipt.json',read(p/'stage.json')['R5']);verify(p/'R5-1')
  if part in mapping:
   pieces=v.discover_r30_rfb5_pieces(zpath)[part]
   x,d=v.load_drive_from_rfb5(part,v._read_rfb5_bytes(zpath,pieces),params)
  else:
   x=v.load_pair(v.find_file(part+'.npz',[cir,binput,diag]))
   d=v.align_diag_by_frame_id(x,v.load_diag(part,len(x['frame_id']),[diag,binput,cir]))
  ext=a/(part+'-ex-1');verify(ext)
  prior=read(ext/'report.json')['extraction']
  df=csv(ext/f'rf_txn_{part}_v7.csv')
  assert not df.duplicated(['txn','begin_us']).any()
 idx=np.flatnonzero(d['primary_used'].astype(bool));N=len(idx)
 assert N==prior['n_txns']
 print('EXTRACT',part,N,flush=True)
 instrument(out)
 control,transfer,diagmp,scale=v.extract_6_methods_v7(x,d,idx,tpl,sc,params,hw,None if part=='R5' else scal)
 assert diagmp==prior['diag_mp_cfar'] and round(scale,6)==scal
 log.update(n=N,mp=diagmp,scale=scale,hw=hw)
 ns=dict(vars(v),rep_r5=x['repeat_port'][idx].astype('int64'),pr_r5=d['primary_pose_row'][idx].astype('int64') if part=='R5' else None,rep_u=x['repeat_port'][idx].astype('int64'),has_u=x['has_cir'][idx])
 if part=='R5':
  src=inspect.getsource(v.main)
  src=textwrap.dedent(src[src.index('    def _r5_agg'):src.index('    model_df, zone_df, null_far_df, r5_summary = fit_')])
  orig=csv(cal/'poses.csv');models=[];zones=[];losos=[];pp=orig[['pose_row','station','psi_deg','dx_m','s_PRIMARY']].copy()
 else:
  src=inspect.getsource(v.export_drive_v7_csv)
  src=textwrap.dedent(src[src.index('    def _drive_agg'):src.index('    prim_err =')])
  keys=['txn','begin_us']
  loc=pd.MultiIndex.from_frame(df[keys]).get_indexer(pd.MultiIndex.from_arrays([x[key][idx] for key in keys]))
  assert len(set(loc))==N and loc.min()>=0
  np.testing.assert_array_equal(np.sort(loc),np.flatnonzero(df.s_common_valid))
  tx=df.iloc[:,:34].copy()
 (out/'aggregation.py').write_text(src,encoding='utf8')
 diagnostics=[];masks={}
 for u in alphas:
  stopcheck();v.ALPHA=u;v.GUIDED=np.zeros(N,bool)
  sg,rx,stat=transfer();masks[str(u)]=v.GUIDED
  assert stat['n_exception']==0 and stat['n_txns_guided']==int(v.GUIDED.sum())
  if u==1:assert stat==prior['diag_strong_guide'],(stat,prior['diag_strong_guide'])
  au=stat['clock_alignment_audit']
  if u==0:assert au['tauDiff_rms_before_clock_taps']==au['tauDiff_rms_after_clock_taps']
  diagnostics.append(dict(run=part,alpha=u,n=N,guided=int(v.GUIDED.sum()),mask_changes_vs_1=int((v.GUIDED!=masks['1.0']).sum()),**au))
  mm=(ms[:4] if u==1 else [])+names(u)
  maps=dict(zip(mm,(control if u==1 else [])+[sg,rx],strict=True))
  assert all(np.isfinite(z).all() for z in maps.values())
  ns.update(METHODS=mm,r5_dbm_map=maps,dbm_map=maps)
  exec(compile(src,'aggregation.py','exec'),ns)
  if part=='R5':
   bypose=ns['method_pose_s'];assert all(len(bypose[m])==895 for m in mm)
   for m in mm:
    pp['est_'+m]=pp.pose_row.map(bypose[m])
    if u==1:log['checks'][m]=diff(pp['est_'+m],orig['est_'+legacy[m]],1e-12)
   v.METHODS=mm
   model,zone,loso,summary=v.fit_26_stations_and_null_far_loso(poses,bypose,ns['method_pose_std'],ns['method_txn_by_pose'],stage,stage/'eq5/eq5_code.zip')
   assert summary['used_upstream_model'] and summary['eq5_source']=='upstream_archive_exact'
   assert len(model)==26*len(mm) and len(zone)==6*len(mm) and len(loso)==12*len(mm)
   for val,fn,key in [(model,'station_model_v7','calibration'),(zone,'zone_table_v7','calibration'),(loso,'02_v7_r5_null_far_breakdown','method')]:
    if u==1:
     ref=csv(cal/(fn+'.csv'))
     test=val.copy();test[key]=test[key].map(legacy)
     pd.testing.assert_frame_equal(test,ref,atol=1e-10,rtol=0,check_dtype=False)
     log['checks'][fn]=diff(test.select_dtypes('number').values,ref.select_dtypes('number').values,1e-10)
   models.append(model);zones.append(zone);losos.append(loso)
  else:
   for m in mm:
    s=ns['s_vecs'][m];assert np.isfinite(s).all() and abs(s).max()<=1
    tx['s_'+m]=np.nan;tx.loc[loc,'s_'+m]=s
    if u==1:log['checks'][m]=diff(tx['s_'+m],df['s_'+legacy[m]],0)
  print(part,u,stat['n_txns_guided'],au['tauDiff_rms_after_clock_taps'],flush=True)
  if u==1:print('BASELINE PASS',log['checks'],flush=True)
 if part=='R5':
  for frame,name in [(pd.concat(models),'models'),(pd.concat(zones),'zones'),(pd.concat(losos),'loso'),(pp,'poses')]:frame.to_csv(out/(name+'.csv'),index=False)
 else:
  tx['s_common_valid']=df.s_common_valid
  tx.to_csv(out/f'rf_txn_{part}_v7.csv',index=False)
 pd.DataFrame(diagnostics).to_csv(out/'clock.csv',index=False)
 np.savez_compressed(out/'guide_masks.npz',**masks)
 end(out,log)
if __name__=='__main__':
 if sys.argv[1]=='init':init()
 elif sys.argv[1]=='lock':
  verify(p/'R5-1');assert read(p/'R5-1/receipt.json')['verified_inputs']
  save(p/'stage.json',dict(R5=sha(p/'R5-1/receipt.json'),replay=sha(p/'filter.py')))
 else:run(sys.argv[1],*launch())

