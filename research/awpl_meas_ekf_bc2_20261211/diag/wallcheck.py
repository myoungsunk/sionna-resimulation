"""Map-free check of the GT with the raw /scan: per scan, fit the two corridor side walls (and the far end wall) as straight
lines in the robot body frame. Wall angle -> heading relative to the corridor axis; wall distances -> y (and x).
GT is used only to pick which scan points belong to which wall; the fitted angle/distance come from the raw ranges alone.
Reports, per run: corridor-axis angle in the GT (map ICP) frame, GT-yaw minus wall-yaw (after the run's delta), and
GT y / x minus wall-derived y / x."""
import os,sys,pickle,numpy as np; sys.path.insert(0,'/home/claude/meas')
import load
from load import LASER_X,wmm,lidar
from truth import truth
def tls(P):
    c=P.mean(0); U,S,Vt=np.linalg.svd(P-c,full_matrices=False); d=Vt[0]; n=np.array([-d[1],d[0]]); return c,d,n,S[1]/np.sqrt(len(P))
out=[]
for spec in sys.argv[1:]:
    root,run=spec.split(':'); load.ROOT=root
    Tr,delta=truth(run); S=pickle.load(open(f"{os.environ['WORK']}/scans_{run}.pkl",'rb')); w=wmm(run)
    L=lidar(run); L=L[L.ok]
    myaw=Tr.yaw.values+delta    # raw map-ICP yaw
    rows=[]; allp=[]
    for i,(st,amin,ainc,r) in enumerate(S):
        t=(st-w)*1e-9
        if t<Tr.t.iloc[0] or t>Tr.t.iloc[-1]: continue
        x,y,ps=np.interp(t,Tr.t,Tr.x),np.interp(t,Tr.t,Tr.y),np.interp(t,Tr.t,myaw)
        th=amin+ainc*np.arange(len(r)); ok=np.isfinite(r)&(r>0.3)&(r<10)
        bx=LASER_X+r[ok]*np.cos(th[ok]); by=r[ok]*np.sin(th[ok])
        gx=x+bx*np.cos(ps)-by*np.sin(ps); gy=y+bx*np.sin(ps)+by*np.cos(ps)
        rows.append((t,x,y,ps,bx,by,gx,gy))
        if i%10==0: allp.append(np.c_[gx,gy])
    A=np.vstack(allp)
    # side-wall y levels from the GT-registered cloud: two strongest |y| peaks
    near=A[(np.abs(A[:,0]-3)<4)]
    hy,ed=np.histogram(near[:,1],bins=np.arange(-3,3,0.02)); ctr=(ed[:-1]+ed[1:])/2
    yl=ctr[ctr>0.6][np.argmax(hy[ctr>0.6])]; yr=ctr[ctr<-0.6][np.argmax(hy[ctr<-0.6])]
    far=A[(np.abs(A[:,1])<0.8)]; hx,ex=np.histogram(far[:,0],bins=np.arange(6,14,0.02)); cx=(ex[:-1]+ex[1:])/2; xe=cx[np.argmax(hx)]
    R=[]
    for (t,x,y,ps,bx,by,gx,gy) in rows:
        rec=dict(t=t,x=x,y=y,ps=ps)
        for name,yw in (('L',yl),('R',yr)):
            k=(np.abs(gy-yw)<0.08)&(np.abs(gx-x)<3.0)
            if k.sum()<12: continue
            c,d,n,sig=tls(np.c_[bx[k],by[k]])
            if sig>0.02: continue
            ang=np.arctan2(d[1],d[0]); ang=(ang+np.pi/2)%np.pi-np.pi/2      # wall direction in body frame, mod pi
            rec['wyaw_'+name]=-ang; rec['dist_'+name]=abs(c@n)
        k=(np.abs(gx-xe)<0.08)&(np.abs(gy)<0.8)
        if k.sum()>=6:
            c,d,n,sig=tls(np.c_[bx[k],by[k]])
            if sig<0.02: rec['dist_E']=abs(c@n); rec['angE']=np.arctan2(d[1],d[0])
        R.append(rec)
    import pandas as pd
    D=pd.DataFrame(R)
    # wall-derived heading relative to the corridor; corridor axis angle in the GT frame = median(GT yaw - wall yaw)
    wy=np.nanmean(np.c_[D.get('wyaw_L',np.nan),D.get('wyaw_R',np.nan)],1)
    e=np.rad2deg(np.angle(np.exp(1j*(np.mod(D.ps+np.pi/2,np.pi)-np.pi/2-wy)))); axis=np.nanmedian(e); eh=e-axis
    # lateral: y from each wall distance, offset by that wall's level (constant); use both-wall mean
    yL=yl-D.get('dist_L',np.nan)*1.0; yR=yr+D.get('dist_R',np.nan)*1.0
    # distance perpendicular to wall uses the wall-frame; robot point is the base origin, so the body-frame normal distance is exact
    ey=100*(D.y-np.nanmean(np.c_[yL,yR],1))
    ex=100*(D.x-(xe-D.get('dist_E',np.nan))) if 'dist_E' in D else pd.Series([np.nan])
    q=lambda v:'%+.2f / %.2f'%(np.nanmedian(v),np.nanpercentile(np.abs(v-np.nanmedian(v)),95)) if np.isfinite(v).sum()>5 else 'n/a'
    nh=np.isfinite(wy).sum()
    print(f'{run:14s} scans {len(D):5d} | walls y {yr:+.2f}/{yl:+.2f} end x {xe:.2f} | corridor axis in GT frame {axis:+.2f} deg (n {nh}) | GT yaw - wall yaw med/p95dev {q(eh)} deg | GT y - wall y {q(ey)} cm | GT x - endwall x {q(ex)} cm (n {np.isfinite(ex).sum()})')
    out.append(dict(run=run,delta_deg=np.rad2deg(delta),corridor_axis_deg_in_map=axis,yaw_dev_p95=np.nanpercentile(np.abs(eh),95),
        y_off_cm=np.nanmedian(ey),y_dev_p95_cm=np.nanpercentile(np.abs(ey-np.nanmedian(ey)),95),
        x_off_cm=np.nanmedian(ex) if np.isfinite(ex).sum()>5 else np.nan,
        x_dev_p95_cm=np.nanpercentile(np.abs(ex-np.nanmedian(ex)),95) if np.isfinite(ex).sum()>5 else np.nan, n_yaw=int(nh), n_x=int(np.isfinite(ex).sum())))
    pd.DataFrame(out).round(3).to_csv(os.environ.get('WALLCHK_OUT','/tmp/wallcheck.csv'),mode='a',header=not os.path.exists(os.environ.get('WALLCHK_OUT','/tmp/wallcheck.csv')),index=False); out=[]
