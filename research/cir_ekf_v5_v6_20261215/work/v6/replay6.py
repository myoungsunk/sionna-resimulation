from common6 import *
import cir_purification_v6 as v
import textwrap,inspect
def adapt(rs,run):
 if run not in mapping:return
 def ref(k):
  assert k==nick[run]
  p=old/(k+'_map.csv')
  ck(p,lock['runs'][run]['ref_sha256'])
  return csv(p),0.
 rs.SR=str(raw)
 os.environ['SR_ROOT']=str(raw)
 rs.V.truth=ref
 rs.STARTS=pd.DataFrame([dict(run=info['stage_run'],r2_mono=info['r2_mono'],r1_mono=np.nan) for info in lock['runs'].values()]).set_index('run')
 assert rs.load_run.__globals__['truth'] is ref
def check_timeline(run,u,tr,x,o,d):
 assert len(x)==len(d)
 for col in ['txn','begin_us','t_begin_mono_ns']:
  if col in x:np.testing.assert_array_equal(d[col].to_numpy(),x[col].to_numpy())
 assert not d.duplicated(['txn','begin_us']).any()
 assert (np.isfinite(o)==d.s_common_valid.to_numpy()[:,None]).all()
 assert np.nanmax(abs(o))<=1
 if run in mapping:
  info=lock['runs'][run]
  assert len(u)==info['imu_odom_shared'][2] and len(x)==info['ok'] and len(tr)==info['n_scans']
  assert (np.diff(tr.t)>0).all() and tr.t.min()<=x.t.min()<=x.t.max()<=tr.t.max()
 print('ALIGN',run,len(u),len(tr),len(x),np.isfinite(o[:,0]).sum(),flush=True)
def check_seed(run,basis,model,m,reg,per,tt,h,xy,ne):
 assert list(per.seed)==list(range(10,30)) and np.all(np.diff(tt)>0)
 assert all(np.isfinite(x).all() for x in (tt,h,xy,ne))
 if Path(os.environ['MANAGED_PROCESS_STOP_FILE']).exists():raise SystemExit(2)
 if m in refmet and model=='M5' and reg in ['C6_matched','C7_fixed']:
  oldf=csv(w.parent/'outputs/r30_blind_v5_out/04_r30_ekf_C6_per_seed.csv' if run in mapping else v5/'combined/05_v5_ekf_C6_per_seed.csv')
  prev=oldf[(oldf.run==run)&(oldf.basis==basis)&(oldf.regime==reg)&(oldf.model==model)&(oldf.method==refmet[m])].sort_values('seed')
  assert list(prev.seed)==list(per.seed)
  expect=prev[['head_rmse_deg','last60_rmse_deg','xy_rmse_cm','nees3']].to_numpy()
  vals=np.stack([np.mean(h*h,axis=0)**.5,np.mean(h[tt>tt[-1]-60]**2,axis=0)**.5,100*np.mean(xy*xy,axis=0)**.5,np.mean(ne,axis=0)],axis=1)
  print('MAX CONTROL',m,reg,np.max(abs(vals-expect),axis=0),flush=True)
  np.testing.assert_allclose(vals,expect,rtol=0,atol=1e-8)
def generate():
 code=inspect.getsource(v.run_s2_and_ekf_v6)
 def change(x,y):
  nonlocal code
  assert code.count(x)==1,x
  code=code.replace(x,y)
 change('dir=stage.parent','dir=out_dir')
 change('        cont_ekf = build_cont_ekf(common_rs)','        adapt(common_rs,next(iter(run_stage_map)))\n        cont_ekf = build_cont_ekf(common_rs)')
 change('            if stage_run not in common_rs.STARTS.index:\n                continue','            assert stage_run in common_rs.STARTS.index')
 change('            # S2 Open-Loop drive residuals','            check_timeline(run_id,u,truth,base_x,obs_mat,v6_ok)\n            # S2 Open-Loop drive residuals')
 change('            for i_m, m in enumerate(METHODS):','            for i_m, m in (enumerate(METHODS) if ctrl else []):')
 i=code.index('            b0_name, b0_t0')
 j=code.index('            rrr_c6 = ')
 code=code[:i]+'''            assert [r[0] for r in eval_bases]==['R2','box' if run_id in ['B','C2'] else 'P01']
            if ctrl:
'''+textwrap.indent(code[i:j],'    ')+code[j:]
 change('                segs = [("full",','                if bname!=target_basis:continue\n                segs = [("full",')
 change('                for model in MODELS:\n                    rss_prim','                for model in target_models:\n                    rss_prim')
 change('                            for seg, lo, hi, excl in segs:', '''                            check_seed(run_id,bname,model,m,reg,per,tt,h,xy,ne)
                            print(run_id,bname,model,m,reg,len(tt),flush=True)
                            for seg, lo, hi, excl in segs:''')
 change('                                if seg == "full" and model == "M5":','''                                if seg == "full":
                                    np.testing.assert_allclose(h_rmse,per.head_rmse,rtol=0,atol=1e-11)
                                    np.testing.assert_allclose(xy_cm,100*per.xy_rmse,rtol=0,atol=1e-11)''')
 return code
