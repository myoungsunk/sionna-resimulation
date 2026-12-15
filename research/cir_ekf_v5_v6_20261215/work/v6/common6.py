import sys,os,time,hashlib,json,subprocess,shutil,datetime
from pathlib import Path
import numpy as np,pandas as pd,scipy
a=Path(__file__).resolve().parent
w=a.parent
repo=w/'publish'
root=repo/'research/cir_ekf_b_c2_20261215'
stage=root/'stage'
old=w/'r30'
v5=w/'v5'
dest=w.parent/'outputs/cir_v6_out'
zpath=next((w/'src').glob('*.zip'))
def read(p): return json.loads(p.read_bytes())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ck(p,h):assert sha(p)==h,p
def csv(p): return pd.read_csv(p,float_precision='round_trip')
def stamp():return datetime.datetime.now().astimezone().isoformat()
lock=read(old/'lock.json')
mapping=read(old/'mapping.json')
routes=['B','C2']+list(mapping)
raw=Path(mapping[routes[2]]['base_csv']).parents[1]
nick={k:v['stage_run'] for k,v in mapping.items()}|{'B':'B','C2':'C2'}
refmet={'PRIMARY':'PRIMARY','V5_ContTpl_MP':'V5_ContTpl_MP_selfcal'}
def oldtx(r):
 return (v5/'extract-1' if r in routes[:2] else old/(r+'__extract-'+('1' if r in ['r30_c2orig','r30_c2t'] else '2')))/f'rf_txn_{r}_v5.csv'
def launchmeta():
 m=read(a/'manifest.json')
 assert os.environ['MANAGED_PROCESS_THREAD_ID']==m['thread'] and os.environ['MANAGED_PROCESS_RUN_ID']==m['run']
 assert os.environ['OPENBLAS_NUM_THREADS']=='1'
 for name,h in m['code'].items():ck(a/name,h)
 out=a/sys.argv[-1]
 out.mkdir()
 log=dict(resource=os.environ['MANAGED_PROCESS_ID'],run=m['run'],started=stamp(),time=time.time(),manifest=sha(a/'manifest.json'),cmd=sys.argv,threads=1,code=sha(Path(sys.argv[0])))
 save(out/'receipt.json',log)
 return out,log
def end(out,log):
 log.update(completed=stamp(),elapsed_s=time.time()-log['time'],sha256={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='receipt.json'})
 save(out/'receipt.json',log)
 print('DONE',out.name,flush=True)

