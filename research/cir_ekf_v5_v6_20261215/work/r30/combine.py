from ekf import *
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def readcsv(p):return pd.read_csv(p,float_precision='round_trip')
def eq(x,y):np.testing.assert_allclose(x,y,rtol=1e-11,atol=1e-12)
def groupcheck(s,p):
 keys=['run','basis','regime','model','method']
 assert not s.duplicated(keys).any() and not p.duplicated(keys+['seed']).any()
 assert len(s)==336 and len(p)==6720
 assert s.groupby(['run','basis']).n_eval_txn.nunique().eq(1).all()
 assert set(s.method)==set(e.METHODS) and set(s.run)==set(e.DEFAULT_R30_RUNS)
 assert set(s.model)=={'M5','M4'} and set(s.basis)=={'R2','P01'}
 assert set(s.regime)=={'C6_matched','C7_fixed'}
 t=s.set_index(keys)
 for key,v in p.groupby(keys):
  assert sorted(v.seed.tolist())==list(range(10,30))
  g=t.loc[key]
  q25,q50,q75=np.percentile(v.head_rmse_deg,[25,50,75])
  eq([g.head_rmse_med_deg,g.head_rmse_iqr_deg,g.head_rmse_max_deg,g.last60_rmse_med_deg,g.n_seeds_last60_gt6,g.xy_rmse_med_cm,g.xy_rmse_max_cm,g.nees3_med],[q50,q75-q25,v.head_rmse_deg.max(),np.median(v.last60_rmse_deg),sum(v.last60_rmse_deg>6),np.median(v.xy_rmse_cm),v.xy_rmse_cm.max(),np.median(v.nees3)])
 for tab in [s,p]:
  base=tab[tab.method.eq('PRIMARY')].drop(columns='method')
  b,c=[base[base.regime.eq(z)].drop(columns='regime').reset_index(drop=True) for z in ('C6_matched','C7_fixed')]
  pd.testing.assert_frame_equal(b,c,check_exact=True)
