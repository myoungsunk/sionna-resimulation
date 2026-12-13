"""Is /odom yaw or /odom angular z a wheel-only signal? (needed for a no-gyro run)"""
import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
import numpy as np
from load import bag
def yaw(q): x,y,z,w=q; return np.arctan2(2*(w*z+x*y),1-2*(y*y+z*z))
for run in ['B','C2']:
    O=bag(run,'/odom'); I=bag(run,'/imu')
    d=np.unwrap([yaw(o['q']) for o in O])-np.unwrap([yaw(i['q']) for i in I])
    wo=np.array([o['w'][2] for o in O]); g=np.array([i['w'][2] for i in I]); v=np.array([o['v'][0] for o in O]); t=np.array([o['stamp_ns'] for o in O])*1e-9
    L=6; A=np.column_stack([np.roll(g,k) for k in range(-L,L+1)])[L:-L]; c=np.linalg.lstsq(A,wo[L:-L],rcond=None)[0]
    print(f'{run}: /odom yaw - /imu orientation yaw: std {np.rad2deg(d.std()):.4f} deg (constant offset {np.rad2deg(d.mean()):.2f})')
    print(f'  /odom angular z vs /imu gyro z: corr {np.corrcoef(wo,g)[0,1]:.3f}; best FIR on gyro: lag0 {c[L]:.3f}, lag1 {c[L+1]:.3f}, rest |c|<{np.abs(np.r_[c[:L],c[L+2:]]).max():.3f}; resid {np.rad2deg(np.std(wo[L:-L]-A@c)):.2f} dps')
    print(f'  distinct values of v*dt: {len(np.unique(np.round((v*np.r_[np.nan,np.diff(t)])[1:],7)))} (encoder-quantised), of w*dt: {len(np.unique(np.round((wo*np.r_[np.nan,np.diff(t)])[1:],7)))}')
