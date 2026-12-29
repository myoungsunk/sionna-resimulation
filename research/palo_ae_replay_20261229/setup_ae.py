from pathlib import Path
import sys,os,json,csv,hashlib
root=Path(__file__).resolve().parent
out=root/'results'
out.mkdir(exist_ok=True)
os.environ['C6']=str(root/'c6')
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path.insert(0,str(root/'source'))
def verify():
 with (root/'provenance.csv').open(encoding='utf-8') as f:
  rows=list(csv.DictReader(f))
 assert len(rows)==28, len(rows)
 for row in rows:
  p=root/row['file']; assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],str(p)
verify()
import numpy as np, pandas as pd, scipy
import common as c, kernj, score1s as sc
from calib import KNOT,ST22,EDGES,CFG
from kern import SEEDS,GATE
assert len(SEEDS)==20 and len(set(SEEDS))==20
def check_input(name):
 U,X,T=c.get(name)
 assert np.isfinite(U).all() and np.isfinite(T).all()
 assert all(np.all(np.diff(v[:,0])>=0) for v in (U,X,T))
 assert np.isfinite(X[:,0]).all() and np.all(np.isnan(X[:,2])|((X[:,2]>.5)&(X[:,2]<15)))
 return U,X,T
if __name__=='__main__':
 print(sys.version,np.__version__,pd.__version__,scipy.__version__)
 print(c.SW_S,c.SW_R, c.C22['vs'],c.C22['vr'],GATE,SEEDS)
 for n in c.O:
  U,X,T=check_input(n)
  print(n,len(U),len(X),len(T),U[-1,0]-U[0,0],np.isfinite(X[:,2]).sum(),np.isfinite(X[:,1]).sum())

