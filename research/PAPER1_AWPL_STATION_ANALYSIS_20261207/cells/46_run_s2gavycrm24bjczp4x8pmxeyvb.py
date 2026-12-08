# cell 46 | run run_s2gavycrm24bjczp4x8pmxeyvb | status succeeded | admitted 2026-12-07T12:16:20.395Z
# 새 RT의 채널에 측정과 같은 first-path 처리를 적용해 측정·이전 simulation과 다시 비교
# group: RT(F6 실측 map) vs 측정 vs 이전 복도 simulation
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd, os
R="/mnt/user-data/uploads/F6_RT_INPUTS_FAFB12R5_20261207/"; wd=os.environ.get("CS_WORKDIR",".")+"/.cache"
LE=0.3
def hann(n): return 0.5-0.5*np.cos(2*np.pi*np.arange(n)/(n-1))
def obs(H,tx=0):
    h=H[...,tx]; n=h.shape[1]; pad=np.zeros((h.shape[0],4*n,2),complex); pad[:,:n,:]=h*hann(n)[None,:,None]
    cir=np.fft.ifft(pad,axis=1)*n; mag=np.abs(cir); rx=mag.max(axis=1).argmax(axis=1)
    st=np.take_along_axis(mag,rx[:,None,None],axis=2)[:,:,0]; pk=st.max(axis=1); idx=(st>=LE*pk[:,None]).argmax(axis=1)
    p=np.abs(cir[np.arange(len(cir)),idx,:])**2; return (p[:,0]-p[:,1])/p.sum(axis=1)
mr=pd.read_csv(R+"F6_RX_COMPARISON_20261207/MATCHED_RX.csv")
for name in ("H_full","H_LoS"):
    H=np.load(R+f"results/{name}.npy")
    for tx in (0,1): mr[f"fp_{name[2:]}_tx{tx}"]=obs(H,tx)[mr.pose_id.values]
pose=pd.read_csv(wd+"/eqcheck_pose.csv")
m=mr.merge(pose[["new_name","rf_dir","s","dx"]].rename(columns={"new_name":"attempt","s":"s_meas"}),on=["attempt","rf_dir"],how="inner")
T=lambda a,b: np.tanh((a-b)*np.log(10)/20)
cand={"new RT, band power, full":T(m.full_B_TX0_db,m.full_A_TX0_db),"new RT, band power, LoS":T(m.los_B_TX0_db,m.los_A_TX0_db),
      "new RT, first path, full":-m.fp_full_tx0,"new RT, first path, LoS":-m.fp_LoS_tx0,"new RT, first path, full, TX1 as labeled":m.fp_full_tx1}
o=np.load("/home/claude/fig3/obs.npz"); ox=o["x"]-10.0; oyaw=o["yaw"].astype(float); sx=np.unique(ox)
def old_s(key, dx, psi):
    j=sx[np.argmin(np.abs(sx-dx))]; sel=ox==j; yy=oyaw[sel]%360; ss=o[key][sel]; k=np.argsort(yy); return np.interp((-psi)%360, yy[k], ss[k], period=360)
m["old_full"]=np.nan; m["old_los"]=np.nan
for at,g in m.groupby("attempt"):
    m.loc[g.index,"old_full"]=old_s("H_full_tx1_s",g.dx.median(),g.psi_deg.values); m.loc[g.index,"old_los"]=old_s("H_LoS_tx1_s",g.dx.median(),g.psi_deg.values)
cand["old corridor sim, first path, full"]=m.old_full; cand["old corridor sim, first path, LoS"]=m.old_los
for k,v in cand.items(): m[k]=v
def fit(psi,s):
    ph=np.deg2rad(psi); A=np.c_[np.ones_like(ph),np.cos(2*ph),np.sin(2*ph)]; c=np.linalg.lstsq(A,s,rcond=None)[0]; r=s-A@c
    return c[0],np.hypot(c[1],c[2]),np.rad2deg(np.arctan2(c[2],c[1]))/2,1-r.var()/s.var()
d180=lambda a,b:(a-b+90)%180-90
rows=[]
for at,g in m.groupby("attempt"):
    if len(g)<24: continue
    fm=fit(g.psi_deg.values,g.s_meas.values)
    for k in cand:
        fk=fit(g.psi_deg.values,g[k].values); rows.append(dict(attempt=at,dx=g.dx.median(),src=k,corr=np.corrcoef(g.s_meas,g[k])[0,1],rmsd=np.sqrt(((g.s_meas-g[k])**2).mean()),
            deta=abs(fk[1]-fm[1]),dpsi0=abs(d180(fk[2],fm[2])),eta=fk[1],psi0=fk[2],R2=fk[3],m_eta=fm[1],m_psi0=fm[2]))
t=pd.DataFrame(rows); t["zone"]=pd.cut(t.dx.abs(),[0,0.75,1.9,4],labels=["<0.75","0.75-1.9",">1.9"])
pd.set_option("display.width",250)
print("all 26 station attempts (medians):"); print(t.groupby("src").agg(corr=("corr","median"),rmsd=("rmsd","median"),d_eta=("deta","median"),d_psi0=("dpsi0","median"),eta=("eta","median"),R2=("R2","median")).round(3).loc[list(cand)].to_string())
for z in ("<0.75","0.75-1.9",">1.9"):
    print(f"\nzone {z}:"); print(t[t.zone==z].groupby("src").agg(corr=("corr","median"),rmsd=("rmsd","median"),d_eta=("deta","median"),d_psi0=("dpsi0","median"),eta=("eta","median"),psi0_abs=("psi0",lambda v:v.abs().median())).round(3).loc[list(cand)].to_string())
print("\nstation-to-station correlation with measured parameters:")
for k in cand:
    s=t[t.src==k]; print(f"  {k:42s} eta {s.m_eta.corr(s.eta):+.2f}  psi0 {s.m_psi0.corr(s.psi0):+.2f}")
a=t[t.src=="new RT, first path, full"].set_index("attempt"); b=t[t.src=="old corridor sim, first path, full"].set_index("attempt")
print("\nnew RT first-path full vs old sim full: higher corr in %d of %d attempts, lower rmsd in %d of %d"%((a["corr"]>b["corr"]).sum(),len(a),(a.rmsd<b.rmsd).sum(),len(a)))
print(a.sort_values("dx")[["dx","m_eta","eta","m_psi0","psi0","corr","rmsd"]].join(b[["eta","psi0","corr","rmsd"]],rsuffix="_old").round(2).to_string(index=False))
m.to_csv(wd+"/rt_meas_matched_fp.csv",index=False)

