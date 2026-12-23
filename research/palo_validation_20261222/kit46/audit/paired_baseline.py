"""Illustration only: simultaneous heading and position conditions at reported RF epochs.
C6 data used for design. No age, missing packets, output persistence or route independence claims.
python paired_baseline.py V A   (same source inputs as f0_replay.py).
"""
import f0_replay as f
from pathlib import Path
import numpy as np,pandas as pd,sys,tempfile,shutil
from concurrent.futures import ProcessPoolExecutor
def go(route):
    sys.path.insert(0,str(f.C6/'code'))
    import ekf
    rows=[]; ticks=None
    with tempfile.TemporaryDirectory() as tmp:
        if route=='B':
            d=Path(tmp); (d/'inputs').mkdir()
            shutil.copyfile(f.A/'supplementary_inputs/B.npz',d/'inputs/B.npz')
            shutil.copytree(f.C6/'calibration',d/'calibration')
            ekf.ROOT=d;ekf.CONFIG['filter']['routes']['B']={}
        for arm in ('H0','H1','H2'):
            ret,tr,chk=ekf.run(route,arm)
            if ticks is None:ticks=tr['t']
            assert np.array_equal(ticks,tr['t']) and np.isfinite(tr['p']).all() and np.isfinite(tr['h']).all()
            for p in (0.2,0.3,0.5):
                for a in (3.,5.,10.):
                    ok=(tr['p']*.01<=p)&(abs(tr['h'])<=a)
                    rate=100*ok.mean(axis=0)
                    rows.append(dict(route=route,arm=arm,limit_m=p,limit_deg=a,n_rf=len(ticks),n_initializations=len(rate),median_pct=np.median(rate),min_pct=rate.min(),max_pct=rate.max()))
    return rows
if __name__=='__main__':
    f.check_inputs()
    with ProcessPoolExecutor(3) as ex: df=pd.DataFrame(sum(ex.map(go,['Loop','B','Zigzag']),[]))
    df.to_csv('paired_baseline.csv',index=False)
    print(df.query('limit_m==.3 and limit_deg==5').round(2).to_string(index=False))
