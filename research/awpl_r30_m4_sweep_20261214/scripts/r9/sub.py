"""Round 9 helpers: station subsets (sweep-only model), kappa sources. exec'd after run_v4.py prelude."""
PAIRS=[('R5/campaign_p012/P002','R5/campaign_p013/P001'),('R5/campaign_p019/P001','R5/campaign_p013/P007'),
       ('R5/campaign_p013/P008','R5/campaign_p019/P002'),('R5/campaign_p013/P009','R5/campaign_p019/P003')]
LUT5=['R5/campaign/P002','R5/campaign/P008','R5/campaign_p012/P001','R5/campaign_p013/P004','R5/campaign_p019/P004']
def positions(merge=True):
    names=list(ST.station); used=set(); pos=[]
    if merge:
        for a,b in PAIRS: pos.append([a,b]); used|={a,b}
    pos+=[[n] for n in names if n not in used]
    return sorted(pos,key=lambda m: ST.set_index('station').loc[m,'dx'].mean())
def subsets():
    P26=positions(False); P22=positions(True)
    i0=[i for i,m in enumerate(P22) if 'R5/campaign_p012/P001' in m][0]
    D={'S26':P26,'P22':P22}
    for k in (2,3,4): D[f'T{k}']=[m for i,m in enumerate(P22) if (i-i0)%k==0]
    D['LUT5']=[[n] for n in LUT5]; D['LUT5']=sorted(D['LUT5'],key=lambda m: ST.set_index('station').loc[m[0],'dx'])
    return D
def make_ST(members):
    I=ST.set_index('station'); rows=[]
    for m in members:
        g=S[S.station.isin(m)]; p=np.deg2rad(g.psi_deg.values); Xm=np.c_[np.ones(len(p)),np.cos(2*p),np.sin(2*p)]
        c,*_=np.linalg.lstsq(Xm,g.s_meas.values,rcond=None)
        tt=T[T.new_name.isin(m)]; r=tt.rng[(tt.rng>0.5)&(tt.rng<15)]
        q=I.loc[m]
        rows.append(dict(station='+'.join(m),members=m,dx=q.dx.mean(),dy=q.dy.mean(),c0=c[0],a=c[1],b=c[2],e0=q.e0.mean(),ea=q.ea.mean(),eb=q.eb.mean(),
            r_med=np.median(r),rbias=q.rbias.mean()))
    return pd.DataFrame(rows).sort_values('dx').reset_index(drop=True)
def zone_ms(L):
    v=L.groupby('z').e.apply(lambda e: np.mean(e**2)).reindex([0,1,2]).values
    if np.isnan(v).any(): v=np.where(np.isnan(v),np.nanmax(v),v)
    return v
def loso_sub(STs,kind):
    """R_ss zone (LOSO pose-level s ms + SIG_SP^2) and R_rr zone (LOSO per-txn range ms, elev model) within the subset."""
    rs,rr=[],[]
    for i,r in STs.iterrows():
        Si=STs.drop(i).reset_index(drop=True)
        g=S[S.station.isin(r.members)]; Mi=Model(Si,kind)
        e=g.s_meas.values-Mi.hs(g.dx_m.values+AXd,np.deg2rad(g.psi_deg.values))[0]; rs+=[(r.dx,v) for v in e]
        Mr=Model4(Si,'M4','elev'); tt=T[T.new_name.isin(r.members)&(T.rng>0.5)&(T.rng<15)]
        e=tt.rng.values-Mr.hr(tt.dx.values+AXd,tt.dy.values+AYd)[0]; rr+=[(r.dx,v) for v in e]
    Ls=pd.DataFrame(rs,columns=['dx','e']); Ls['z']=zidx(Ls.dx); Lr=pd.DataFrame(rr,columns=['dx','e']); Lr['z']=zidx(Lr.dx)
    return zone_ms(Ls)+SIG_SP**2, zone_ms(Lr)
def m5_resid(Tr,X,xmax=None):
    X=X[(X.ok==True)&np.isfinite(X.s)&(X.t>=Tr.t.min())&(X.t<=Tr.t.max())].sort_values('t')
    xx,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.yaw)); e=X.s.values-Model(ST,'M5').hs(xx,pp)[0]
    k=np.ones(len(e),bool) if xmax is None else xx<=xmax
    a,b=e[:-1],e[1:]; kk=k[:-1]&k[1:]
    return a[kk],b[kk]
