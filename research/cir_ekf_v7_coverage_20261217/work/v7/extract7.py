from common7 import *
import inspect
out,log=start()
part=sys.argv[1]
def patch(fn,changes):
 code=inspect.getsource(fn)
 for x,y in changes:
  assert code.count(x)==1,x
  code=code.replace(x,y)
 (out/(fn.__name__+'.py')).write_bytes(code.encode())
 exec(compile(code,fn.__name__+'.py','exec'),vars(v))
patch(v.batched_mp_cfar_and_poles,[('n_total_ok = 0','n_total_ok = n_exc = n_empty = 0'),('if not np.any(keep):','if not np.any(keep):\n                    n_empty+=1'),('except Exception:\n                e_v6','except Exception:\n                n_exc+=1\n                e_v6'),('"n_ok": n_total_ok,','"n_ok": n_total_ok, "n_exception":n_exc, "n_empty":n_empty,')])
patch(v.apply_strong_port_guided_los_transfer,[('n_applied = 0','n_applied = n_exc = 0'),('except Exception:\n                pass','except Exception:\n                n_exc+=1'),('align_audit.update({','align_audit.update({"n_after_2tap_mask":int(ok_a.sum()),'),('"n_txns_guided": n_applied,','"n_txns_guided": n_applied, "n_exception":n_exc,')])
def hwcheck(x,d,ix):
 rx=v._get_rx_hw_matrix(x,d,ix);rep=x['repeat_port'][ix];has=x['has_cir'][ix]
 if 'rx_hw' in x and 'rx_hw' in d:np.testing.assert_array_equal(x['rx_hw'][ix][has],d['rx_hw'][ix][has])
 y=v.compute_rx_hw_delta_BA_ns(rx,rep,has);ok=np.isfinite(y)
 assert ok.sum()>0
 log['clock']={'n':len(y),'valid':int(ok.sum()),'ABA':int(((rep==0)&ok).sum()),'BAB':int(((rep==1)&ok).sum())}
 for k in [0,1]:
  t=rx[ok&(rep==k)]
  if not len(t):continue
  t=t[:,[k,1-k,2]]
  dt=np.diff(t,axis=1)%(2**40)
  log['clock']['step_ms_'+str(k)]=(np.percentile(dt,[0,50,100])*1e3/63897600000.).tolist()
  pred=(2*t[:,1]-t[:,0]-t[:,2]+2**39)%(2**40)-2**39
  diff(y[ok&(rep==k)],pred*((1-2*k)*.5*1e9/63897600000))
 print(log['clock'],flush=True)
if part=='cal':
 for k,h in read(v5/'manifest.json')['inputs'].items():ck(root/k,h)
 for k,h in lock['inputs'].items():
  if k.startswith('r30/'):ck(raw/k[4:],h)
  if k==zpath.name:ck(zpath,h)
 for r in routes[2:]:ck(old/(nick[r]+'_map.csv'),lock['runs'][r]['ref_sha256'])
 verify(prev/'cal-2')
 rx=np.array([[2**40-200,12,200],[2**40-12,2**40-200,200],[1,2,-1]])
 y=v.compute_rx_hw_delta_BA_ns(rx,np.array([0,1,0]),np.ones((3,3),bool))
 diff(y,[12e9/63897600000,12e9/63897600000,np.nan])
 log['test_rollover_ns']=y[:2].tolist()
 patch(v.main,[('    hw_BA_ns = float(hw_info','    hwcheck(x_r5,d_r5,np.flatnonzero(d_r5["primary_used"]))\n    assert hw_info["n_used"]>=50\n    hw_BA_ns = float(hw_info'),('    model_df, zone_df, null_far_df, r5_summary = fit_', '''    assert len(use_r5)==26090 and all(len(method_pose_s[m])==895 for m in METHODS)
    import pickle
    with (out_dir/'frozen.pkl').open('wb') as f:pickle.dump((tpl_model,selfcals,params,hw_BA_ns,frozen_r5_scale),f)
    used=pose_df.loc[pose_df.eligible_recal].copy()
    for m in METHODS:used['est_'+m]=used.pose_row.map(method_pose_s[m])
    used.to_csv(out_dir/'poses.csv',index=False)
    model_df, zone_df, null_far_df, r5_summary = fit_'''),('    for run_id in ("B", "C2"):','    for run_id in ():')])
 v.hwcheck=hwcheck
 sys.argv=['supplied7.py','--cir-dir',str(cir),'--diag-dir',str(diag),'--stage',str(stage),'--eq5-archive',str(stage/'eq5/eq5_code.zip'),'--skip-ekf','--out-dir',str(out)]
 log.update(launch=sys.argv,checked_inputs=True);save(out/'receipt.json',log)
 v.main()
 t=read(next(out.glob('01*.json')))
 assert t['r5_26station_models']['used_upstream_model'] and t['r5_26station_models']['eq5_source']=='upstream_archive_exact'
 log['comparison']=check_cal(out)
 p=csv(out/'poses.csv');r=csv(prev/'cal-2/station_sweep_points_v6.csv').query('eligible_recal')
 assert len(p)==895
 for n,c in refs.items():log['comparison'][n]=diff(p['est_'+n].values,r['s_'+c].values,2e-6 if n=='PRIMARY' else 1e-12)
