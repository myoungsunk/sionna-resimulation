"""Standstill flag for a zero-rate update: odom position unchanged AND no nonzero /cmd_vel within +-0.5 s (bag record times)."""
import sqlite3,struct,numpy as np,os
ROOT=os.environ['BC2_ROOT']
def _tw(b):
    sec,nsec,n=struct.unpack_from('<iII',b,4); o=16+n; o+=(-(o-4))%8
    v=struct.unpack_from('<6d',b,o); return v
def still_flags(run,n_odom,ds):
    c=sqlite3.connect(f'file:{ROOT}/{run}/collection/rosbag/rosbag_0.db3?mode=ro',uri=True)
    tid=lambda nm: c.execute('select id from topics where name=?',(nm,)).fetchone()[0]
    to=np.array([r[0] for r in c.execute('select timestamp from messages where topic_id=? order by timestamp',(tid('/odom'),))])*1e-9
    C=[(r[0]*1e-9,_tw(bytes(r[1]))) for r in c.execute('select timestamp,data from messages where topic_id=? order by timestamp',(tid('/cmd_vel'),))]
    tc=np.array([x[0] for x in C]); act=np.array([abs(x[1][0])>1e-4 or abs(x[1][5])>1e-4 for x in C])
    if len(to)!=n_odom:  # match inputs(): keep /odom messages whose header stamp is also an /imu stamp
        import load
        Os=np.array([d['stamp_ns'] for d in load.bag(run,'/odom')]); Is=np.array([d['stamp_ns'] for d in load.bag(run,'/imu')])
        to=to[np.isin(Os,Is)]
    assert len(to)==n_odom
    ta=tc[act]; j=np.searchsorted(ta,to); near=np.zeros(len(to),bool)
    for jj in (j-1,j):
        ok=(jj>=0)&(jj<len(ta)); near[ok]|=np.abs(ta[jj[ok]]-to[ok])<0.5
    mov=np.abs(ds)>1e-6; k=int(0.5/0.049); movw=np.convolve(mov,np.ones(2*k+1),'same')>0
    return (~near)&(~movw)
if __name__=='__main__':
    import sys; sys.path.insert(0,'.')
    from ekf_meas import inputs
    for run in ['B','C2']:
        U=inputs(run); f=still_flags(run,len(U),U.ds.values); g=U.wz.values
        print(run,'still frac %.3f (%.0f s)'%(f.mean(),f.sum()*0.049),'gyro during still: mean %.3f std %.3f dps'%(np.rad2deg(g[f].mean()),np.rad2deg(g[f].std())),
              'moving gyro std %.2f'%np.rad2deg(g[~f].std()))
        # segments of still
        d=np.diff(np.r_[0,f.astype(int),0]); s=np.where(d==1)[0]; e=np.where(d==-1)[0]; L=(e-s)*0.049
        print('  still periods n %d, median %.1f s, >=2 s: %d'%(len(L),np.median(L),(L>=2).sum()))
