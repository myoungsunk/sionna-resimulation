"""Re-run upstream C6 without wrappers and compare against PALO F2 rows.
Usage python f0_replay.py ROOT_STAGE3_PARENT ROOT_A. Outputs to working directory.
"""
from pathlib import Path
import sys, os, hashlib, tempfile, shutil, json
from concurrent.futures import ProcessPoolExecutor
V, A = [Path(x).resolve() for x in sys.argv[1:3]]
C6 = A / 'c6_snapshot'
S3 = V / 'stage3/out'
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']: os.environ[name]='1'
import numpy as np, pandas as pd
def check_inputs():
    for line in (S3/'input_sha256.txt').read_text().splitlines():
        h,p=line.split(' *')
        b=(A/p).read_bytes()
        assert h==hashlib.sha256(b).hexdigest() or (not p.endswith('.npz') and hashlib.sha256(b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')).hexdigest()==h),p
def check(pair):
    sys.path.insert(0,str(C6/'code'));import ekf
    d,arm=pair
    with tempfile.TemporaryDirectory() as root:
        if d=='B':
            root=Path(root)
            (root/'inputs').mkdir()
            shutil.copyfile(A/'supplementary_inputs/B.npz',root/'inputs/B.npz')
            shutil.copytree(C6/'calibration',root/'calibration')
            ekf.ROOT=root
            ekf.CONFIG['filter']['routes'][d]={}
        ret,tr,rec=ekf.run(d,arm)
    df=pd.read_csv(S3/'seeds_f2.csv'); ref=df[(df.route==d)&(df.arm==arm)&(df.model.isin(['-','M0']))&(df.noise.isin(['-','N2']))].sort_values('seed')
    ref=ref.set_index('seed').loc[ret.seed];assert len(ref)==20
    dl=abs(ref.L.to_numpy()-ret.head_rmse.to_numpy()).max()
    dp=abs(ref.pos_p95.to_numpy()-np.percentile(tr['p']*.01,95,axis=0)).max()
    return dict(route=d,arm=arm,median_L=ret.head_rmse.median(),max_dL=dl,max_dp95=dp,n=len(tr['h']),gate=rec['gates'])
if __name__=='__main__':
    check_inputs()
    with ProcessPoolExecutor(3) as pool:
        out=pd.DataFrame(pool.map(check,[(r,a) for r in ('Loop','Zigzag','B') for a in ('H0','H1','H2')]))
    print(out.to_string());out.to_csv('f0_replay.csv',index=False)
    assert out.max_dL.max()<1e-7 and out.max_dp95.max()<1e-7
