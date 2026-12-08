# cell 29 | run run_yp182v49hk1rcbphnfyx91arx1 | status succeeded | admitted 2026-12-07T09:55:41.364Z
# station 내 heading별 range bias의 반복성·공간 연속성·harmonic 구성 조사
# group: clock offset(CI vs timestamp), heading별 range bias의 재현성
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import pandas as pd, numpy as np, os
D="/mnt/user-data/uploads/DATA_FUSION_20261206/"
p=pd.read_csv(D+"rf_probes_r5.csv", low_memory=False); ps=pd.read_csv(D+"physical_stations.csv")
xmap=dict(zip(ps.attempt, ps.x0_m))
p=p[p.txn_ok==1]; p["hd"]=10*(p.rf_dir.str[1:4].astype(int)-1)
key=["new_name","rf_dir","hd","txn"]
pw=p[p.probe!="POLL"].groupby(key+["route"]).fp_dbm.mean().unstack("route")
t=p.groupby(key).agg(leg=("pair_leg","first"),r=("range_direct_m","first"),d=("rx_dt_b_minus_a_m","first")).join(pw).reset_index().dropna(subset=["A","B","r","d"])
t["rA"]=np.where(t.leg=="A",t.r,t.r-t.d); t["rB"]=np.where(t.leg=="B",t.r,t.r+t.d)
t["rs"]=np.where(t.A>=t.B,t.rA,t.rB); t["fps"]=np.maximum(t.A,t.B); t["gap"]=(t.A-t.B)
t["x"]=t.new_name.map(xmap); t=t[(t.rs>1)&(t.rs<9)&t.x.notna()]; t["b"]=t.rs-np.sqrt(1.568**2+(t.x-5.3586)**2)
t["half"]=t.groupby(["new_name","rf_dir"]).cumcount()%2
cap=t.groupby(["new_name","x","rf_dir","hd"]).agg(b=("b","median"),n=("b","size"),sd=("b","std"),fps=("fps","median"),gap=("gap","median")).reset_index()
cap=cap[cap.n>=10]
h2=t.groupby(["new_name","rf_dir","half"]).b.median().unstack("half"); cap=cap.join((h2[0]-h2[1]).rename("dhalf"),on=["new_name","rf_dir"])
cap["bc"]=cap.b-cap.groupby("new_name").b.transform("median")
print("captures:",len(cap)," between-heading sd (station-centred, pooled): %.3f m; interleaved-half difference sd/sqrt2: %.3f m; within-capture txn sd median: %.3f m"%(cap.bc.std(), cap.dhalf.std()/np.sqrt(2), cap.sd.median()))
# 1) retries of the same heading inside one attempt (Pnnn vs Pnnn_R2)
rt=cap[cap.rf_dir.str.contains("_R")]; base=cap[~cap.rf_dir.str.contains("_R")].set_index(["new_name","hd"]).b
if len(rt): 
    dd=rt.b.values-base.reindex(list(zip(rt.new_name,rt.hd))).values; print("same-heading retries: n=%d, |diff| median %.3f, rms %.3f"%(np.isfinite(dd).sum(), np.nanmedian(np.abs(dd)), np.sqrt(np.nanmean(dd**2))))
c0=cap[~cap.rf_dir.str.contains("_R")]
prof=c0.pivot(index="hd",columns="new_name",values="bc")
# 2) repeated attempts at the same position
pairs=[("R5/campaign_p012/P002","R5/campaign_p013/P001"),("R5/campaign_p013/P007","R5/campaign_p019/P001"),("R5/campaign_p013/P008","R5/campaign_p019/P002"),
       ("R5/campaign_p013/P009","R5/campaign_p019/P003"),("R5/campaign_p013/P010","R5/campaign_p019/P004"),("R5/campaign/P008","R5/campaign_superseded/P008_recovered_20261205")]
print("\nrepeat attempts at the same position:")
for a,b in pairs:
    j=prof[[a,b]].dropna(); 
    if len(j)<8: print(a,b,"n",len(j)); continue
    dlt=j[a]-j[b]; print(f"x={xmap[a]:.2f}/{xmap[b]:.2f}  n={len(j)}  corr={j[a].corr(j[b]):+.2f}  sd_a={j[a].std():.3f} sd_b={j[b].std():.3f}  rms diff={np.sqrt((dlt**2).mean()):.3f}  station offset diff={c0[c0.new_name==a].b.median()-c0[c0.new_name==b].b.median():+.3f}")
# 3) neighbouring stations (0.3 m apart)
main=[n for n in prof.columns if "superseded" not in n and "p019" not in n and n!="R5/campaign_p012/P002"]; main=sorted(main,key=lambda n:xmap[n])
print("\nneighbour-station correlation of heading profiles (x, corr with next station):")
out=[]
for a,b in zip(main[:-1],main[1:]):
    j=prof[[a,b]].dropna()
    if len(j)>=20: out.append((round(xmap[a],2),round(xmap[b]-xmap[a],2),round(j[a].corr(j[b]),2)))
print(out); print("median neighbour corr:", np.median([o[2] for o in out]))
# 4) harmonic composition per station
rows=[]
for n in main:
    v=prof[n].dropna()
    if len(v)<30: continue
    ph=np.deg2rad(v.index.values); tot=v.var(ddof=0); r=dict(x=xmap[n],sd=v.std(ddof=0))
    for k in (1,2,3,4):
        A=np.c_[np.cos(k*ph),np.sin(k*ph)]; co=np.linalg.lstsq(A,v.values-v.mean(),rcond=None)[0]; r[f"a{k}"]=np.hypot(*co); r[f"share{k}"]=(np.hypot(*co)**2/2)/tot
        if k==2: r["ph2"]=np.rad2deg(np.arctan2(co[1],co[0]))/2
        if k==1: r["ph1"]=np.rad2deg(np.arctan2(co[1],co[0]))
    r["rest"]=1-sum(r[f"share{k}"] for k in (1,2,3,4)); rows.append(r)
hz=pd.DataFrame(rows).sort_values("x"); print("\nharmonic composition (strong-port b, 10 deg step):"); print(hz.round(3).to_string(index=False))
print("median shares: 1psi %.2f, 2psi %.2f, 3psi %.2f, 4psi %.2f, rest %.2f"%tuple(hz[[f"share{k}" for k in (1,2,3,4)]+["rest"]].median()))
# 5) covariates
cap["dfps"]=cap.fps-cap.groupby("new_name").fps.transform("median")
print("\ncorr(bc, strong-port power deviation) = %.2f ; corr(bc, |A-B| gap) = %.2f"%(cap.bc.corr(cap.dfps), cap.bc.corr(cap.gap.abs())))
print("by |A-B| power gap: ", cap.groupby(pd.cut(cap.gap.abs(),[0,3,6,10,15,40])).bc.agg(["median","std","size"]).round(3).to_dict("index"))
cap.to_csv(os.environ.get("CS_WORKDIR",".")+"/.cache/capture_bias.csv",index=False)

