from replay import *
import textwrap,inspect
def extraction(r):
 ext=a/(r+'__extract-'+('1' if r in ['r30_c2orig','r30_c2t'] else '2'))
 rec=json.loads((ext/'receipt.json').read_bytes());assert rec['lock']==sha(a/'lock.json')
 for f,h in rec['sha256'].items():ck(ext/f,h)
 return ext
def ref(k):
 info=next(x for x in lock['runs'].values() if x['stage_run']==k)
 p=a/(k+'_map.csv')
 ck(p,info['ref_sha256'])
 return pd.read_csv(p,float_precision='round_trip'),0.
def adapt(rs):
 rs.SR=str(raw)
 os.environ['SR_ROOT']=str(raw)
 rs.V.truth=ref
 rs.STARTS=pd.DataFrame([dict(run=v['stage_run'],r2_mono=v['r2_mono'],r1_mono=np.nan) for v in lock['runs'].values()]).set_index('run')
 assert rs.load_run.__globals__['truth'] is ref
def verify(r,u,tr,x,obs,df):
 i=lock['runs'][r]
 assert len(u)==i['imu_odom_shared'][2] and len(x)==i['ok'] and len(tr)==i['n_scans']
 assert (np.diff(u.t)>0).all() and (np.diff(tr.t)>0).all() and (np.diff(x.t)>0).all()
 assert tr.t.min()<=x.t.min() and tr.t.max()>=x.t.max()
 assert u.t.min()<=x.t.min() and u.t.max()>=x.t.max()
 assert not df.duplicated(['txn','begin_us']).any()
 for col in ['txn','begin_us','t_begin_mono_ns']:
  assert np.array_equal(x[col].to_numpy(),df[col].to_numpy())
 assert (np.isfinite(obs)==df['s_common_valid'].to_numpy()[:,None]).all()
 assert np.isfinite(u[['t','ds','wz']]).all().all()
 assert np.isfinite(x.loc[x.pair_leg=='B','range_direct_m']).sum()==0
 print('aligned',r,len(u),len(tr),len(x),np.isfinite(obs[:,0]).sum(),flush=True)
def build():
 code=(a/'as_supplied.py').read_text(encoding='utf8')
 def once(b,c):
  nonlocal code
  assert code.count(b)==1,b
  code=code.replace(b,c)
 # Read the already verified extraction and delegate the supplied EKF body unmodified.
 code=code[:code.index('    params = load_rx_params(diag_dir)',code.index('def main():'))]+code[code.index('    # 2. Discover R30 runs'):]
 code=code[:code.index('            # Load (x, d) from NPZ')]+'''            out_csv_path = ext / f"rf_txn_{run_id}_v5.csv"
            drive_reports[run_id] = json.loads((ext / "01_r30_blind_report.json").read_bytes())["drives"][run_id]
'''+code[code.index('            # 4. Run S2 Residuals'):]
 once('dir=(stage.parent if stage else out_dir)','dir=out_dir')
 once('            rs = common_rs','            rs = common_rs\n            adapt(rs)')
 once('    old_ret =', '    assert src_mod.count("_rrr_eval(St[:,0])")==1 and src_mod.count("if cont_r:")==2\n    old_ret =')
 once('                # S2 Open-Loop drive residuals','                verify(run_id,u,truth,base_x,obs_mat,v5_ok)\n                if preflight: return\n                # S2 Open-Loop drive residuals')
 once('                for i_m, m in enumerate(METHODS):','                for i_m, m in (enumerate(METHODS) if do_controls else []):')
 start=code.index('                b0_name, b0_t0, b0_t1')
 stop=code.index('                # Run Fixed C6',start)
 code=code[:start]+'                assert [b[0] for b in eval_bases]==["R2","P01"]\n                if do_controls:\n'+textwrap.indent(code[start:stop],'    ')+code[stop:]
 once('                for bname, t0_b, t1_b in eval_bases:\n                    for model in MODELS:', '''                for bname, t0_b, t1_b in eval_bases:
                    if bname != basis: continue
                    for model in target_models:''')
 once('                                l60 =','''                                assert list(per.seed)==list(range(10,30)) and len(tt)>10 and np.all(np.diff(tt)>0)
                                print(bname,model,m,regime,len(tt),flush=True)
                                l60 =''')
 once('                                if model == "M5":','                                if model in MODELS:')
 once('        blind_verdict = evaluate_blind_verdict(seed_df, summ_df, basis=primary_basis)','        blind_verdict = {}  # computed once after combining all jobs')
 return code
def execute(r,job,out,log,emit):
 pre=job=='pre'
 ext=extraction(r)
 sys.argv+=['--stage',str(root/'stage')]
 code=build()
 assert code==(a/'ekf_driver.py').read_text(encoding='utf8')
 basis=job.split('_')[0]
 models=e.MODELS if '_' not in job else (job.split('_')[1],)
 log.update(argv=sys.argv,ekf_wrapper=sha(Path(__file__)),ekf_driver=sha(a/'ekf_driver.py'),extraction=sha(ext/'receipt.json'),basis=basis,models=models);emit()
 ns=dict(__name__='r30_replay',ext=ext,basis=basis,target_models=models,preflight=pre,do_controls=basis=='R2' and 'M5' in models,verify=verify,adapt=adapt)
 exec(compile(code,'ekf_driver.py','exec'),ns)
 ns['main']()
 if not pre:
  assert len(pd.read_csv(out/names[2]))==14*len(models)
  assert len(pd.read_csv(out/names[3]))==280*len(models)
if __name__=='__main__':
 p=a/'ekf_driver.py'
 p.write_bytes(build().encode())
 tmp=a/'preflight'
 tmp.mkdir(exist_ok=True)
 sys.argv=args(e.DEFAULT_R30_RUNS[0],tmp)
 execute(e.DEFAULT_R30_RUNS[0],'pre',tmp,{},lambda:None)
 import common_rs as rs
 for r in e.DEFAULT_R30_RUNS[1:]:
  k=lock['runs'][r]['stage_run']
  rs.use_run(k)
  u,t,x=rs.load_run(k)
  v=pd.read_csv(extraction(r)/f'rf_txn_{r}_v5.csv')
  v=v.loc[v.ok.eq(True)]
  verify(r,u,t,x,v[['s_'+m for m in e.METHODS]].to_numpy(float),v)
