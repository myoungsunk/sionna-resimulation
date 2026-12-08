# cell 26 | run run_172np1dvb9byg09tdv7v8nkexp | status succeeded | admitted 2026-12-07T09:45:00.256Z
# 남은 heading 의존성의 harmonic 분해 (station별 1ψ·2ψ 성분)
# group: P_A+P_B 합성 leading-edge ranging 검증 (11 station)
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import os, numpy as np, pandas as pd
wd = os.environ.get("CS_WORKDIR",".")+"/.cache"; df = pd.read_csv(wd+"/cir_sum_txn_b.csv")
def harm(c):
    out=[]
    for (st,x),g in df.groupby(["st","x"]):
        hm = g.groupby("hd")[c].median().dropna(); 
        if len(hm)<12: continue
        p = np.deg2rad(hm.index.values); A = np.c_[np.ones_like(p), np.cos(p), np.sin(p), np.cos(2*p), np.sin(2*p)]
        co,_,_,_ = np.linalg.lstsq(A, hm.values, rcond=None); res = hm.values - A@co
        out.append(dict(dx=x-5.3586, n=len(hm), a0=co[0], a1=np.hypot(co[1],co[2]), ph1=np.rad2deg(np.arctan2(co[2],co[1])),
                        a2=np.hypot(co[3],co[4]), ph2=np.rad2deg(np.arctan2(co[4],co[3]))/2, sd_raw=hm.std(), sd_res=res.std(), c1=co[1], s1=co[2]))
    return pd.DataFrame(out).sort_values("dx")
for c in ["b|strong (LDE)","b|SUM, -6"]:
    t = harm(c); print("\n",c); print(t.round(3).to_string(index=False))
t = harm("b|SUM, -6")
# lever-arm model: b = a0 + e*(dx/d0)*cos(psi+alpha) -> c1 = k*e*cos(alpha), s1 = -k*e*sin(alpha), k = dx/d0
k = t.dx/np.sqrt(1.568**2+t.dx**2)
A = np.c_[k, np.ones_like(k)]
for nm in ("c1","s1"):
    co = np.linalg.lstsq(A, t[nm].values, rcond=None)[0]; r = np.corrcoef(k, t[nm])[0,1]
    print(f"{nm}: slope vs dx/d0 = {co[0]:+.3f} m, offset {co[1]:+.3f} m, corr {r:+.2f}")

