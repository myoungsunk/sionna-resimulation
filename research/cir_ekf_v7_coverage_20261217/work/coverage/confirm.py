from pathlib import Path
import numpy as np,pandas as pd, json
from scipy.stats import chi2
root=Path(__file__).resolve().parent
p=root.parents[1]/'outputs'/'CIR_coverage95'
d=pd.read_csv(p/'by_drive.csv');s=pd.read_csv(p/'summary.csv')
t=0;b=0
for r,q in d.groupby('run'):
    tv=None
    for i in q.itertuples():
        with np.load(root/f'{r}-{i.source}-1'/(i.method+'.npz'),allow_pickle=False) as z:
            e,P,ts=z['e'],z['P3'],z['t']
        if tv is None:tv=ts.copy()
        np.testing.assert_array_equal(ts,tv)
        assert i.n_times==len(tv) and i.seed_times==e.shape[0]*e.shape[1] and i.n_seeds==e.shape[1]==20
        x,y,w=np.moveaxis(e,-1,0)
        assert np.count_nonzero(w*w<=1.96**2*P[:,:,2,2])==i.yaw_hits
        a=P[:,:,0,0];u=P[:,:,0,1];c=P[:,:,1,1];det=a*c-u*u
        assert np.count_nonzero((c*x*x-2*u*x*y+a*y*y)<=-2*np.log(.05)*det)==i.xy_hits
        assert np.isclose(100*i.yaw_hits/i.seed_times,i.yaw_pct,atol=1e-12,rtol=0)
        assert np.isclose(100*i.xy_hits/i.seed_times,i.xy_pct,atol=1e-12,rtol=0)
        b+=i.seed_times
    t+=len(tv)
assert t==16710 and len(d)==596
for r in s.itertuples():
    z=d[d.method==r.method]
    if r.cohort=='R13':z=z[z.run.isin(['B','C2'])]
    if r.cohort=='R30':z=z[~z.run.isin(['B','C2'])]
    assert len(z)==r.n_runs
    for n in ['yaw','xy','pose','x','y']:
        pct=100*z[n+'_hits']/z.seed_times
        np.testing.assert_allclose([pct.mean(),(pct-95).abs().mean(),100*z[n+'_hits'].sum()/z.seed_times.sum()],[getattr(r,n+key) for key in ['_macro_pct','_mean_abs_gap_pp','_pooled_pct']],atol=1e-12,rtol=0)
print('PASS',len(d),t,b,len(s))
print(s[s.method.eq('SG000')][['cohort','yaw_hits','seed_times','yaw_macro_pct','yaw_pooled_pct']].to_string(index=False))