else:
 assert part in routes
 cal=a/sys.argv[2];verify(cal)
 with (cal/'frozen.pkl').open('rb') as f:tpl,sc,params,hw,scale=pickle.load(f)
 assert scale==1.008314
 if part in mapping:
  pieces=v.discover_r30_rfb5_pieces(zpath)[part]
  x,d=v.load_drive_from_rfb5(part,v._read_rfb5_bytes(zpath,pieces),params)
  base=Path(mapping[part]['base_csv'])
 else:
  x=v.load_pair(v.find_file(part+'.npz',[cir,binput,diag]))
  d=v.align_diag_by_frame_id(x,v.load_diag(part,len(x['frame_id']),[diag,binput,cir]))
  base=v.find_base_txn_csv(part,part,stage,None,None)
 assert base.is_file()
 hwcheck(x,d,np.flatnonzero(d['primary_used']))
 patch(v.export_drive_v7_csv,[('        out_df.to_csv(out_csv_path, index=False)','''        import csv
        assert n_joined==len(use_idx) and prim_err<2e-6
        with base_csv.open(encoding='utf-8-sig',newline='') as fr,out_csv_path.open('w',encoding='utf8',newline='') as fw:
            reader=csv.reader(fr);wr=csv.writer(fw,lineterminator='\\n')
            assert next(reader)==base_df.columns.tolist() and len(base_df.columns)==BASE_DRIVE_COLS_N
            wr.writerow(out_df.columns)
            for orig,extra in zip(reader,out_df.iloc[:,BASE_DRIVE_COLS_N:].itertuples(index=False,name=None),strict=True):
                wr.writerow(orig+['' if pd.isna(val) else val for val in extra])''')])
 report=v.export_drive_v7_csv(part,x,d,tpl,sc,params,hw,scale,base,out)
 save(out/'report.json',report)
 prior=prev/read(prev/'replay_lock.json')['extractions'][part];verify(prior)
 t=csv(out/f'rf_txn_{part}_v7.csv');p=csv(prior/f'rf_txn_{part}_v6.csv')
 pd.testing.assert_frame_equal(t.iloc[:,:34],p.iloc[:,:34],check_exact=True)
 np.testing.assert_array_equal(t.s_common_valid,p.s_common_valid)
 log['comparison']={n:diff(t['s_'+n],p['s_'+c],0) for n,c in refs.items()}
 log.update(n_used=int(t.s_common_valid.sum()),base=sha(base),prior=sha(prior/f'rf_txn_{part}_v6.csv'),frozen=sha(cal/'frozen.pkl'))
print(log['comparison'])
end(out,log)
