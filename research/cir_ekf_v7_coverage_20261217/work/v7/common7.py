from pathlib import Path
import sys,os,json,hashlib,datetime,time,subprocess,pickle
import numpy as np,pandas as pd,scipy
a=Path(__file__).resolve().parent;w=a.parent
prev=w/'v6';dest=w.parent/'outputs/cir_v7_proto_out'
sys.path.insert(1,str(prev))
from common6 import read,save,ck,sha,stamp,repo,root,stage,old,v5,zpath,lock,mapping,routes,raw,nick
import supplied7 as v
ms=list(v.METHODS)
refs=dict(zip(ms[:3],['PRIMARY','V5_ContTpl_MP','V6_ContTpl_RXBackoff']))
diag=root/'work/diag';cir=root/'work/gemini_full';binput=root/'outputs/cir_v4_B/inputs'
def csv(p):return pd.read_csv(p,float_precision='round_trip')
def diff(x,y,atol=1e-10):
 np.testing.assert_allclose(x,y,rtol=0,atol=atol,equal_nan=True)
 return float(np.nanmax(abs(np.array(x)-np.array(y))))
def start():
 man=read(a/'manifest.json')
 assert man['run']==os.environ['MANAGED_PROCESS_RUN_ID'] and man['thread']==os.environ['MANAGED_PROCESS_THREAD_ID']
 for f,h in man['code'].items():ck(a/f,h)
 out=a/sys.argv[-1];out.mkdir()
 log=dict(started=stamp(),time=time.time(),manifest=sha(a/'manifest.json'),code=sha(Path(sys.argv[0])),cmd=sys.argv,resource=os.environ['MANAGED_PROCESS_ID'],run=man['run'])
 save(out/'receipt.json',log)
 return out,log
def end(out,log):
 log.update(completed=stamp(),elapsed_s=time.time()-log['time'],sha256={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='receipt.json'})
 save(out/'receipt.json',log)
 print('DONE',out.name,flush=True)
def verify(path):
 for k,h in read(path/'receipt.json')['sha256'].items():ck(path/k,h)
def check_cal(out):
 m=csv(out/'station_model_v7.csv');z=csv(out/'zone_table_v7.csv')
 assert len(m)==156 and len(z)==36 and not m.duplicated(['station','calibration']).any() and not z.duplicated(['model','zone','calibration']).any()
 assert np.isfinite(z[['R_ss','sigma_p','loso_s_rms','kappa_s_sweep']]).all().all()
 diff(z.R_ss,z.loso_s_rms**2+z.sigma_p**2)
 errors={}
 for name,new,ix,cols in [('zone_table',z,['model','zone'],['loso_s_rms','sigma_p','R_ss','kappa_s_sweep']),('station_model',m,['station'],v.COEFFICIENTS)]:
  ref=csv(prev/'cal-2'/(name+'_v6.csv'))
  for n,p in refs.items():
   errors[name+n]=diff(new[new.calibration==n].sort_values(ix)[cols].values,ref[ref.calibration==p].sort_values(ix)[cols].values)
 return errors