def report():
 rawcheck=read(a/'raw_checks.json')
 ended=read(a/'finished.json')
 assert all(x['state']=='exited' and x['ref_count']==0 and all(x[k]['state']=='absent' for k in ('actual_process','actual_supervisor','job')) for x in ended['processes'])
 success=[x for x in ended['processes'] if x['exit_code']==0]
 assert len(success)==21 and len(ended['processes'])==25
 times=[];proof={}
 for x in success:
  folder=x['request_id'].removeprefix('r30-v5-')
  rec=read(a/folder/'receipt.json')
  assert rec['resource']==x['id'] and rec['run']==m['run'] and rec['manifest']==sha(a/'manifest.json')
  for n,h in rec['sha256'].items():ck(a/folder/n,h)
  if '__' in folder:
   assert rec['lock']==sha(a/'lock.json')
   times.append((rec['started'],rec['completed']))
  if 'ekf_driver' in rec:
   assert rec['ekf_driver']==sha(a/'ekf_driver.py') and rec['ekf_wrapper']==sha(a/'ekf.py')
  proof[folder]=dict(seconds=round(rec['completed']-rec['started'],3),receipt_sha256=sha(a/folder/'receipt.json'))
 drives={};c0={};s2=[];seeds=[];summary=[]
 def key(r,w):return a/(r+'__'+w+'-1')
 for r in e.DEFAULT_R30_RUNS:
  entry=lock['runs'][r].copy()
  ext=extraction(r)
  dr=read(ext/names[0])['drives'][r]
  dr['stage_run']=entry['stage_run'];dr['base_csv']='ekf_export/rf_txn_'+entry['stage_run']+'.csv'
  dr['reference_and_timing']=entry
  dr['source_checks']=rawcheck['raw_checks'][r]
  assert dr['source_checks']['paired_s']==dr['extraction']['common_valid_rows']
  drives[r]=dr
  for win in ('R2','P01'):
   for suffix in (['_M5','_M4'] if r=='r30_b_loop3' else ['']):
    w=key(r,win+suffix)
    q=read(w/names[0])
    if q['c0_baseline_controls']:
     assert win=='R2' and r not in c0
     c0.update(q['c0_baseline_controls'])
     s2.append(readcsv(w/names[1]))
    summary.append(readcsv(w/names[2]));seeds.append(readcsv(w/names[3]))
 assert len(c0)==6
 d,s,p=[pd.concat(rows,ignore_index=True) for rows in [s2,summary,seeds]]
 for df in (d,s,p):
  assert not df.isna().any().any() and np.isfinite(df.select_dtypes('number')).all().all()
  assert all(lock['runs'][k]['stage_run']==v for k,v in zip(df.run,df.stage_run))
 groupcheck(s,p)
 assert len(d)==672 and not d.duplicated(['run','method','grid','model','zone']).any()
 for (r,_,_,_),t in d.groupby(['run','method','grid','model']):
  v=t.set_index('zone');w=v.loc[['near','mid','far']]
  assert w.n_txn.sum()==v.loc['all','n_txn']==drives[r]['extraction']['common_valid_rows']
  eq([np.average(w.rms**2,weights=w.n_txn),np.average(w.mean_res,weights=w.n_txn)],[v.loc['all','rms']**2,v.loc['all','mean_res']])
 eq(d.eff_corr_var,d.rms**2*(1+d.lag1_corr)/(1-d.lag1_corr))
 p5=p.loc[p.model.eq('M5')].copy()
 verdict=e.evaluate_blind_verdict(p5,s,basis='R2')
 for reg,by in verdict.items():
  for name,vals in by.items():
   assert vals['n_runs']==6 and vals['pooled_seed_head_wins'].endswith('/120')
   if name!='PRIMARY':assert vals['pooled_wilcoxon_p_head'] is not None and vals['pooled_wilcoxon_p_xy'] is not None
 dest=repo/'outputs/r30_blind_v5_out'
 dest.mkdir(exist_ok=True)
 for df,n in zip((d,s,p5),names[1:]):
  df.to_csv(dest/n,index=False)
  pd.testing.assert_frame_equal(df.reset_index(drop=True),readcsv(dest/n),check_exact=True)
 rawdat=rawcheck.pop('raw_checks')
 totals={k:sum(v[k] for v in rawdat.values()) for k in ('tag_distinct_txns','received_ab_crc32_checked','ab_crc32_mismatch','paired_s','common_valid_probes','tag_ok_excluded_s','timing_key_mismatch')}
 totals['max_abs_primary_error']=max(x['primary_vs_upstream_max_abs'] for x in rawdat.values())
 totals['max_abs_current_error']=max(x['current_vs_export_max_abs'] for x in rawdat.values())
 assert totals['paired_s']==13977 and totals['common_valid_probes']==41931
 desc=dict(
  question=m['question'],fit_on_r30=False,methods=list(e.METHODS),kappa_s=7.309,kappa_r=6.98,gate=10.83,seeds=list(range(10,30)),position_sigma_m=0.1,heading_sigma_deg=3.,dyf=e.DYF.tolist(),dx_knots_m=e.ZONE_DX_KNOTS.tolist(),dy_knots_m=e.ZONE_DY_KNOTS.tolist(),
  EKF='H2 variant A, leg-A range, ZUPT, 22-station linear, continuous Rss and Rrr. R5 LOSO variance plus packet variance per method for C6, PRIMARY for C7. Same kappa_s for every method. C0: PRIMARY M5 26 stations, hard zones, kappa_r=1.',
  S2='Full ok transaction stream with common valid s, before windowing. Consecutive rows of ok stream within zone, both residuals finite. eff_corr_var = RMS^2*(1+rho1)/(1-rho1).',
  bases=lock['clock'],r2_rule='R30 was absent from the original route_start_times.csv. Use events.jsonl ROUTE_PHASE after step 5 on both B drives, step 1 on C2A/C2orig/C2S and step 2 on C2T (initial straight, then turn). Primary basis R2. P01 is a sensitivity window. No R1 specified.',
  map_reference='Static map x<=11.5 m, P001 body frame, no extra R13 yaw offset. Five published no_curtain tracks. B_SEAM055 generated with upstream mapref.py, all 6271 scans accepted. These are scan-to-map estimates, not surveyed ground truth. Reference poses initialize the common perturbed state and are used for scoring. No drive-dependent RF scale or filter tuning.',
  observed_scope={'r30_b_loop3':'46/46 moves, closeout time budget exceeded; classified incomplete','r30_b_seam055':'complete','r30_c2a':'complete','r30_c2orig':'stopped at 20/99','r30_c2s':'complete','r30_c2t':'stopped at 15/32'},
  clock='Five tag clock acceptance checks failed (all except C2T). Use published monotonic transaction timestamps and no post-hoc time shift. Independent timing accuracy is unknown. imu_odom_shared lists counts of IMU, odom, then common timestamps.',
  adaptation='Input guard on the four interrupted extractions: missing RX with cir_pwr=0 stays NaN instead of calling log10(0). Skip s in all methods on these ok rows, preserving the range rule and full ok timeline. R30 stage names explicitly mapped. Read staged v5 tables, partition execution across drives and bases, pool after checking every partition.',
  files='02: 22/26 stations x M5/M4 x 4 zones. 03: M5 and M4, both windows. 04: M5 only per supplied script, both windows. All M4 seed results were retained locally and used to check 03.',
  inference='Gains are unweighted mean or median of within-drive percentage reductions in the 20-seed median RMSE. Positive is better. Wilcoxon numbers follow the supplied script (two-sided paired, rounded to 6 decimals). 120 paired initializations share six recordings and are not independent drives. Descriptive only. A rounded p of zero is below display precision. No selection, adoption or independent audit.')
 provenance={k:m[k] for k in ('repo','role','governance','source_commit','upstream','r30_data','cir_data','attachment_sha256','supplied_sha256')}
 provenance.update(r30_branch='data/r30-map-reference-20261214',cir_branch='data/cir-r5-sweep-20261214',artifact_hashes={k:v for k,v in lock['inputs'].items() if not k.startswith('stage/inputs/')},code_sha256={n:sha(a/n) for n in ('prepare.py','r30_blind_v5_eval.py','ekf_driver.py','ekf.py','check_source.py','combine.py')},versions={k:lock[k] for k in ['numpy','scipy','pandas','python']},mapref_sha256=sha(fus/'MAP_REFERENCE_R30_20261214/mapref.py'),static_map_sha256=read(a/'map-1/seam.json')['map']['sha256'],receipt_evidence=proof)
 report=dict(total_elapsed_s=round(max(t[1] for t in times)-min(t[0] for t in times),2),protocol='BLIND_FROZEN_V5_C6_NO_REFIT',frozen_v5_source='cir_v5_out/01_v5_bench_r5_ekf_report.json + matching v5 station_model_v5.csv and zone_table_v5.csv',frozen_r5_scale=1.008314,runs_processed=list(e.DEFAULT_R30_RUNS),c0_baseline_controls=c0,drives=drives,blind_verdict_M5=verdict,design_and_limits=desc,self_checks=dict(**totals,**rawcheck,summary_groups_verified_from_seeds=len(s),primary_C6_C7_exact=True,ekf_windows=['R2','P01'],managed_jobs_released=True,initial_extraction_errors_recovered=4),csv_files={n:dict(rows=len(df),sha256=sha(dest/n)) for df,n in zip((d,s,p5),names[1:])},provenance=provenance)
 (dest/names[0]).write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
 assert set(f.name for f in dest.iterdir())==set(names)
 assert read(dest/names[0])['blind_verdict_M5']==e.evaluate_blind_verdict(readcsv(dest/names[3]),readcsv(dest/names[2]))
 print(totals,[(f.name,f.stat().st_size) for f in dest.iterdir()])
 for reg,by in verdict.items():
  print(reg,[(name,vals['runs_both_improved'],vals['mean_head_gain_pct'],vals['mean_xy_gain_pct']) for name,vals in by.items()])
 print(verdict['C6_matched']['V5_ResMP_t12_selfcal']['per_run'])
 print({r:q['extraction']['res_mp_diag']['tau1_sat_hi_pct'] for r,q in drives.items()})
 (a/'validation.json').write_text(json.dumps(dict(summary_checks=len(s),raw=totals,report_hash=sha(dest/names[0]),csv_files=report['csv_files'],self_check='pass',adoption=False),indent=2))
if __name__=='__main__':report()
