import sys, numpy as np, pandas as pd
sys.path.insert(0,'code'); import calibrate as C
orig=C.correlation
def lag(t,r):
    ids=t.pose_row.to_numpy(); m=ids[1:]==ids[:-1]; r=np.asarray(r); return float(np.corrcoef(r[1:][m],r[:-1][m])[0,1])
def wrap(table,residual,channel):
    st=orig(table,residual,channel)
    r=pd.Series(np.asarray(residual),index=table.index); d=r-r.groupby(table.pose_row).transform('mean')
    c=lag(table,d); print(channel,'lag1',round(st['lag1'],3),'kappa',round(st['kappa'],2),'| pose-demeaned lag1',round(c,3),'kappa',round((1+c)/(1-c),2),'poses',st['poses'])
    return st
C.correlation=wrap
try: C.calibrate()
except Exception as e: print('after:',type(e).__name__,e)
