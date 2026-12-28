"""POST HOC, after the verdict."""
from worlds import *; r=pd.read_csv('/home/user/w/v2/res/b0.csv'); O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']
q=r[(r.s_world+r.r_world=='S2R1')&(r.arm=='DR+range+s')]; p={}
for d,g in q.groupby('drive'): h=g['head'].to_numpy(); m=np.array([np.median(np.delete(h,i)) for i in range(20)]); p[d]=np.mean(np.abs(h-m)<=np.maximum(.5,.15*h))
print('chance that a drive drawn from the simulation itself lies inside the tolerance of the simulation median',{k:round(p[k],2) for k in O},'mean',round(np.mean(list(p.values())),2))
W=[]
for d in O:
    z=np.load(f'/home/user/w/v2/res/b0_resid_{d}.npz'); P=z['P']; dd=np.abs(P[0]); pr=C22['fit'].pred(P[0],P[2]); s=z['s']; e0=s-pr; e2=z['d'][:,:,1]+e0; k=np.isfinite(e0); c=np.array([np.interp(P[0],KNOT,v) for v in C22['prof']]); hp=2*(-c[1]*np.sin(2*P[2])+c[2]*np.cos(2*P[2])); g=hp-P[1]*(c[3]+c[4]*np.cos(2*P[2])+c[5]*np.sin(2*P[2]))
    v=np.interp(dd if False else np.hypot(P[0],P[1]),kern.VK,C22['vs']); pull=lambda e,m:np.rad2deg(np.sum((g*e/v)[m])/np.sum((g*g/v)[m])); eh=z['srt']+z['hm']-pr; ert=z['srt']-pr; row=dict(drive=d,rms_meas=np.sqrt(np.mean(e0[k]**2)),rms_S2=np.sqrt(np.nanmean(e2[:,k]**2)),rms_RTharm=np.sqrt(np.mean(eh[k]**2)),rms_RT=np.sqrt(np.mean(ert[k]**2)),pull_meas=pull(e0,k),pull_S2_med=np.median([pull(e,k) for e in e2]),pull_S2_sd=np.std([pull(e,k) for e in e2]),pull_RTharm=pull(eh,k),corr_S2mean=np.corrcoef(np.nanmean(e2,0)[k],e0[k])[0,1])
    for n,m in(('near',dd<.8),('mid',(dd>=.8)&(dd<2)),('far',dd>=2)): row[f'meas_{n}']=np.sqrt(np.mean(e0[k&m]**2)); row[f'S2_{n}']=np.sqrt(np.nanmean(e2[:,k&m]**2))
    er=z['r']-(z['L']+C22['b0']+C22['b1']*z['F']); kr=np.isfinite(er); er2=z['d'][:,:,2]+er; row|=dict(r_mean_meas=100*np.mean(er[kr]),r_mean_sim=100*np.nanmean(er2[:,kr]),r_mean_sd=100*np.nanstd(np.nanmean(er2[:,kr],1)),r_sd_meas=100*np.std(er[kr]),r_sd_sim=100*np.mean(np.nanstd(er2[:,kr],axis=1)))
    ac=lambda e,lag:np.nanmean(e[lag:]*e[:-lag])/np.nanmean(e*e); row|={f'ac{l}s_{n}':np.mean([ac(np.where(k,x,np.nan),int(l/.3)) for x in E]) for l in(3,15,30,60) for n,E in(('m',[e0]),('S2',e2))}; W.append(row)
t=pd.DataFrame(W).set_index('drive'); pd.set_option('display.width',250); print(t.round(3).T.to_string()); t.to_csv('/home/user/w/v2/res/b0_post.csv')
