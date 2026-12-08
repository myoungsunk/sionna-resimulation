# cell 32 | run run_mb02d46p4r8th8a2asrjamjg5h | status succeeded | admitted 2026-12-07T10:11:11.627Z
# station sweep에서 pose별 s 통계, station별 3-parameter fit, harmonic, heading 역산 오차 계산
# group: II장 수식 검증 6-panel 그림
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import pandas as pd, numpy as np, os
D="/mnt/user-data/uploads/DATA_FUSION_20261206/"
p=pd.read_csv(D+"rf_probes_r5.csv", low_memory=False); yp=pd.read_csv(D+"yaw_points.csv")
p=p[(p.txn_ok==1)&(p.probe!="POLL")]
key=["new_name","rf_dir","txn"]
pw=p.groupby(key+["route"]).fp_dbm.mean().unstack("route").dropna().reset_index()
pw["D"]=pw.A-pw.B; pw["s"]=np.tanh(pw.D*np.log(10)/20)
pose=pw.groupby(["new_name","rf_dir"]).agg(s=("s","mean"),sd_s=("s","std"),sd_D=("D","std"),D=("D","mean"),n=("s","size"),fpA=("A","mean"),fpB=("B","mean")).reset_index()
y=yp[["attempt","rf_dir","psi_deg","x0_m","rf_usable"]].rename(columns={"attempt":"new_name"})
pose=pose.merge(y,on=["new_name","rf_dir"],how="inner"); pose=pose[(pose.n>=15)&pose.psi_deg.notna()]
pose["dx"]=pose.x0_m-5.3586
print("poses",len(pose),"txns",int(pose.n.sum()),"attempts",pose.new_name.nunique()); print(pose[["s","sd_s","sd_D","psi_deg","dx"]].describe().round(3).T.to_string())
fits=[]; 
for nm,g in pose.groupby("new_name"):
    if len(g)<24: continue
    ph=np.deg2rad(g.psi_deg.values); A=np.c_[np.ones_like(ph),np.cos(2*ph),np.sin(2*ph)]
    co=np.linalg.lstsq(A,g.s.values,rcond=None)[0]; res=g.s.values-A@co
    eta=np.hypot(co[1],co[2]); psi0=np.rad2deg(np.arctan2(co[2],co[1]))/2
    r=dict(new_name=nm,dx=g.dx.median(),n=len(g),s0=co[0],eta=eta,psi0=psi0,rms=res.std(),share2=1-res.var()/g.s.var())
    for k in range(1,7):
        c2=np.linalg.lstsq(np.c_[np.cos(k*ph),np.sin(k*ph)],g.s.values-g.s.mean(),rcond=None)[0]; r[f"a{k}"]=np.hypot(*c2)
    fits.append(r)
fits=pd.DataFrame(fits).sort_values("dx"); print(fits.round(3).to_string(index=False))
pose=pose.merge(fits[["new_name","s0","eta","psi0","rms"]],on="new_name")
# inversion of eq (4): heading from s, branch nearest to the true heading
u=np.clip((pose.s-pose.s0)/pose.eta,-1,1); dl=np.rad2deg(np.arccos(u))/2
tru=pose.psi_deg.values; best=np.full(len(pose),np.inf); 
for sg in (1,-1):
    for k in (0,180):
        cand=pose.psi0.values+sg*dl.values+k; e=(cand-tru+180)%360-180
        best=np.where(np.abs(e)<np.abs(best),e,best)
pose["err"]=best; d=(pose.psi_deg-pose.psi0+90)%180-90; pose["Delta"]=d; pose["sens"]=np.abs(np.sin(2*np.deg2rad(d)))
pose["pred_res"]=np.rad2deg(pose.rms/(2*pose.eta*pose.sens.clip(0.02))); pose["pred_pkt"]=np.rad2deg(pose.sd_s/(2*pose.eta*pose.sens.clip(0.02)))
pose["sd_pred"]=np.log(10)/20*(1-pose.s**2)*pose.sd_D
print("\nsigma_s: measured vs 0.115(1-s^2)sigma_D: corr %.3f, median ratio %.3f; sigma_D median %.2f dB"%(pose.sd_s.corr(pose.sd_pred),(pose.sd_s/pose.sd_pred).median(),pose.sd_D.median()))
bins=[0,.2,.4,.6,.8,1.0]; pose["sb"]=pd.cut(pose.sens,bins)
print(pose.groupby("sb").agg(n=("err","size"),rms_err=("err",lambda v:np.sqrt((v**2).mean())),med_abs=("err",lambda v:v.abs().median()),pred_res=("pred_res","median"),pred_pkt=("pred_pkt","median")).round(2).to_string())
near=pose[pose.dx.abs()<1.5]; print("near (|dx|<1.5):"); print(near.groupby("sb").agg(n=("err","size"),rms_err=("err",lambda v:np.sqrt((v**2).mean())),med_abs=("err",lambda v:v.abs().median()),pred_res=("pred_res","median")).round(2).to_string())
wd=os.environ.get("CS_WORKDIR",".")+"/.cache"; os.makedirs(wd,exist_ok=True); pose.to_csv(wd+"/eqcheck_pose.csv",index=False); fits.to_csv(wd+"/eqcheck_fits.csv",index=False)

