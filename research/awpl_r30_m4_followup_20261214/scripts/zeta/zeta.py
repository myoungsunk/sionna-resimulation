"""zeta1-3 integrity residuals over distance windows; detection of large GT heading error windows; 'new' detection beyond existing innovation checks. Diagnostic only."""
import os,sys,pickle
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load; sys.path.insert(0,'/home/user/work/r30w/zeta'); import wheels
from scipy.stats import chi2
C=pickle.load(open('/home/user/work/r30w/rc/sweep_cal.pkl','rb'))['CURRENT']; MS=Model(C['ST'],'M4')
B0,B1=Model4(C['ST'],'M4','elev').c; RW,SEP=0.033,0.287
def grad_r(x,y):
    dx,dy=x-AXd,y-AYd; d=np.sqrt(dx**2+dy**2+H**2); rho=np.hypot(dx,dy); g=B1*(1/(rho+1e-9)/d-rho/d**3)
    return dx/d+g*dx, dy/d+g*dy
rows=[]
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'
    D=pickle.load(open(f'/home/user/work/r30w/zeta/rec_{run}.pkl','rb')); m=D['meta']; Tr=m['Tr']; U=m['U']; X=m['X']
    try:
        J=wheels.read(f'{load.ROOT}/{run}/collection/rosbag/rosbag_0.db3'); w=wmm(run)
        jt=np.array([j[0] for j in J])*1e-9-w*1e-9; P=np.array([j[2] for j in J]); dphi=(P[:,1]-P[:,0])
    except TypeError: jt=None
    H2=D['H2']; tt=H2['tt']; trj=H2['trj'].astype(float); yawg=np.unwrap(Tr.yaw.values)
    u=U[(U.t>=m['t0'])&(U.t<=m['t1'])].reset_index(drop=True); assert len(u)==len(tt)+1 and np.allclose(u.t.values[1:],tt),(len(u),len(tt))
    ds=u.ds.values[1:]; wz=u.wz.values[1:]; dtu=np.diff(u.t.values); cum=np.r_[0,np.cumsum(np.abs(ds))]  # cum at tt index k -> cum[k+1]
    cumtt=cum[1:]
    rec=H2['rec']; ni=H2['rec_ni']; okk=H2['rec_ok']
    pri_t=H2['pri_t']; pst=H2['pri_st']; pP=H2['pri_P']
    Xs=X.set_index('txn')
    for L in (1.0,2.0):
        edges=np.arange(0,cumtt[-1],L)
        for a_,b_ in zip(edges[:-1],edges[1:]):
            ka,kb=np.searchsorted(cumtt,a_),np.searchsorted(cumtt,b_)
            if kb-ka<10: continue
            ta,tb=tt[ka],tt[kb-1]
            # zeta1: IMU vs wheel heading change (wheel scale fitted later per drive, GT-free)
            dimu=np.sum(wz[ka:kb]*dtu[ka:kb]); dwh=(np.interp(tb,jt,dphi)-np.interp(ta,jt,dphi)) if jt is not None else np.nan
            for si,seed in enumerate(m['SEEDS']):
                x,y,ps=trj[ka:kb,si,0],trj[ka:kb,si,1],trj[ka:kb,si,2]
                eh=np.rad2deg(np.angle(np.exp(1j*(ps-np.interp(tt[ka:kb],Tr.t,yawg)))))
                # existing checks over the window
                kk=(rec.t.values>=ta)&(rec.t.values<=tb)
                rs=kk&(rec.kind.values=='s'); rr=kk&(rec.kind.values=='r')
                ns,nr=rs.sum(),rr.sum()
                rej=(~okk[kk,si]).any()
                xs=ns>0 and ni[rs,si].sum()>chi2.ppf(0.99,ns); xr=nr>0 and ni[rr,si].sum()>chi2.ppf(0.99,nr)
                # zeta2: range change vs odom distance along filter heading
                gx,gy=grad_r(x,y); dpred=np.cumsum(ds[ka:kb]*(gx*np.cos(ps)+gy*np.sin(ps)))
                pk=(pri_t>=ta)&(pri_t<=tb); txs=H2['pri_txn'][pk]; tpk=pri_t[pk]
                rm=Xs.range_direct_m.reindex(txs).values; ok=np.isfinite(rm)&(rm>0.5)&(rm<15)
                z2=np.nan; z2n=np.nan
                if ok.sum()>=5:
                    idx=np.clip(np.searchsorted(tt[ka:kb],tpk[ok]),0,kb-ka-1)
                    e=rm[ok]-dpred[idx]; sd=cumtt[ka:kb][idx]-cumtt[ka]
                    if np.ptp(sd)>0.3*L:
                        A=np.c_[np.ones(len(sd)),sd]; c,res,*_=np.linalg.lstsq(A,e,rcond=None)
                        z2=c[1]*L
                # zeta3: change of s residual (prior state) between window ends
                sm=Xs.s.reindex(txs).values; okS=np.isfinite(sm); z3=np.nan
                if okS.sum()>=10:
                    hs=MS.hs(pst[pk][okS,si,0],pst[pk][okS,si,2])[0]; e=sm[okS]-hs; z3=e[-5:].mean()-e[:5].mean()
                sigh=np.rad2deg(np.sqrt(pP[pk][:,si,2]).mean()) if pk.any() else np.nan
                rows.append(dict(run=run,L=L,seed=seed,ta=ta,tb=tb,abs_eh=np.abs(eh).mean(),max_eh=np.abs(eh).max(),sig_h=sigh,
                    ns=ns,nr=nr,rej=rej,xs=xs,xr=xr,dimu=np.rad2deg(dimu),dwh_raw=dwh,z2=z2,z3=z3))
    print(run,flush=True)
R=pd.DataFrame(rows)
# zeta1 with per-drive wheel scale (GT-free LS of IMU change on wheel diff)
R['z1']=np.nan
for (run,L),g in R.groupby(['run','L']):
    if g.dwh_raw.isna().all(): continue
    c=np.sum(g.dimu*g.dwh_raw)/np.sum(g.dwh_raw**2); R.loc[g.index,'z1']=g.dimu-c*g.dwh_raw; R.loc[g.index,'wheel_c']=c
R.to_pickle('/home/user/work/r30w/zeta/zeta_windows.pkl'); print(len(R))
