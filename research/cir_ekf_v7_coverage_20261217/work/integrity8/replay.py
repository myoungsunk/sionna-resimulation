"""Read-only diagnostics on prior matched R2/EKF trajectories."""
import numpy as np,sys,os,json,hashlib,subprocess,time,platform
from pathlib import Path
d=Path(__file__).resolve().parent
work=d.parent
base=work/'coverage'
od=work.parent/'outputs'
dest=od/'CIR_integrity8'
sys.path.insert(0,str(base))
import coverage_run as c
from coverage_run import routes,ck,sha,save,read,stamp
pairs={'C6_PRIMARY':'PRIMARY','SG000':'SG000'}
roll=base/'lock.json'
cfg=d/'lock.json'
def old(r):return base/(r+'-main-1')
def init():
 c.preflight()
 p=read(roll)
 for fn,h in p['governance'].items():ck(Path.home()/'.codex'/'research-governance'/fn,h)
 def git(*a):return subprocess.check_output(['git','-C',str(c.repo),*a],text=True).strip()
 assert git('rev-parse','HEAD')==p['upstream'] and git('branch','--show-current')==p['branch'] and not git('status','--porcelain','--untracked-files=no')
 ck(base/'coverage_run.py',p['code'])
 assert p['routes']==list(routes) and len(routes)==8
 inputs=[base/'coverage_run.py',roll,od/'CIR_coverage95/per_seed.csv',od/'CIR_coverage95/by_drive.csv',od/'CIR_coverage95/summary.csv',od/'integrity_calibration.csv',work/'alpha7/study.py',work/'v7/common7.py',work/'v6/common6.py',c.prev/'replay6.py',c.a/'supplied7.py']
 for r in routes:
  j=read(old(r)/'receipt.json')
  assert j['manifest']==sha(roll)
  inputs.append(old(r)/'receipt.json')
  for n in ['kernel.py','SG000.npz','C6_PRIMARY.npz']:
   ck(old(r)/n,j['sha256'][n]); inputs.append(old(r)/n)
  for f in c.paths(r,7):
   ck(f,p['source_lock'][str(f.relative_to(work.parent))]);inputs.append(f)
  if r in c.mapping:ck(c.old/(c.nick[r]+'_map.csv'),c.lock['runs'][r]['ref_sha256'])
 for n,h in c.read(c.v5/'manifest.json')['inputs'].items():
  if n.startswith('stage/'):ck(c.root/n,h)
 for n,h in c.lock['inputs'].items():
  if n.startswith('r30/'):ck(c.raw/n[4:],h)
 job={k:p[k] for k in ('repo','branch','upstream','dirty','governance','r30_raw_commit','cir_commit','role','routes')}
 job.update(question='CIR-R2-INTEGRITY8-20261216',run=sys.argv[2],thread=os.environ['CODEX_THREAD_ID'],created=stamp(),versions=[sys.version,np.__version__,c.pd.__version__,c.scipy.__version__,platform.platform()],cmd=sys.argv,sha=sha(Path(__file__)),inputs={str(x.relative_to(work.parent)):sha(x) for x in set(inputs)},methods=pairs,
  contract='Descriptive paired post hoc validation on 8 measured R2 runs, 20 repeated initial seeds 10-29, matched v7 tables. C6 22 stations continuous R, k_r 6.98, k_s 7.309 M5, stationary update on. No change to predictions, R, Q, H, state, arm or gate. Instrument each valid scalar pre-gate innovation before r then s updates. Exact check posterior pose error, P3 and times vs archive. Evaluate all scored posterior epochs incl rejection. No safety claim, no independent trials, no tuning. R30 sync limitations. No deployed PL, AL, TTA or alarm logs. No HMI/false-alert/integrity-risk estimate.',
  measures='Drive mean across 8 (also R13/R30), equal weight. Per-run median of 20 seed RMSE, fractions and scores over all time x seed pairs, mean NEES and prior median, per-seed maxima plus worst. Body lateral/longitudinal axes from reference heading for offline analysis, not lane offset. Gaussian z thresholds (1.96 at 95%) and chi2 df2/3. Calibration mean abs gaps pp across [50,68.27,80,90,95,99]. Winkler width+40*excess for scalar 95. Joint ellipsoid size, normalized 95 contour overshoot and duration, p95/99/max errors. Episodes consecutive observed samples with gap<=1.5 x median dt, last-first span (0 singleton); time prevalence via bracketing both endpoints if desired. Signed standardized innovations, mean pre-gate NIS, gate rejection and autocorrelation across valid adjacent samples, report lag1 & lags1..10. Keep per-stream masks. Interpret changes versus ideal, temporal and within-run dependence; only matched trajectories. No method selection.')
 assert not cfg.exists()
 save(cfg,job)
 print(job['question'],job['routes'],len(job['inputs']))
