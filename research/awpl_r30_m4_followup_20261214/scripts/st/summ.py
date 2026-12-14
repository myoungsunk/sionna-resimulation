import pandas as pd,numpy as np,glob,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
D=pd.concat([pd.read_csv(f) for f in sorted(glob.glob('loso_*.csv'))]); D.to_csv('station_drop_ekf_all.csv',index=False)
base=D[D.set=='S26'].set_index('run'); d=D[D.set=='drop'].copy()
for v in ('head_rmse_deg','xy_rmse_cm','nees3'): d['d_'+v]=d[v]-base.loc[d.run,v].values
S=pd.read_csv('station_sweep_loso.csv').set_index('station')
paper=['b_loop3_rf','C2']
rows=[]
for st,g in d.groupby('dropped'):
    gi=g.set_index('run')
    rows.append(dict(station=st,dx=S.loc[st,'dx'],zone=S.loc[st,'zone'],loso_s_rms_M4=S.loc[st,'loso_s_rms_M4'],loso_r_rms_m=S.loc[st,'loso_r_rms_m'],kappa_s=g.kappa_s.iloc[0],
        dH_mean8=g.d_head_rmse_deg.mean(),dH_max8=g.d_head_rmse_deg.max(),dH_b_loop3=gi.loc['b_loop3_rf','d_head_rmse_deg'],dH_C2=gi.loc['C2','d_head_rmse_deg'],
        dXY_mean8=g.d_xy_rmse_cm.mean(),dXY_b_loop3=gi.loc['b_loop3_rf','d_xy_rmse_cm'],dXY_C2=gi.loc['C2','d_xy_rmse_cm'],dNEES_mean8=g.d_nees3.mean(),
        n_worse_0p2=int((g.d_head_rmse_deg>0.2).sum()),mirror=int(g.mirror_seeds.sum())))
R=pd.DataFrame(rows).sort_values('dx').reset_index(drop=True); R.to_csv('station_influence.csv',index=False)
pd.set_option('display.width',250); print(R.round(3).to_string()); print(base[['head_rmse_deg','xy_rmse_cm','kappa_s']].round(3))
fig,ax=plt.subplots(3,1,figsize=(10,9),sharex=True)
x=R.dx.values
ax[0].bar(x-0.025,R.dH_mean8,0.05,label='8-drive mean',color='0.6'); ax[0].plot(x,R.dH_b_loop3,'o',color='tab:red',label='b_loop3'); ax[0].plot(x,R.dH_C2,'s',color='tab:blue',label='C2')
ax[0].axhline(0,color='k',lw=.6); ax[0].set_ylabel('Δ heading RMSE (°)\nwhen station dropped'); ax[0].legend(fontsize=8,ncol=3)
ax[1].bar(x-0.025,R.dXY_mean8,0.05,color='0.6'); ax[1].plot(x,R.dXY_b_loop3,'o',color='tab:red'); ax[1].plot(x,R.dXY_C2,'s',color='tab:blue'); ax[1].axhline(0,color='k',lw=.6); ax[1].set_ylabel('Δ position RMSE (cm)')
ax[2].plot(x,R.loso_s_rms_M4,'k.-',label='sweep LOSO s RMS (M4, pose level)'); ax2=ax[2].twinx(); ax2.plot(x,R.loso_r_rms_m*100,'g.--',label='sweep LOSO range RMS'); ax2.set_ylabel('range LOSO RMS (cm)',color='g')
ax[2].set_ylabel('s LOSO RMS'); ax[2].set_xlabel('station dx from anchor (m)')
for a in ax:
    for b in (-2,-0.8,0.8,2): a.axvline(b,color='0.8',ls=':',lw=.8)
ax[0].set_title('Leave-one-station-out influence on EKF H2 M4 (baseline S26, DYF off), 20 seeds median; dotted lines: zone bounds 0.8 / 2.0 m',fontsize=9)
fig.tight_layout(); fig.savefig('station_influence.png',dpi=150)
