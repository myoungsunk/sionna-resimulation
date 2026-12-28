import os,sys,numpy as np,pandas as pd
os.environ.update(EQ5_DATA='/home/user/work/stage/eq5',WORK='/home/user/work/r30_work',BC2_ROOT='/home/user/work/stage/inputs')
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
import load; load.ROOT='/home/user/work/r30_root'
from truth import truth
MR='/home/user/work/mapref/wt/map_reference'
for run,mr in (('b_loop3_rf','b_loop3'),('c2orig_rf','c2orig')):
    Tr,delta=truth(run); M=pd.read_csv(f'{MR}/trajectories/{mr}_no_curtain.csv')
    print(run,'Tr t',Tr.t.min(),Tr.t.max(),len(Tr),'| map t',M.t_mono_s.min(),M.t_mono_s.max(),len(M),'delta_deg',np.rad2deg(delta))
    print(' Tr head', Tr.iloc[0][['x','y','yaw']].values.round(3),' map head', M.iloc[0][['x_m','y_m','yaw_rad']].values.round(3))
    t=M.t_mono_s.values; k=(t>=Tr.t.min())&(t<=Tr.t.max())
    dx=np.interp(t[k],Tr.t,Tr.x)-M.x_m.values[k]; dy=np.interp(t[k],Tr.t,Tr.y)-M.y_m.values[k]
    dh=np.rad2deg(np.angle(np.exp(1j*(np.interp(t[k],Tr.t,Tr.yaw)-M.yaw_rad.values[k]))))
    print(' overlap n',k.sum(),' Tr-map dx med %.3f p95|.| %.3f  dy med %.3f p95 %.3f  dyaw med %.2f p95 %.2f deg'%(np.median(dx),np.percentile(abs(dx),95),np.median(dy),np.percentile(abs(dy),95),np.median(dh),np.percentile(abs(dh),95)))
    # time lag scan
    best=[]
    for lag in np.r_[0.0,np.arange(-1.0,1.01,0.05)]:
        ex=np.interp(t[k]+lag,Tr.t,Tr.x)-M.x_m.values[k]; ey=np.interp(t[k]+lag,Tr.t,Tr.y)-M.y_m.values[k]
        best.append((np.sqrt(np.mean((ex-np.median(ex))**2+(ey-np.median(ey))**2)),lag))
    print(' lag0 %.4f'%best[0][0],' best',min(best[1:]))
    print(' map cols',list(M.columns))