def replay(r,tag):
 job=read(cfg);assert job['run']==os.environ['MANAGED_PROCESS_RUN_ID'] and job['thread']==os.environ['MANAGED_PROCESS_THREAD_ID'] and r in routes
 ck(Path(__file__),job['sha'])
 out=d/tag;out.mkdir()
 log=dict(run=job['run'],resource=os.environ['MANAGED_PROCESS_ID'],start=stamp(),route=r,cmd=sys.argv,lock=sha(cfg),results={})
 save(out/'receipt.json',log)
 rs,c.U,c.truth,b,t0,t1=c.setup(r,out)
 kernel,rec=c.make_kernel(rs,out)
 orig=(out/'kernel.py').read_text(encoding='utf8')
 assert orig==(old(r)/'kernel.py').read_text(encoding='utf8')
 point='                nis[q]+=ni.tolist()'
 assert orig.count(point)==1
 source=orig.replace(point,'                record(q,xi-1,row.t,nu,Sn,ni,Rv,ok)\n'+point)
 (out/'instrumented.py').write_text(source,encoding='utf8')
 def record(q,i,t,u,s,n,rv,ok):
  records[q].append((i,float(t),u.copy(),s.copy(),n.copy(),rv.copy(),ok.copy()))
 env=kernel.__globals__.copy()
 env.update(record=record)
 exec(compile(source,'logged_ekf','exec'),env)
 data=c.table(r,7,rs,b)
 for label,name in pairs.items():
  c.stopcheck()
  records={'r':[],'s':[]}
  s,rss,obs,_=data[name]
  per,ex,trace,(tt,h,xy,ne)=env['run_ekf5f'](U=c.U,X=b.assign(s=obs),Tr=c.truth,model=rs.Model4(c.v.merge_26_to_22_stations(s),'M5','elev'),arm='H2',t0=t0,t1=t1,rss=rss,rrr=6.98*rs.RR['elev'],dyf=c.v.DYF,variant='A',kappa_s=7.309,zupt=True,s_far_off=False,cont_r=True)
  assert list(per.seed)==list(range(10,30))
  ref=old(r)/(label+'.npz')
  ck(ref,job['inputs'][str(ref.relative_to(work.parent))])
  with np.load(ref,allow_pickle=False) as z:
   for key,arr in [('t',tt),('e',rec['e']),('P3',rec['P'])]:np.testing.assert_array_equal(z[key],arr)
  c.metrics(rec['e'],rec['P'],tt,h,xy,ne)
  streams={'t':tt,'yaw_ref':np.interp(tt,c.truth.t,c.truth.yaw)}
  result=dict(n=len(tt),exact_t_error_P3=True)
  for q,vals in records.items():
   keys=['index','t','nu','S','nis','R','ok']
   a={k:np.array(v) for k,v in zip(keys,zip(*vals),strict=True)}
   assert np.all(np.diff(a['index'])>0) and np.all(a['S']>=a['R']) and np.all(a['R']>0)
   np.testing.assert_array_equal(tt[a['index']],a['t'])
   np.testing.assert_array_equal(a['nis']<=10.83,a['ok'])
   np.testing.assert_allclose((a['nu']/np.sqrt(a['S']))**2,a['nis'],rtol=2e-13,atol=1e-12)
   assert abs(a['nis'].mean()-ex['nis_'+q])<1e-12 and all(np.isfinite(v).all() for v in a.values())
   if q=='s':assert abs((~a['ok']).mean()-ex['rej_s'])<1e-12
   result[q]=dict(n=len(vals),nis=float(a['nis'].mean()),reject=int((~a['ok']).sum()))
   streams.update({q+'_'+k:v for k,v in a.items()})
  fn=out/(label+'.npz');np.savez(fn,**streams)
  result['hash']=sha(fn)
  log['results'][label]=result
  print(r,label,result,flush=True)
 log.update(completed=stamp(),kernel=sha(out/'instrumented.py'))
 save(out/'receipt.json',log);print('DONE',tag,flush=True)
if __name__=='__main__':
 if sys.argv[1]=='init':init()
 else:replay(*sys.argv[1:])
