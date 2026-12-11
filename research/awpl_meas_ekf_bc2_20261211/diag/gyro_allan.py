"""Gyro error budget. The bag has no stationary block (<3 s) and /imu wz is forced to exactly 0 when the robot stops,
so a stationary Allan variance is not possible. Instead: Allan deviation of the gyro-minus-mapICP heading error while driving."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ekf_meas import *
def adev(theta,dt,taus):
    out=[]
    for tau in taus:
        m=int(round(tau/dt))
        if m<1 or 2*m>=len(theta): out.append(np.nan); continue
        d=theta[2*m:]-2*theta[m:-m]+theta[:-2*m]; out.append(np.sqrt(np.mean(d**2)/(2*(m*dt)**2)))
    return np.array(out)
rows=[]
for run in ['B','C2']:
    U=inputs(run); D=pd.read_pickle(os.path.join(os.environ.get('WORK','.'),f'mapicp_{run}.pkl')).dropna(subset=['mx']).sort_values('t')
    print(run,'wz==0 fraction while moving (|ds|>0): %.3f'%np.mean(U.wz[np.abs(U.ds)>1e-5]==0))
    ig=np.r_[0,np.cumsum(0.5*(U.wz.values[1:]+U.wz.values[:-1])*np.diff(U.t.values))]
    dt=0.2; t=np.arange(D.t.min(),D.t.max(),dt)
    th=np.interp(t,U.t,ig)-np.interp(t,D.t,np.unwrap(D.myaw.values))     # rad, gyro minus truth heading
    taus=np.array([0.4,1,2,5,10,20,50,100,200]); a=np.rad2deg(adev(th,dt,taus))
    for tau,v in zip(taus,a): rows.append(dict(run=run,tau_s=tau,adev_deg_s=v))
    print('  Allan dev (deg/s) at tau',dict(zip(taus,np.round(a,4))))
    print('  ARW-like sigma at tau=1 s * sqrt(1 s) = %.3f deg/sqrt(s); min (bias instability bound) %.4f deg/s at tau %g s'%(a[1],np.nanmin(a),taus[np.nanargmin(a)]))
    # scale + bias fit of heading increments over 2 s
    tt=np.arange(D.t.min()+1,D.t.max()-1,2.0); dy=np.diff(np.interp(tt,D.t,np.unwrap(D.myaw.values))); dg=np.diff(np.interp(tt,U.t,ig))
    A=np.c_[dg,np.full(len(dg),2.0)]; k,c=np.linalg.lstsq(A,dy,rcond=None)[0]; r=dy-A@[k,c]
    print('  2-s increments: scale %.4f, bias %.4f deg/s, residual std %.3f deg per 2 s'%(k,np.rad2deg(c),np.rad2deg(r.std())))
pd.DataFrame(rows).round(5).to_csv(os.path.join(os.environ.get('WORK','.'),'out','gyro_allan_vs_mapicp.csv'),index=False)
# fit sigma^2(tau) = 3*Nq^2/tau^2 + N^2/tau + K^2*tau/3  (angle white noise incl. ICP + quantization, ARW, rate random walk)
A=pd.DataFrame(rows)
for run,g in A.groupby('run'):
    tau=g.tau_s.values; s2=np.deg2rad(g.adev_deg_s.values)**2
    from scipy.optimize import nnls
    M=np.c_[3/tau**2,1/tau,tau/3]; c,_=nnls(M/s2[:,None],np.ones(len(tau)))
    Nq,N,K=np.sqrt(c); print(run,'fit: angle white %.3f deg, ARW %.4f deg/sqrt(s), RRW %.5f deg/s/sqrt(s)'%(np.rad2deg(Nq),np.rad2deg(N),np.rad2deg(K)))
