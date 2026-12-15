from prepare import *
import time
lock=json.loads((a/'lock.json').read_bytes())
m=json.loads((a/'manifest.json').read_bytes())
names=['01_r30_blind_report.json','02_r30_drive_residuals_S2.csv','03_r30_ekf_C6_summary.csv','04_r30_ekf_C6_per_seed.csv']
def args(r,out):
 return ['r30_blind_v5_eval.py','--cir-dir',str(root/'work/gemini_full'),'--diag-dir',str(root/'work/diag'),'--v5-dir',str(a/'frozen'),'--r30-rfb5-root',str(zpath),'--manifest',str(a/'mapping.json'),'--runs',r,'--out-dir',str(out)]
def run(part,out,log,emit):
 r,job=part.split('__')
 assert r in e.DEFAULT_R30_RUNS
 ck(a/'as_supplied.py',m['supplied_sha256'])
 ck(a/'mapping.json',lock['mapping'])
 for n,h in lock['inputs'].items():
  if n.startswith('frozen/'):ck(a/n,h)
 log.update(lock=sha(a/'lock.json'),driver=sha(Path(__file__)),route=r)
 sys.argv=args(r,out)
 if job=='extract':
  sys.argv+=['--skip-ekf']
  log['argv']=sys.argv;emit()
  import r30_blind_v5_eval as fixed
  log["guarded_script"]=sha(Path(fixed.__file__));emit()
  fixed.main()
  j=json.loads((out/names[0]).read_bytes())['drives'][r]['extraction']
  assert j['primary_txn_repro_max_err']<1e-6 and j['scale_used_frozen']==1.008314
  assert j['common_valid_rows']==j['n_txns'] and j['n_txns']>0
  log['extraction']=j;emit()
 else:
  import ekf
  ekf.execute(r,job,out,log,emit)

