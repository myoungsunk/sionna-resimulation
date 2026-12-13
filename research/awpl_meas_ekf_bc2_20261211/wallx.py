import os
import sys; from load import *
import pickle
def wall_x(run):
    S=pickle.load(open(os.path.join(os.environ.get('WORK','.'),f'scans_{run}.pkl'),'rb')); w=wmm(run)
    L=lidar(run); L=L[L.ok].sort_values('t'); Lt=L.t.values
    rows=[]
    for (st,amin,ainc,r) in S:
        t=(st-w)*1e-9
        j=np.searchsorted(Lt,t); cand=[k for k in (j-1,j) if 0<=k<len(Lt)]
        if not cand: continue
        k=min(cand,key=lambda k:abs(Lt[k]-t))
        if abs(Lt[k]-t)>0.12: continue
        x,y,yaw,hxx=L.fx.values[k],L.fy.values[k],L.fyaw.values[k],L.hxx.values[k]
        th=amin+ainc*np.arange(len(r)); ok=np.isfinite(r)&(r>0.3)
        tw=yaw+th[ok]; rr=r[ok]
        lx=x+LASER_X*np.cos(yaw); ly=y+LASER_X*np.sin(yaw)
        px=lx+rr*np.cos(tw); py=ly+rr*np.sin(tw)
        rows.append(dict(t=t,fx=x,fy=y,fyaw=yaw,hxx=hxx,lxoff=LASER_X*np.cos(yaw),
            far=(rr*np.cos(tw))[(np.cos(tw)>0.97)&(np.abs(py)<0.8)&(px>8.5)],
            back=(rr*np.cos(tw))[(np.cos(tw)<-0.97)&(np.abs(py)<0.8)&(px<-1.0)]))
    return rows
if __name__=='__main__':
    out={}
    for run in ['B','C2']:
        R=wall_x(run)
        # calibrate wall x from well-observed early part
        cf=[r['fx']+r['lxoff']+np.median(r['far']) for r in R if r['hxx']>5 and len(r['far'])>=2 and r['fx']<2.0]
        cb=[r['fx']+r['lxoff']+np.median(r['back']) for r in R if r['hxx']>5 and len(r['back'])>=2 and r['fx']<2.0]
        print(run,'calib far wall',np.median(cf) if cf else None,len(cf),'back wall',np.median(cb) if cb else None,len(cb))
        out[run]=(R,np.median(cf) if cf else 10.21,np.median(cb) if cb else -2.05)
    pickle.dump(out,open(os.path.join(os.environ.get('WORK','.'),'wallx.pkl'),'wb'))
