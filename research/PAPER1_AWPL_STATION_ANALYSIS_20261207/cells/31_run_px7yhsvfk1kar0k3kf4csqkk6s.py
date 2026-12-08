# cell 31 | run run_px7yhsvfk1kar0k3kf4csqkk6s | status succeeded | admitted 2026-12-07T10:03:16.245Z
# CSV만으로 가능한 clock 보정 범위 평가: txn별 CI 잡음 크기와 전체 데이터의 clock offset 분포
# group: clock offset(CI vs timestamp), heading별 range bias의 재현성
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import pandas as pd, numpy as np, os
wd=os.environ.get("CS_WORKDIR",".")+"/.cache"; c=pd.read_csv(wd+"/clock_txn.csv")
K=0.299792458*(1e9/(128*499.2e6))*c.Treply.median()/2*1e-6   # m per ppm
c["deps"]=c.eps_ci-c.eps_aba; fit=np.polyfit(c.eps_aba,c.deps,1); c["res"]=c.deps-np.polyval(fit,c.eps_aba)
capres=c.groupby(["st","hd"]).res.agg(["median","std"])
print(f"m per ppm = {K:.3f}; deps = {fit[0]:+.4f}*eps_aba {fit[1]:+.3f} ppm")
print(f"per-txn residual of (eps_ci-eps_aba) around the line: sd {c.res.std():.4f} ppm = {K*c.res.std():.3f} m; within-capture sd median {capres['std'].median():.4f} ppm = {K*capres['std'].median():.3f} m; capture-median sd {capres['median'].std():.4f} ppm = {K*capres['median'].std():.3f} m")
# three versions on the staged subset (leg range, station-centred)
c["r_full"]=c.r_aba; c["r_slope"]=c.r_ci-K*fit[0]*c.eps_aba
for nm in ("r_ci","r_slope","r_full"):
    b=c[nm]-c.d0; cap=b.groupby([c.st,c.hd]).agg(["median","std"]); g=cap["median"].groupby("st")
    print(f"{nm:8s}: within-capture sd median {cap['std'].median():.3f} m, heading sd {g.std().median():.3f}, heading span {(g.max()-g.min()).median():.3f}")
# whole R5 data set: clock offset from probe timestamps
D="/mnt/user-data/uploads/DATA_FUSION_20261206/"; p=pd.read_csv(D+"rf_probes_r5.csv", low_memory=False); p=p[p.txn_ok==1]
M=1<<40; w=lambda d: ((d+M//2)%M)-M//2
key=["new_name","rf_dir","txn"]
o=p[p.probe.isin(["A1","A2","B1","B2"])].copy(); o["k"]=o.probe.str[1]
a=o.pivot_table(index=key,columns="k",values=["rx_hw","tx_planned"],aggfunc="first").dropna()
eps=(w((a[("rx_hw","2")]-a[("rx_hw","1")]).astype("int64"))/w((a[("tx_planned","2")]-a[("tx_planned","1")]).astype("int64"))-1)*1e6
e=eps.rename("eps").reset_index(); e=e[e.eps.abs()<30]
att=e.groupby("new_name").eps.agg(["median","min","max","size"]); att["range"]=att["max"]-att["min"]
print("\nclock offset (ppm) over the whole R5 set: median %.2f, 1-99%% %.2f..%.2f; within-attempt range median %.2f ppm, max %.2f ppm"%(e.eps.median(),e.eps.quantile(.01),e.eps.quantile(.99),att["range"].median(),att["range"].max()))
print("=> slope-only correction changes range by up to %.3f m across the set, %.3f m within a typical attempt"%(K*fit[0]*(e.eps.quantile(.99)-e.eps.quantile(.01)), K*fit[0]*att["range"].median()))
print(att.round(2).to_string())

