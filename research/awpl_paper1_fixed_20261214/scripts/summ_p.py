import pandas as pd,numpy as np,glob,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'Liberation Serif','mathtext.fontset':'custom','mathtext.rm':'Liberation Serif','mathtext.it':'Liberation Serif:italic','pdf.fonttype':42})
D=pd.concat([pd.read_csv(f) for f in sorted(glob.glob('loso_*.csv')) if 'gate' not in f]); D.to_csv('station_drop_ekf_all_primary.csv',index=False)
base=D[D.set=='S26'].set_index('run'); d=D[D.set=='drop'].copy()
for v in ('head_rmse_deg','xy_rmse_cm','nees3'): d['d_'+v]=d[v]-base.loc[d.run,v].values
S=pd.read_csv('../st/station_sweep_loso.csv').set_index('station')
C=pd.read_csv('../st/station_influence.csv').set_index('station')
rows=[]
for st,g in d.groupby('dropped'):
    gi=g.set_index('run')
    rows.append(dict(station=st,dx=S.loc[st,'dx'],zone=S.loc[st,'zone'],kappa_s=g.kappa_s.iloc[0],
        dH_mean8=g.d_head_rmse_deg.mean(),dH_max8=g.d_head_rmse_deg.max(),dH_Loop=gi.loc['b_loop3_rf','d_head_rmse_deg'],dH_Zigzag=gi.loc['C2','d_head_rmse_deg'],
        dXY_mean8=g.d_xy_rmse_cm.mean(),dXY_Loop=gi.loc['b_loop3_rf','d_xy_rmse_cm'],dXY_Zigzag=gi.loc['C2','d_xy_rmse_cm'],dNEES_mean8=g.d_nees3.mean(),
        n_worse_0p2=int((g.d_head_rmse_deg>0.2).sum()),mirror=int(g.mirror_seeds.sum()),dH_mean8_CURRENT=C.loc[st,'dH_mean8']))
R=pd.DataFrame(rows).sort_values('dx').reset_index(drop=True); R.to_csv('station_influence_primary.csv',index=False)
pd.set_option('display.width',250); print(R.round(3).to_string()); print(base[['head_rmse_deg','xy_rmse_cm','kappa_s','mirror_seeds']].round(3))
print('corr PRIMARY vs CURRENT dH_mean8', np.corrcoef(R.dH_mean8,R.dH_mean8_CURRENT)[0,1])
fig,ax=plt.subplots(2,1,figsize=(7.16,4.6),sharex=True); x=R.dx.values
ax[0].bar(x,R.dH_mean8,0.06,label='8-drive mean',color='0.65'); ax[0].plot(x,R.dH_Loop,'o',ms=4,color='tab:red',label='Loop'); ax[0].plot(x,R.dH_Zigzag,'s',ms=4,color='tab:blue',label='Zigzag')
ax[0].axhline(0,color='k',lw=.6); ax[0].set_ylabel('Δ heading RMSE (°)'); ax[0].legend(fontsize=8,ncol=3,frameon=False)
ax[1].bar(x,R.dXY_mean8,0.06,color='0.65'); ax[1].plot(x,R.dXY_Loop,'o',ms=4,color='tab:red'); ax[1].plot(x,R.dXY_Zigzag,'s',ms=4,color='tab:blue'); ax[1].axhline(0,color='k',lw=.6)
ax[1].set_ylabel('Δ position RMSE (cm)'); ax[1].set_xlabel('Station $dx$ from anchor (m)')
for a in ax:
    for b in (-2,-0.8,0.8,2): a.axvline(b,color='0.75',ls=':',lw=.8)
fig.tight_layout(); fig.savefig('station_influence_primary.png',dpi=300)
