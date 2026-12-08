# cell 45 | run run_fj8t4b8qw7x0y3wrjec0d11smk | status succeeded | admitted 2026-12-07T12:15:46.933Z
# 측정 대비 일치도: 새 RT(실측 map) vs 이전 일반 복도 simulation, 그리고 ψ₀ fit의 불확도
# group: RT(F6 실측 map) vs 측정 vs 이전 복도 simulation
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, pandas as pd, os
R="/mnt/user-data/uploads/F6_RT_INPUTS_FAFB12R5_20261207/"; wd=os.environ.get("CS_WORKDIR",".")+"/.cache"
mr=pd.read_csv(R+"F6_RX_COMPARISON_20261207/MATCHED_RX.csv"); pose=pd.read_csv(wd+"/eqcheck_pose.csv")
m=mr.merge(pose[["new_name","rf_dir","s","dx"]].rename(columns={"new_name":"attempt","s":"s_meas"}),on=["attempt","rf_dir"],how="inner")
T=lambda a,b: np.tanh((a-b)*np.log(10)/20); m["s_new"]=T(m.full_B_TX0_db,m.full_A_TX0_db); m["s_new_los"]=T(m.los_B_TX0_db,m.los_A_TX0_db)
o=np.load("/home/claude/fig3/obs.npz"); ox=o["x"]-10.0; oyaw=o["yaw"].astype(float); sx=np.unique(ox)
def old_s(key, dx, psi, mirror):
    j=sx[np.argmin(np.abs(sx-dx))]; sel=ox==j; yy=oyaw[sel]%360; ss=o[key][sel]; k=np.argsort(yy)
    q=(-psi if mirror else psi)%360; return np.interp(q, yy[k], ss[k], period=360)
def fit(psi,s):
    ph=np.deg2rad(psi); A=np.c_[np.ones_like(ph),np.cos(2*ph),np.sin(2*ph)]; c=np.linalg.lstsq(A,s,rcond=None)[0]; r=s-A@c
    return c[0],np.hypot(c[1],c[2]),np.rad2deg(np.arctan2(c[2],c[1]))/2,1-r.var()/s.var()
hyps=[(k,mi,sc) for k in ("H_full_tx0_s","H_full_tx1_s") for mi in (False,True) for sc in ("offset","angle")]
rows=[]; rng=np.random.default_rng(0)
for at,g in m.groupby("attempt"):
    if len(g)<24: continue
    psi=g.psi_deg.values; sm=g.s_meas.values; dx=g.dx.median(); r=dict(attempt=at,dx=dx)
    f=fit(psi,sm); r.update(m_s0=f[0],m_eta=f[1],m_psi0=f[2],m_R2=f[3])
    bs=[]; 
    for _ in range(400):
        i=rng.integers(0,len(g),len(g)); bs.append(fit(psi[i],sm[i])[2])
    bs=np.array(bs); r["psi0_se"]=np.std((bs-f[2]+90)%180-90)
    sn=g.s_new.values; fn=fit(psi,sn); r.update(new_corr=np.corrcoef(sm,sn)[0,1],new_rmsd=np.sqrt(((sm-sn)**2).mean()),new_eta=fn[1],new_psi0=fn[2])
    for k,mi,sc in hyps:
        so=old_s(k, dx if sc=="offset" else dx*2.2/1.568, psi, mi); fo=fit(psi,so); tag=f"{k[7:10]}_{'mir' if mi else 'asis'}_{sc}"
        r.update({tag+"_corr":np.corrcoef(sm,so)[0,1],tag+"_rmsd":np.sqrt(((sm-so)**2).mean()),tag+"_eta":fo[1],tag+"_psi0":fo[2]})
    rows.append(r)
t=pd.DataFrame(rows).sort_values("dx"); t["zone"]=pd.cut(t.dx.abs(),[0,0.75,1.9,4],labels=["<0.75","0.75-1.9",">1.9"])
print("old simulation hypotheses (median over %d attempts): corr / rms difference"%len(t))
tags=[c[:-5] for c in t.columns if c.endswith("_corr") and c!="new_corr"]
for tg in tags: print(f"  {tg:22s} corr {t[tg+'_corr'].median():+.3f}  rmsd {t[tg+'_rmsd'].median():.3f}")
best=max(tags,key=lambda tg:t[tg+"_corr"].median()); print("best old hypothesis:",best)
d180=lambda a,b: (a-b+90)%180-90
def summ(sub,lab):
    print(f"{lab:10s} n={len(sub):2d} | NEW RT: corr {sub.new_corr.median():.3f}, rmsd {sub.new_rmsd.median():.3f}, |d eta| {(sub.new_eta-sub.m_eta).abs().median():.3f}, |d psi0| {d180(sub.new_psi0,sub.m_psi0).abs().median():.1f} deg | OLD: corr {sub[best+'_corr'].median():.3f}, rmsd {sub[best+'_rmsd'].median():.3f}, |d eta| {(sub[best+'_eta']-sub.m_eta).abs().median():.3f}, |d psi0| {d180(sub[best+'_psi0'],sub.m_psi0).abs().median():.1f} deg")
summ(t,"all"); 
for z,sub in t.groupby("zone",observed=True): summ(sub,str(z))
print("attempts where NEW RT has higher corr than OLD: %d of %d; lower rmsd: %d of %d"%((t.new_corr>t[best+'_corr']).sum(),len(t),(t.new_rmsd<t[best+'_rmsd']).sum(),len(t)))
print("station-to-station corr with measured: eta NEW %.2f OLD %.2f ; psi0 NEW %.2f OLD %.2f"%(t.m_eta.corr(t.new_eta),t.m_eta.corr(t[best+'_eta']),t.m_psi0.corr(t.new_psi0),t.m_psi0.corr(t[best+'_psi0'])))
print("\nmeasured psi0 bootstrap standard error: median %.1f deg (near <0.75 m: %.1f, far >1.9 m: %.1f); nadir psi0 %.1f +/- %.1f deg, new RT at nadir %.1f deg"%(t.psi0_se.median(),t[t.zone=="<0.75"].psi0_se.median(),t[t.zone==">1.9"].psi0_se.median(),t[t.dx.abs()<0.05].m_psi0.iloc[0],t[t.dx.abs()<0.05].psi0_se.iloc[0],t[t.dx.abs()<0.05].new_psi0.iloc[0]))
print(t[["dx","m_psi0","psi0_se","new_psi0",best+"_psi0","m_eta","new_eta",best+"_eta","new_corr",best+"_corr"]].round(2).to_string(index=False))

