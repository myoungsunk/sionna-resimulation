# cell 01 | run run_dhwctswc1ts869gqg5ayk57mqe | status succeeded | admitted 2026-12-07T06:28:07.855Z
# 측정 A−B를 s로 변환하고 station별 (s0, η, ψ0) 적합
# group: Fig. 3 측정 응답: station별 3-parameter fit, simulation 이동 겹치기
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

def s_of(d): r=10**(np.asarray(d,float)/10); return (r-1)/(r+1)
def fit3(psi_deg,s):
    p=np.radians(psi_deg); A=np.c_[np.ones_like(p),np.cos(2*p),np.sin(2*p)]; c,*_=np.linalg.lstsq(A,s,rcond=None)
    return c[0],np.hypot(c[1],c[2]),0.5*np.degrees(np.arctan2(c[2],c[1])),(s-A@c).std()
st=pe[pe.metric=='fp'][['station_id','name','x0_m','y0_cm','fused_A_max_dbm','fused_B_max_dbm']].set_index('station_id')
rows=[]
for met in ('fp','early'):
    for sid,g in f[f.metric==met].groupby('station_id'):
        g=g[(g.flag_D=='FIT')&g.D.notna()]
        if len(g)<18: continue
        s0,eta,p0,rms=fit3(g.grid_deg.values,s_of(g.D.values))
        rows.append(dict(metric=met,station_id=sid,x=st.loc[sid,'x0_m'],y=st.loc[sid,'y0_cm'],n=len(g),s0=s0,eta=eta,psi0=p0,rms=rms,Amax=st.loc[sid,'fused_A_max_dbm'],Bmax=st.loc[sid,'fused_B_max_dbm'],flagD=sorted(f[(f.metric==met)&(f.station_id==sid)].flag_D.unique())))
fits=pd.DataFrame(rows).sort_values(['metric','x'])
pd.set_option('display.width',220)
print(fits[fits.metric=='fp'].drop(columns='metric').round(3).to_string(index=False))
print(fits[fits.metric=='early'][['station_id','n','s0','eta','psi0','rms']].round(3).to_string(index=False))
print(sorted(f.grid_deg.unique())[:5], f.grid_deg.min(), f.grid_deg.max(), f.flag_D.value_counts().to_dict())

