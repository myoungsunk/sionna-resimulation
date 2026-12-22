import zipfile, numpy as np, pandas as pd
z=zipfile.ZipFile('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip'); rd=lambda n: pd.read_csv(z.open(n)); d=np.degrees
wr=lambda a:(np.asarray(a)+180)%360-180
p=rd('04_eq5_analysis/data/station_sweep_points.csv'); a=rd('01_measurement/angle_map_r5.csv'); t=rd('01_measurement/attempts_r5.csv')
m=p.merge(a,left_on=['station','rf_dir'],right_on=['attempt','rf_dir'],suffixes=('','_a')).merge(t[['attempt','h0_deg']],on='attempt')
print(len(m),'max|psi-(-h0+nom+eps)|',np.abs(wr(m.psi_deg+m.h0_deg-m.nominal_deg-m.eps_deg)).max(), 'yaw_source agree',(m.yaw_source==m.yaw_source_a).all(),'nominal agree',(m.nominal_deg==m.nominal_deg_a).all())
m['dev']=wr(m.psi_deg-m.nominal_deg); m['wall']=-m.wall_h_deg; m['camp']=m.station.str.split('/').str[1]
print(m.groupby('yaw_source').dev.agg(['size','mean','std','min','max']).round(3))
print('ODOM rows: eps==odom_yaw_err?',np.abs(m[m.yaw_source=='ODOM'].eps_deg-m[m.yaw_source=='ODOM'].odom_yaw_err_deg).max(),' heading_status',m.groupby(['yaw_source','heading_status']).size().to_dict())
print('ANCHOR rows: wall_h==h0?',(m[m.yaw_source=='ANCHOR'].wall_h_deg==m[m.yaw_source=='ANCHOR'].h0_deg).mean(),'stations w/o ANCHOR row',set(m.station)-set(m[m.yaw_source=='ANCHOR'].station))
print('h0: mean -h0 over 26 stations',-t.set_index('attempt').loc[sorted(set(m.station))].h0_deg.mean(), 'sd',t.set_index('attempt').loc[sorted(set(m.station))].h0_deg.std())
print('eps by nominal (LIDAR rows): mean',m[m.yaw_source=='LIDAR'].groupby(pd.cut(m.nominal_deg,[0,90,180,270,360])).eps_deg.agg(['mean','median','size']).round(3).to_string())
print('wall-(-h0) (=-(wall_h-h0)) by nominal', m.assign(q=-(m.wall_h_deg-m.h0_deg)).groupby(pd.cut(m.nominal_deg,[-1,0,90,180,270,360])).q.agg(['mean','median','size']).round(3).to_string())
s=m.groupby('station').agg(camp=('camp','first'),x=('x_m','first'),y=('y_m','first'),h0=('h0_deg','first'),offl=('dev','median'),offm=('dev','mean'),offw=('wall','median'),sd=('dev','std'))
print('station offset (median dev): mean %.3f sd %.3f min %.2f max %.2f'%(s.offl.mean(),s.offl.std(),s.offl.min(),s.offl.max()), s.offl.idxmin(), s.offl.idxmax(), '| within-sweep SD median',s.sd.median())
print('lidar-wall station: mean %.3f sd %.3f'%((m.dev-m.wall).groupby(m.station).median().mean(),(m.dev-m.wall).groupby(m.station).median().std()))
ms=m.sort_values(['station','nominal_deg']); st=ms.groupby('station').dev.diff(); print('step err SD: LIDAR-ish all',st.std()); 
ms['od']=ms.odom_yaw_err_deg-ms.h0_deg; print('step SD odom',ms.groupby('station').od.diff().std(),'wall',ms.groupby('station').wall.diff().std())
e=m.dev-m.groupby('station').dev.transform('mean'); w=m.wall-m.groupby('station').wall.transform('mean'); r=np.radians(m.psi_deg); X=np.c_[np.ones(len(m)),np.cos(r),np.sin(r),np.cos(2*r),np.sin(2*r)]; c=np.linalg.lstsq(X,e-w,rcond=None)[0]; print('lidar-wall demeaned SD',(e-w).std(),'1psi amp',np.hypot(c[1],c[2]),'2psi amp',np.hypot(c[3],c[4]))
# per-station 1psi amplitude of (lidar - wall) and of each vs nominal
amps=[]
for stn,q in m.groupby('station'):
    rr=np.radians(q.psi_deg); XX=np.c_[np.ones(len(q)),np.cos(rr),np.sin(rr)]
    for nm,v in (('l-w',q.dev-q.wall),('lidar',q.dev),('wall',q.wall)):
        cc=np.linalg.lstsq(XX,v,rcond=None)[0]; amps.append(dict(station=stn,k=nm,amp=np.hypot(cc[1],cc[2]),ph=d(np.arctan2(cc[2],cc[1]))))
A=pd.DataFrame(amps); print('per-station 1psi amp median/max:',A.groupby('k').amp.agg(['median','max']).round(3).to_dict())
# course check, 세 가지 스캔 헤딩 정의
for cp,q in s.groupby('camp'):
    if len(q)<2: continue
    b=np.polyfit(q.x,q.y,1)[0]; cd=d(np.arctan(b)); res=q.y-np.polyval(np.polyfit(q.x,q.y,1),q.x); se=d(res.std(ddof=2)/np.sqrt(((q.x-q.x.mean())**2).sum())) if len(q)>2 else np.nan
    print(cp,len(q),'course %.2f se %.2f | implied mount: sweep-median lidar %.2f, wall %.2f, 0deg pose(-h0) %.2f, sweep-mean %.2f'%(cd,se,q.offl.mean()-cd,q.offw.mean()-cd,-q.h0.mean()-cd,q.offm.mean()-cd), '| y range mm',(q.y.max()-q.y.min())*1000)
