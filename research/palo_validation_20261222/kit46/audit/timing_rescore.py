"""Post hoc diagnostic. Score unmodified H0/H1/H2 outputs against the same references
interpolated at the propagation time. Not a replacement for exact-time RF updates.
Usage python timing_rescore.py ROOT_C6_PARENT [workers]
"""
import sys,os,shutil,tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
A=Path(sys.argv[1]).resolve()
C6=A/'c6_snapshot'
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
sys.path.insert(0,str(C6/'code'))
import numpy as np,pandas as pd,ekf
def shifted(job):
    d,arm=job
    with tempfile.TemporaryDirectory() as tmp:
        ekf.ROOT=C6
        if d=='B':
            root=Path(tmp);(root/'inputs').mkdir()
            shutil.copyfile(A/'supplementary_inputs/B.npz',root/'inputs/B.npz')
            shutil.copytree(C6/'calibration',root/'calibration')
            ekf.ROOT=root;ekf.CONFIG['filter']['routes'][d]={}
        ret,tr,rec=ekf.run(d,arm)
        z=np.load(ekf.ROOT/'inputs'/f'{d}.npz');t1=tr['t'];U=z['U'][:,0];W=z['win'];T=z['Tr'];U=U[(U>=W[0])&(U<=W[1])]
        t2=U[np.clip(np.searchsorted(U,t1),1,len(U)-1)]
        shift=np.interp(t2,T[:,0],T[:,3])-np.interp(t1,T[:,0],T[:,3]); h2=np.rad2deg(ekf.wrap(np.deg2rad(tr['h'])-shift[:,None]))
        old=np.median(ret.head_rmse.values); new=np.median(np.sqrt(np.mean(h2**2,axis=0)))
        return (d,arm,old,new,new-old,np.max(np.abs(ret.head_rmse.values-np.sqrt(np.mean(h2**2,axis=0)))))
if __name__=='__main__':
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv)>2 else 2) as pool:out=pd.DataFrame(pool.map(shifted,[(d,a) for d in ('Loop','Zigzag','B') for a in ('H0','H1','H2')]),columns='route arm L_rf L_odom dL max_abs_seed_dL'.split())
    print(out.to_string());out.to_csv('timing_rescore.csv',index=False)
