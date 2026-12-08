# cell 41 | run run_xr7zpvv4ztg8d4tk7ahjz023tb | status succeeded | admitted 2026-12-07T11:55:29.711Z
# station별 2-parameter(η, ψ₀) fit과 3-parameter fit의 잔차 비교, 거리별 R_ss 후보값
# group: 회전 불변성 그림(range vs s), 2/3-변수 fit 잔차
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import pandas as pd, numpy as np, os
wd=os.environ.get("CS_WORKDIR",".")+"/.cache"; pose=pd.read_csv(wd+"/eqcheck_pose.csv")
rows=[]
for nm,g in pose.groupby("new_name"):
    if len(g)<24: continue
    ph=np.deg2rad(g.psi_deg.values); s=g.s.values
    A3=np.c_[np.ones_like(ph),np.cos(2*ph),np.sin(2*ph)]; c3=np.linalg.lstsq(A3,s,rcond=None)[0]; r3=s-A3@c3
    A2=A3[:,1:]; c2=np.linalg.lstsq(A2,s,rcond=None)[0]; r2=s-A2@c2
    rows.append(dict(dx=g.dx.median(),eta3=np.hypot(c3[1],c3[2]),psi0_3=np.rad2deg(np.arctan2(c3[2],c3[1]))/2,s0=c3[0],rms3=r3.std(),
                     eta2=np.hypot(*c2),psi0_2=np.rad2deg(np.arctan2(c2[1],c2[0]))/2,rms2=np.sqrt((r2**2).mean()),pkt=np.sqrt((g.sd_s**2).mean()),ideal=np.sqrt(((s-np.cos(2*ph))**2).mean())))
t=pd.DataFrame(rows).sort_values("dx"); print(t.round(3).to_string(index=False))
t["zone"]=pd.cut(t.dx.abs(),[0,0.75,1.9,4],labels=["<0.75 m","0.75-1.9 m",">1.9 m"])
print(t.groupby("zone",observed=True).agg(n=("dx","size"),eta=("eta2","median"),psi0_abs=("psi0_2",lambda v:v.abs().median()),rms_ideal=("ideal","median"),rms2=("rms2","median"),rms3=("rms3","median"),pkt=("pkt","median")).round(3).to_string())
print("all stations: residual rms median: ideal cos2psi %.3f, 2-parameter %.3f, 3-parameter %.3f; packet sigma_s %.3f"%(t.ideal.median(),t.rms2.median(),t.rms3.median(),t.pkt.median()))
print("max |eta2-eta3| %.3f, max |psi0_2-psi0_3| %.2f deg"%((t.eta2-t.eta3).abs().max(),(t.psi0_2-t.psi0_3).abs().max()))

