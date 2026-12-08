# 2026-12-08. Closed form (5) vs fit vs measurement, per station, against the distance from the point below the anchor.
# Input : derived/rt_meas_matched_fp.csv (in the session: $CS_WORKDIR/.cache/rt_meas_matched_fp.csv)
# Output: derived/closed_vs_fit_vs_meas_by_distance.csv
# Column prefixes: cL closed form, LoS (band power) | cF closed form, all paths (band power) | fL fit, LoS (band power)
#                  fF fit, all paths (band power)  | fLp fit, LoS (first path) | fFp fit, all paths (first path) | M measurement
# Suffixes: _s0 offset, _eta contrast, _psi alignment heading (deg). + port = B, - port = A (TX0, receive ports exchanged).
import os, numpy as np, pandas as pd
wd = os.environ.get("CS_WORKDIR", ".") + "/.cache"; m = pd.read_csv(wd + "/rt_meas_matched_fp.csv")
def h1(psi,y):
    ph=np.deg2rad(psi); A=np.c_[np.ones_like(ph),np.cos(2*ph),np.sin(2*ph)]; c=np.linalg.lstsq(A,y,rcond=None)[0]
    return c[0],np.hypot(c[1],c[2]),np.rad2deg(np.arctan2(c[2],c[1]))/2
def wrap(a): return (a+45)%90-45
def closed(psi,Qp,Qm):
    # per-port polarization pattern -> G, rho, axis heading -> first-order relations (5)
    Gp,bp,php=h1(psi,Qp); Gm,bm,phm=h1(psi,Qm); rp,rm=bp/Gp,bm/Gm; ap=php; am=ap+wrap(phm-90-ap)
    eta=(rp+rm)/2; g=(Gp-Gm)/(Gp+Gm); return g*(1-eta**2/2)-eta*(rp-rm)/4, eta, (ap+am)/2
rows=[]
for a,g in m.groupby('attempt'):
    g=g.sort_values('psi_deg'); psi=g.psi_deg.values
    QpL,QmL=10**(g.los_B_TX0_db.values/10),10**(g.los_A_TX0_db.values/10); QpF,QmF=10**(g.full_B_TX0_db.values/10),10**(g.full_A_TX0_db.values/10)
    cL=closed(psi,QpL,QmL); cF=closed(psi,QpF,QmF)
    fL=h1(psi,(QpL-QmL)/(QpL+QmL)); fF=h1(psi,(QpF-QmF)/(QpF+QmF))
    fFp=h1(psi,g['new RT, first path, full'].values); fLp=h1(psi,g['new RT, first path, LoS'].values); fM=h1(psi,g.s_meas.values)
    r=dict(att=a.replace('R5/',''),dx=g.dx.median())
    for nm,v in [('cL',cL),('cF',cF),('fL',fL),('fF',fF),('fLp',fLp),('fFp',fFp),('M',fM)]:
        r[nm+'_s0'],r[nm+'_eta'],r[nm+'_psi']=v[0],v[1],cL[2]+wrap(v[2]-cL[2]) if nm!='M' else wrap(v[2])
    rows.append(r)
t=pd.DataFrame(rows).sort_values('dx'); pd.set_option('display.width',300)
for p in ['eta','psi','s0']:
    print('\n=== %s : closed LoS | closed full(band) | fit LoS(band) | fit full(band) | fit LoS(fp) | fit full(fp) | meas'%p)
    print(t[['dx']+[k+'_'+p for k in ['cL','cF','fL','fF','fLp','fFp','M']]].round(3 if p!='psi' else 1).to_string(index=False))
def md(a,b,p): return (t[a+'_'+p]-t[b+'_'+p]).abs()
z=pd.cut(t.dx.abs(),[-1,0.75,1.9,9],labels=['<0.75','0.75-1.9','>1.9'])
out=[]
for lab,(a,b) in {'closed LoS vs fit LoS':('cL','fL'),'closed full vs fit full (band)':('cF','fF'),'fit LoS vs fit full (band)':('fL','fF'),'fit LoS vs fit full (first path)':('fLp','fFp'),'fit full(fp) vs meas':('fFp','M')}.items():
    for p in ['eta','psi','s0']:
        s=md(a,b,p).groupby(z,observed=True).median(); out.append(dict(pair=lab,param=p,**{k:round(v,3) for k,v in s.items()}))
print('\nmedian |difference| by distance zone'); print(pd.DataFrame(out).to_string(index=False))
t.to_csv(wd+'/closed_vs_fit_vs_meas_by_distance.csv',index=False)
