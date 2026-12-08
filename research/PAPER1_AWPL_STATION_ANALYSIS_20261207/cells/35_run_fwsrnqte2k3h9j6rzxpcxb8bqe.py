# cell 35 | run run_fwsrnqte2k3h9j6rzxpcxb8bqe | status succeeded | admitted 2026-12-07T10:44:48.676Z
# nadir의 A(0°)·B(90°) co-pol 전력으로 포트 이득 보정값을 구하고 fit 파라미터 변화 확인
# group: 포트 이득 보정 확인, heading 역산 오차, 잡음 주입, 수정 예측식
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import pandas as pd, numpy as np, os
wd=os.environ.get("CS_WORKDIR",".")+"/.cache"; pose=pd.read_csv(wd+"/eqcheck_pose.csv")
def fit(g, off=0.0):
    s=np.tanh((g.D.values+off)*np.log(10)/20); ph=np.deg2rad(g.psi_deg.values); A=np.c_[np.ones_like(ph),np.cos(2*ph),np.sin(2*ph)]
    co=np.linalg.lstsq(A,s,rcond=None)[0]; return co[0], np.hypot(co[1],co[2]), np.rad2deg(np.arctan2(co[2],co[1]))/2, (s-A@co).std(), s
nd=pose[pose.new_name=="R5/campaign_p012/P001"].sort_values("psi_deg")
print(nd[["rf_dir","psi_deg","fpA","fpB","D","s"]].round(2).to_string(index=False))
def near(g,ang): 
    d=np.abs((g.psi_deg-ang+180)%360-180); return g.loc[d.idxmin()]
A0=np.mean([near(nd,0).fpA, near(nd,180).fpA]); B90=np.mean([near(nd,90).fpB, near(nd,270).fpB])
Ax=np.mean([near(nd,90).fpA, near(nd,270).fpA]); Bx=np.mean([near(nd,0).fpB, near(nd,180).fpB])
print(f"\nnadir co-pol: A at 0/180 = {A0:.2f} dBm, B at 90/270 = {B90:.2f} dBm -> A-B = {A0-B90:+.2f} dB")
print(f"nadir cross-pol: A at 90/270 = {Ax:.2f} dBm, B at 0/180 = {Bx:.2f} dBm -> A-B = {Ax-Bx:+.2f} dB;  co/cross ratio A {A0-Ax:.1f} dB, B {B90-Bx:.1f} dB")
off=-(A0-B90)
for nm,o in (("no correction",0.0),("nadir co-pol offset",off)):
    s0,eta,p0,rms,_=fit(nd,o); print(f"{nm:22s}: offset {o:+.2f} dB -> s0 {s0:+.3f}, eta {eta:.3f}, psi0 {p0:+.1f} deg, rms {rms:.3f}")
# what limits eta at nadir: extremes of s and shape
s0,eta,p0,rms,s=fit(nd); print("\nnadir s extremes: max %.3f, min %.3f; |D| max %.1f dB"%(s.max(),s.min(),np.abs(nd.D).max()))
ph=np.deg2rad(nd.psi_deg.values-p0); ideal=np.cos(2*ph)
print("heading width where |s|>0.5: measured %.0f%% of poses, ideal cosine 67%%"%(100*np.mean(np.abs(s)>0.5)))
# per-station co-pol maxima of each port (imbalance where not saturated)
rows=[]
for nm,g in pose.groupby("new_name"):
    if len(g)<24: continue
    a=g.fpA.nlargest(4).mean(); b=g.fpB.nlargest(4).mean(); rows.append(dict(dx=g.dx.median(),Amax=a,Bmax=b,imb=a-b,Dmean=g.D.mean()))
t=pd.DataFrame(rows).sort_values("dx"); print("\nper-station co-pol maxima (mean of top 4 headings) and A-B:"); print(t.round(2).to_string(index=False))
print("median A-B of co-pol maxima: all %.2f dB; unsaturated (Amax<-78) %.2f dB"%(t.imb.median(), t[t.Amax<-78].imb.median()))

