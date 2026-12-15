import os,sys,json,time,hashlib,shutil
from pathlib import Path
import pandas as pd
import cir_purification_v5 as v
a=Path(__file__).resolve().parent
root=a.parent/'publish/research/cir_ekf_b_c2_20261215'
stage=root/'stage'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((a/'manifest.json').read_bytes())
assert m['thread']==os.environ['MANAGED_PROCESS_THREAD_ID'] and m['run']==os.environ['MANAGED_PROCESS_RUN_ID']
assert os.environ['OPENBLAS_NUM_THREADS']=='1'
assert m['executed']==sha(Path(v.__file__)) and len(json.loads((a/'preflight.json').read_bytes())['ekf'])==4
part,job=sys.argv[1:]
out=a/job
out.mkdir()
log=dict(resource=os.environ["MANAGED_PROCESS_ID"],run=m['run'],started=time.time(),input_manifest=sha(a/'manifest.json'),part=part,script=sha(Path(v.__file__)),launcher=sha(Path(__file__)),threads=1)
def emit():
 (out/'receipt.json').write_text(json.dumps(log,indent=2))
emit()
if part=='extract':
 sys.argv=['cir_purification_v5.py','--cir-dir',str(root/'work/gemini_full'),'--diag-dir',str(root/'work/diag'),'--b-cir-dir',str(root/'outputs/cir_v4_B/inputs'),'--stage',str(stage),'--eq5-archive',str(stage/'eq5/eq5_code.zip'),'--out-dir',str(out),'--skip-ekf']
 log['argv']=sys.argv;emit()
 v.main()
else:
 run,basis=part.split('_')
 assert run in ['B','C2'] and basis in ['R2','box']
 d=json.loads((a/'extract_check.json').read_bytes())
 ext=a/d['folder']
 for k,h in d['sha256'].items():assert sha(ext/k)==h,k
 os.environ['V5_BASIS']=basis
 log.update(route=run,basis=basis,extraction_checks=sha(a/'extract_check.json'),stage=str(stage));emit()
 n=f'rf_txn_{run}_v5.csv'
 shutil.copyfile(ext/n,out/n)
 model=pd.read_csv(ext/'station_model_v5.csv',float_precision='round_trip')
 zone=pd.read_csv(ext/'zone_table_v5.csv',float_precision='round_trip')
 overview=v.run_s2_and_c6_ekf(stage,out,[run],model,zone)
 (out/'overview.json').write_text(json.dumps(overview,indent=2))
log.update(completed=time.time(),sha256={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='receipt.json'})
emit()
print('Finished',part,flush=True)

