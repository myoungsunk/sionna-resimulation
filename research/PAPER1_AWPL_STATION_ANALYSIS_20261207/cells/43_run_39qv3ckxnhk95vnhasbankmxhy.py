# cell 43 | run run_39qv3ckxnhk95vnhasbankmxhy | status succeeded | admitted 2026-12-07T12:09:24.360Z
# RT(full, LoS)와 측정의 s 응답을 station별 3변수 fit으로 비교
# group: RT(F6 실측 map) vs 측정 vs 이전 복도 simulation
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd, os
R="/mnt/user-data/uploads/F6_RT_INPUTS_FAFB12R5_20261207/"; wd=os.environ.get("CS_WORKDIR",".")+"/.cache"
Hf=np.load(R+"results/H_full.npy",mmap_mode="r"); f=np.load(R+"results/frequencies_hz.npy"); print("H_full shape",Hf.shape,Hf.dtype,"freq n",len(f),"%.3f-%.3f GHz"%(f[0]/1e9,f[-1]/1e9))
mr=pd.read_csv(R+"F6_RX_COMPARISON_20261207/MATCHED_RX.csv"); pose=pd.read_csv(wd+"/eqcheck_pose.csv")
m=mr.merge(pose[["new_name","rf_dir","s","sd_s","dx"]].rename(columns={"new_name":"attempt","s":"s_meas"}),on=["attempt","rf_dir"],how="inner")
T=lambda a,b: np.tanh((a-b)*np.log(10)/20)
m["s_full_T0sw"]=T(m.full_B_TX0_db,m.full_A_TX0_db); m["s_los_T0sw"]=T(m.los_B_TX0_db,m.los_A_TX0_db)
m["s_full_T1"]=T(m.full_A_TX1_db,m.full_B_TX1_db); m["s_los_T1"]=T(m.los_A_TX1_db,m.los_B_TX1_db)
def fit(ph,s):
    A=np.c_[np.ones_like(ph),np.cos(2*ph),np.sin(2*ph)]; c=np.linalg.lstsq(A,s,rcond=None)[0]; r=s-A@c
    return c[0],np.hypot(c[1],c[2]),np.rad2deg(np.arctan2(c[2],c[1]))/2,r.std(),1-r.var()/s.var()
rows=[]
for at,g in m.groupby("attempt"):
    if len(g)<24: continue
    ph=np.deg2rad(g.psi_deg.values); r=dict(attempt=at,dx=g.dx.median(),n=len(g))
    for k in ("s_meas","s_full_T0sw","s_los_T0sw","s_full_T1","s_los_T1"):
        s0,eta,p0,rms,r2=fit(ph,g[k].values); r.update({k+"_s0":s0,k+"_eta":eta,k+"_psi0":p0,k+"_rms":rms,k+"_R2":r2})
    for k in ("s_full_T0sw","s_los_T0sw","s_full_T1","s_los_T1"):
        r[k+"_corr"]=np.corrcoef(g.s_meas,g[k])[0,1]; r[k+"_rmsd"]=np.sqrt(((g.s_meas-g[k])**2).mean())
    r["mp_T0sw"]=np.sqrt(((g.s_full_T0sw-g.s_los_T0sw)**2).mean()); r["mp_T1"]=np.sqrt(((g.s_full_T1-g.s_los_T1)**2).mean())
    rows.append(r)
t=pd.DataFrame(rows).sort_values("dx"); t.to_csv(wd+"/rt_vs_meas_fits.csv",index=False)
pd.set_option("display.width",260); pd.set_option("display.max_columns",60)
print("\nagreement with measured s (median over %d attempts):"%len(t))
for k in ("s_full_T0sw","s_los_T0sw","s_full_T1","s_los_T1"): print(f"  {k:12s}: corr {t[k+'_corr'].median():.3f}, rms difference {t[k+'_rmsd'].median():.3f}")
print("\nper station (TX0, ports swapped):"); print(t[["dx","s_meas_eta","s_full_T0sw_eta","s_los_T0sw_eta","s_meas_psi0","s_full_T0sw_psi0","s_los_T0sw_psi0","s_meas_s0","s_full_T0sw_s0","s_meas_R2","s_full_T0sw_R2","s_los_T0sw_R2","s_meas_rms","s_full_T0sw_rms","mp_T0sw","s_full_T0sw_corr","s_full_T0sw_rmsd"]].round(2).to_string(index=False))
t["zone"]=pd.cut(t.dx.abs(),[0,0.75,1.9,4],labels=["<0.75","0.75-1.9",">1.9"])
agg={c:"median" for c in ["s_meas_eta","s_full_T0sw_eta","s_los_T0sw_eta","s_meas_R2","s_full_T0sw_R2","s_los_T0sw_R2","s_meas_rms","s_full_T0sw_rms","s_los_T0sw_rms","mp_T0sw","s_full_T0sw_corr","s_full_T0sw_rmsd","s_full_T1_eta","s_full_T1_R2","s_full_T1_corr"]}
z=t.groupby("zone",observed=True).agg(agg); z["n"]=t.groupby("zone",observed=True).size(); print("\nby zone:"); print(z.round(3).T.to_string())
print("\n|psi0| medians by zone: meas",t.groupby("zone",observed=True).s_meas_psi0.apply(lambda v:v.abs().median()).round(1).to_dict()," RT full",t.groupby("zone",observed=True).s_full_T0sw_psi0.apply(lambda v:v.abs().median()).round(1).to_dict()," RT LoS",t.groupby("zone",observed=True).s_los_T0sw_psi0.apply(lambda v:v.abs().median()).round(1).to_dict())
print("corr of psi0 across stations meas vs RT full: %.2f ; eta: %.2f"%(t.s_meas_psi0.corr(t.s_full_T0sw_psi0),t.s_meas_eta.corr(t.s_full_T0sw_eta)))