def run():
 tag=sys.argv[1];r,basis,model=tag.split('__')
 out,log=launchmeta()
 check=read(a/'replay_lock.json')
 for fn,h in check['code'].items():ck(a/fn,h)
 assert tag in check['jobs']
 ext=a/check['extractions'][r]
 cal=a/'cal-2'
 for f in [cal,ext]:
  ck(f/'receipt.json',check['sources'][f.name])
  for k,h in read(f/'receipt.json')['sha256'].items():ck(f/k,h)
 fn='rf_txn_'+r+'_v6.csv'
 shutil.copyfile(ext/fn,out/fn)
 mod=csv(cal/'station_model_v6.csv');z=csv(cal/'zone_table_v6.csv')
 models=v.MODELS if model=='both' else (model,)
 ns=dict(vars(v),adapt=adapt,check_timeline=check_timeline,check_seed=check_seed,ctrl=basis=='R2' and 'M5' in models,target_basis=basis,target_models=models)
 code=generate()
 assert code==(a/'runtime.py').read_text(encoding='utf8')
 exec(compile(code,'runtime.py','exec'),ns)
 log.update(replay_lock=sha(a/'replay_lock.json'),tag=tag,stage=str(stage));save(out/'receipt.json',log)
 meta,s2,summ,seeds=ns['run_s2_and_ekf_v6'](stage,out,{r:nick[r]},mod,z)
 assert len(seeds)==20*3*7*len(models)
 assert len(summ)==21*len(models)*(3 if r=='B' and basis=='box' else 1)
 assert len(s2)==(112 if ns['ctrl'] else 0)
 save(out/'meta.json',meta)
 if len(s2):s2.to_csv(out/'s2.csv',index=False)
 summ.to_csv(out/'summary.csv',index=False)
 seeds.to_csv(out/'seeds.csv',index=False)
 end(out,log)
def setup():
 cal=a/'cal-2'
 ck(cal/'receipt.json',read(a/'cal_checked.json')['receipt'])
 sources={cal.name:sha(cal/'receipt.json')}
 jobs=[];ex={}
 for r in routes:
  ex[r]=r+'-ex-1'
  ext=a/ex[r]
  b=read(ext/'receipt.json')
  assert b['old_ContTpl_max_diff']==0 and b['frozen']==sha(cal/'frozen.pkl')
  for k,h in b['sha256'].items():ck(ext/k,h)
  sources[ext.name]=sha(ext/'receipt.json')
  re=read(ext/'report.json')['extraction']
  assert re['scale_used']==1.008314 and re['n_txns']==re['common_valid_rows']>0 and re['primary_txn_repro_max_err']<2e-6
  print(r,re['n_txns'],re['diag_adaptW']['fallback_exception'],re['diag_adaptW']['fallback_empty'])
  for bs in ['R2',('P01' if r in mapping else 'box')]:
   for model in (v.MODELS if r in ['r30_b_loop3','B','r30_b_seam055'] else ['both']):jobs.append('__'.join([r,bs,model]))
 code=generate();compile(code,'runtime.py','exec')
 (a/'runtime.py').write_bytes(code.encode())
 jobs.sort(key=lambda k:-read(a/ex[k.split('__')[0]]/'report.json')['extraction']['n_txns']*(2 if k.endswith('both') else 1))
 save(a/'replay_lock.json',dict(jobs=jobs,extractions=ex,sources=sources,code={k:sha(a/k) for k in ['replay6.py','runtime.py','manifest.json','cal_checked.json']}))
if __name__=='__main__':
 if sys.argv[1]=='setup':setup()
 else:run()
