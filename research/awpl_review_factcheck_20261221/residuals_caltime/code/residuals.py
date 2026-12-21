"""Fact-check of reviewer §6.1/§6.3 residual statistics (read-only on C6 release)."""
import sys, json, importlib.util
from pathlib import Path
import numpy as np, pandas as pd
C6 = Path('/home/user/sionna-resimulation/research/awpl_c6_range_error_20261217')
spec = importlib.util.spec_from_file_location('ekf', C6/'code/ekf.py'); ekf = importlib.util.module_from_spec(spec); spec.loader.exec_module(ekf)
model = ekf.Model(pd.read_csv(C6/'calibration/stations_22.csv', float_precision='round_trip'))
AX, AY, H = ekf.AXd, ekf.AYd, ekf.H
OUT = Path(__file__).resolve().parent.parent/'out'

def lag1(e):
    e = np.asarray(e); return np.corrcoef(e[:-1], e[1:])[0,1] if len(e) > 2 else np.nan
def lag1_pairs(e, keep):
    e=np.asarray(e); m=keep; return np.corrcoef(e[:-1][m], e[1:][m])[0,1]

rows=[]; res={}
for route in ['Loop','Zigzag']:
    d=np.load(C6/f'inputs/{route}.npz'); txn=d['txn']; X=d['X']; Tr=d['Tr']; t0,t1=d['win']
    t,s,r=X[:,0],X[:,1],X[:,2]
    xr=np.interp(t,Tr[:,0],Tr[:,1]); yr=np.interp(t,Tr[:,0],Tr[:,2]); pr=np.interp(t,Tr[:,0],np.unwrap(Tr[:,3]))
    win=(t>=t0)&(t<=t1)
    hr,_,_=model.hr(xr,yr); er=r-hr
    hs,_,_=model.hs(xr,pr); es=s-hs
    rho=np.hypot(xr-AX,yr-AY)
    for wname,W in [('window',win),('all',np.ones_like(win))]:
        vr=W&np.isfinite(r)&(r>0.5)&(r<15); vs=W&np.isfinite(s)
        e=er[vr]; tv=txn[vr]
        out=dict(route=route,subset=wname,n_range=int(vr.sum()),mean_cm=100*e.mean(),rms_cm=100*np.sqrt((e**2).mean()),
                 neg_frac=100*(e<0).mean(),lag1_validseq=lag1(e),
                 lag1_consec_txn=lag1_pairs(e,np.diff(tv)==2),
                 n_txn_pairs=int((np.diff(tv)==2).sum()))
        bins=[rho[vr]<=0.8,(rho[vr]>0.8)&(rho[vr]<=2.0),rho[vr]>2.0]
        for nm,b in zip(['le0.8','0.8-2.0','gt2.0'],bins): out[f'mean_cm_{nm}']=100*e[b].mean(); out[f'n_{nm}']=int(b.sum())
        # horizontal-only variant (no H) for range check
        L2=rho**2; out['mean_cm_noH']=100*(r-(rho+model.c[0]+model.c[1]*1.0))[vr].mean() if False else np.nan
        p=es[vs]; ts=txn[vs]
        out.update(n_s=int(vs.sum()),s_mean=p.mean(),s_rms=np.sqrt((p**2).mean()),s_lag1_validseq=lag1(p),
                   s_lag1_consec_txn=lag1_pairs(p,np.diff(ts)==1))
        both=vr&vs
        out['corr_r_s_same_txn']=np.corrcoef(er[both],es[both])[0,1] if both.sum()>2 else np.nan
        out['n_both_same_txn']=int(both.sum())
        # pair range txn (A leg) with next polarization txn (txn+1) / nearest in time
        sidx={k:i for i,k in enumerate(txn)}
        pr_=[(er[i],es[sidx[txn[i]+1]]) for i in np.where(vr)[0] if txn[i]+1 in sidx and vs[sidx[txn[i]+1]]]
        a=np.array(pr_); out['corr_r_s_txn_plus1']=np.corrcoef(a[:,0],a[:,1])[0,1]; out['n_pairs_plus1']=len(a)
        pr_=[(er[i],es[sidx[txn[i]-1]]) for i in np.where(vr)[0] if txn[i]-1 in sidx and vs[sidx[txn[i]-1]]]
        a=np.array(pr_); out['corr_r_s_txn_minus1']=np.corrcoef(a[:,0],a[:,1])[0,1]
        # s interpolated to range times
        ti=t[vs]; out['corr_r_s_interp']=np.corrcoef(er[vr],np.interp(t[vr],ti,p))[0,1]
        rows.append(out)
    # range leg check
    res[route]=dict(range_txn_parity=np.unique(txn[np.isfinite(r)]%2).tolist(), s_finite=int(np.isfinite(s).sum()), n=len(txn),
                    range_nan_in_window=int((win&~np.isfinite(r)).sum()), gated_out=int((win&np.isfinite(r)&~((r>0.5)&(r<15))).sum()))
df=pd.DataFrame(rows); pd.set_option('display.width',250); pd.set_option('display.max_columns',60)
print(df.T.to_string()); print(json.dumps(res,indent=1))
df.to_csv(OUT/'residual_stats.csv',index=False)
