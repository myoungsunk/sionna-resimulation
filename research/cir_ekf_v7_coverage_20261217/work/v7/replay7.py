from common7 import *
import shutil,inspect
import replay6
cal=a/'cal-2'
oldres=w.parent/'outputs/cir_v6_out'
def check(run,m,reg,per,tt,h,xy,ne):
 assert list(per.seed)==list(range(10,30)) and np.all(np.diff(tt)>0)
 assert all(np.isfinite(x).all() for x in (tt,h,xy,ne))
 if Path(os.environ['MANAGED_PROCESS_STOP_FILE']).exists():raise SystemExit(2)
 vv=np.column_stack([np.mean(h*h,axis=0)**.5,np.mean(h[tt>tt[-1]-60]**2,axis=0)**.5,100*np.mean(xy*xy,axis=0)**.5,np.mean(ne,axis=0)])
 diff(vv[:,0],per.head_rmse);diff(vv[:,2],100*per.xy_rmse)
 if m in refs:
  old=refseed[(refseed.run==run)&(refseed.regime==reg)&(refseed.method==refs[m])].sort_values('seed')
  assert list(old.seed)==list(per.seed)
  log['checks'][m+'_'+reg]=diff(vv,old[['head_rmse_deg','last60_rmse_deg','xy_rmse_cm','nees3']].values,1e-8)
 print(run,m,reg,len(tt),np.median(vv,axis=0),flush=True)
def validate_s2(rows):
 f=pd.DataFrame(rows);assert len(f)==48 and not f.duplicated(['method','slice']).any()
 assert (f.groupby('slice').n_txn.nunique()==1).all()
 for n,p in refs.items():
  actual=f[(f.method==n)&f['slice'].isin(['all','near','mid','far'])].sort_values('slice')
  ref=refs2[(refs2.run==r)&(refs2.method==p)].sort_values('zone')
  np.testing.assert_array_equal(actual.n_txn,ref.n_txn)
  log['checks']['S2_'+n]=diff(actual[['rms','mean_res','lag1_corr']].values,ref[['rms','mean_res','lag1_corr']].values,1e-10)
 print('S2 controls passed',r,flush=True)
 f.to_csv(out/'s2.csv',index=False)
def generate():
 code=inspect.getsource(v.run_s2_and_optional_ekf_v7)
 def change(x,y):
  nonlocal code
  assert code.count(x)==1,x
  code=code.replace(x,y)
 change('dir=stage.parent','dir=out_dir')
 change('        cont_ekf = None','        adapt(common_rs,next(iter(run_stage_map)))\n        cont_ekf = None')
 change('            if stage_run not in common_rs.STARTS.index:\n                continue','            assert stage_run in common_rs.STARTS.index')
 change('            # S2 Open-Loop residuals', '            check_timeline(run_id,u,truth,base_x,obs_mat,v7_ok)\n            # S2 Open-Loop residuals')
 change('            if skip_ekf:', '            validate_s2(s2_rows)\n            if skip_ekf:')
 change('                    l60 = (tt','                    check(run_id,m,reg,per,tt,h,xy,ne)\n                    l60 = (tt')
 change('"xy_rmse_cm": float(xy_cm[si]), "nees3": float(ne_m[si]),','"xy_rmse_cm": float(xy_cm[si]), "nees3": float(ne_m[si]), "last60_rmse_deg":float(l60_rmse[si]),')
 return code
def setup():
 for p,h in read(prev/'validation.json')['outputs'].items():ck(oldres/p,h)
 ck(prev/'replay6.py',read(prev/'replay_lock.json')['code']['replay6.py'])
 code=generate()
 compile(code,'runtime7.py','exec')
 (a/'runtime7.py').write_bytes(code.encode())
 sources={}
 for d in [cal]+[a/(r+'-ex-1') for r in routes]:
  verify(d);rec=read(d/'receipt.json');sources[d.name]=sha(d/'receipt.json')
  assert all(x==0 for x in rec['comparison'].values())
  assert rec['clock']['valid']==rec['clock']['n'] and rec['manifest']==sha(a/'manifest.json')
 check_cal(cal)
 kernel=inspect.getsource(v.build_cont_ekf)
 assert kernel.count('_rrr_eval(St[:,0])')==1
 save(a/'replay_lock.json',dict(created=stamp(),sources=sources,code={x:sha(a/x) for x in ['runtime7.py','manifest.json','replay7.py']},adapt=sha(prev/'replay6.py'),refs=read(prev/'validation.json')['outputs']))
 print('READY',sum(read(a/(r+'-ex-1')/'receipt.json')['n_used'] for r in routes))
if __name__=='__main__':
 if sys.argv[1]=='setup':setup();sys.exit()
 r=sys.argv[1];assert r in routes
 out,log=start();log['checks']={}
 checkdata=read(a/'replay_lock.json')
 for f,h in checkdata['code'].items():ck(a/f,h)
 ck(prev/'replay6.py',checkdata['adapt'])
 ext=a/(r+'-ex-1')
 for d in [cal,ext]:
  ck(d/'receipt.json',checkdata['sources'][d.name]);verify(d)
 fn=f'rf_txn_{r}_v7.csv'
 shutil.copyfile(ext/fn,out/fn)
 refseed=csv(next(oldres.glob('05*.csv'))).query("basis=='R2' and model=='M5'")
 refs2=csv(next(oldres.glob('03*.csv'))).query("grid=='st22' and model=='M5'")
 ns=dict(vars(v),adapt=replay6.adapt,check_timeline=replay6.check_timeline,check=check,validate_s2=validate_s2)
 code=generate();assert code==(a/'runtime7.py').read_text(encoding='utf8')
 exec(compile(code,'runtime7.py','exec'),ns)
 log.update(lock=sha(a/'replay_lock.json'),stage=str(stage),stage_run=nick[r])
 s2,summ,seed=ns['run_s2_and_optional_ekf_v7'](stage,out,{r:nick[r]},csv(cal/'station_model_v7.csv'),csv(cal/'zone_table_v7.csv'))
 assert len(seed)==240 and len(summ)==12
 summ.to_csv(out/'summary.csv',index=False);seed.to_csv(out/'seeds.csv',index=False)
 end(out,log)
