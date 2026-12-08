# cell 47 | run run_h2wreb4v8gsaajj4htqnh6te3m | status succeeded | admitted 2026-12-07T12:52:21.821Z
# station 하나를 빼고 이웃 station으로 예측: 표 보간 vs 3변수 파라미터 보간
# group: 표 vs 3변수 모델 전이 시험, Fig. 4(a) 초안
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd, os
wd=os.environ.get("CS_WORKDIR",".")+"/.cache"; pose=pd.read_csv(wd+"/eqcheck_pose.csv")
S=[]
for nm,g in pose.groupby("new_name"):
    if len(g)<30: continue
    g=g.sort_values("psi_deg"); S.append(dict(name=nm,dx=g.dx.median(),psi=g.psi_deg.values,s=g.s.values,sd=np.sqrt((g.sd_s**2).mean())))
S.sort(key=lambda d:d["dx"])
def coef(psi,s):
    ph=np.deg2rad(psi); A=np.c_[np.ones_like(ph),np.cos(2*ph),np.sin(2*ph)]; return np.linalg.lstsq(A,s,rcond=None)[0]
def model(c,psi): ph=np.deg2rad(psi); return c[0]+c[1]*np.cos(2*ph)+c[2]*np.sin(2*ph)
def table(st,psi): return np.interp(psi%360, st["psi"], st["s"], period=360)
for st in S: st["c"]=coef(st["psi"],st["s"])
rms=lambda v: float(np.sqrt(np.mean(v**2)))
rows=[]
for k,t in enumerate(S):
    L=[u for u in S if u["dx"]<t["dx"]-0.15]; Rr=[u for u in S if u["dx"]>t["dx"]+0.15]
    if not L or not Rr: continue
    l=max(L,key=lambda u:u["dx"]); r=min(Rr,key=lambda u:u["dx"])
    if t["dx"]-l["dx"]>0.45 or r["dx"]-t["dx"]>0.45: continue
    w=(t["dx"]-l["dx"])/(r["dx"]-l["dx"]); psi=t["psi"]; s=t["s"]
    p_tab=(1-w)*table(l,psi)+w*table(r,psi); p_mod=model((1-w)*l["c"]+w*r["c"],psi)
    nn=l if w<0.5 else r
    same=[u for u in S if abs(u["dx"]-t["dx"])<0.1 and u["name"]!=t["name"]]
    rows.append(dict(dx=t["dx"],gapL=t["dx"]-l["dx"],gapR=r["dx"]-t["dx"],tab_interp=rms(s-p_tab),mod_interp=rms(s-p_mod),tab_nn=rms(s-table(nn,psi)),mod_nn=rms(s-model(nn["c"],psi)),
        own_fit=rms(s-model(t["c"],psi)),ideal=rms(s-np.cos(2*np.deg2rad(psi))),pkt=t["sd"],
        tab_repeat=rms(s-table(same[0],psi)) if same else np.nan, mod_repeat=rms(s-model(same[0]["c"],psi)) if same else np.nan,
        d_tab_mod=rms(p_tab-p_mod)))
t=pd.DataFrame(rows); t["zone"]=pd.cut(t.dx.abs(),[0,0.75,1.9,4],labels=["<0.75","0.75-1.9",">1.9"])
pd.set_option("display.width",220); print(t.drop(columns="zone").round(3).to_string(index=False))
cols=["tab_interp","mod_interp","tab_nn","mod_nn","own_fit","ideal","pkt"]
print("\nmedian rms by zone:"); z=t.groupby("zone",observed=True)[cols].median(); z["n"]=t.groupby("zone",observed=True).size(); print(z.round(3).to_string())
print("\nall targets (n=%d): median rms  table-interp %.3f | model-interp %.3f | table-nearest %.3f | model-nearest %.3f | own fit %.3f"%(len(t),t.tab_interp.median(),t.mod_interp.median(),t.tab_nn.median(),t.mod_nn.median(),t.own_fit.median()))
print("table better than model: interpolation %d of %d targets; nearest-station %d of %d"%((t.tab_interp<t.mod_interp).sum(),len(t),(t.tab_nn<t.mod_nn).sum(),len(t)))
print("pooled rms: table-interp %.3f, model-interp %.3f, table-nn %.3f, model-nn %.3f"%tuple(np.sqrt((t[c]**2).mean()) for c in ["tab_interp","mod_interp","tab_nn","mod_nn"]))
rp=t.dropna(subset=["tab_repeat"]); print("\nsame position, other attempt (n=%d): table %.3f, model %.3f (median rms); these targets' neighbour-interp: table %.3f, model %.3f"%(len(rp),rp.tab_repeat.median(),rp.mod_repeat.median(),rp.tab_interp.median(),rp.mod_interp.median()))
t.to_csv(wd+"/loso_table_vs_model.csv",index=False)

