# wheel speeds vs gyro per 0.5 s while commands are nonzero (npz from odomgap.py)
import numpy as np,sys
d=np.load(sys.argv[1]); tt=d['tt']; L=d['L']; R=d['R']; iy=d['iy']; ct=(d['ct']-d['jt'][0])/1e9; cv=d['cv']; cw=d['cw']
r=0.033; b=0.287
print('   t    vL     vR   wheel_w  gyro_w  ratio | cmd v w')
t=tt[0]
while t<tt[-1]-0.5:
    i,j=np.searchsorted(tt,[t,t+0.5]); k=np.searchsorted(ct,t+0.25)-1
    if j>i+2 and k>=0 and (abs(cv[k])>0 or abs(cw[k])>0):
        dt=tt[j]-tt[i]; vl=(L[j]-L[i])*r/dt; vr=(R[j]-R[i])*r/dt; ww=np.degrees((vr-vl)/b); gw=(iy[j]-iy[i])/dt
        print('%6.1f %6.3f %6.3f %7.1f %7.1f %6s | %.2f %.3f'%(t,vl,vr,ww,gw,('%.2f'%(gw/ww) if abs(ww)>1 else '-'),cv[k],cw[k]))
    t+=0.5
