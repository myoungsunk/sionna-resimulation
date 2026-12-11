"""Exp 2: heading error vs time, B full (939 s) and C2 full (483 s), initial heading known (v4 setting).
Median over 20 seeds of |heading error|. H0: linear fit of the median |e| after 60 s -> drift rate.
H2: bound = p95 of the median |e| after it first comes inside 10 deg. Crossover = time when the H0 fit reaches the H2 bound
(the observed crossing where the data reach it, else extrapolated)."""
from v5common import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
OUT=os.path.join(os.environ.get('WORK','.'),'out'); rows=[]; ARMS2=['H0','H2s pose','H2 M5 kappa','H2 M4 pose']
fig,axs=plt.subplots(2,1,figsize=(7,6.2),sharex=False)
for ax,run in zip(axs,['B','C2']):
    U,Tr,X=load_run(run); seg,a,b=[s for s in segments(run,X,Tr) if s[0]=='full'][0]
    tr={}
    for name in ARMS2:
        per,ex,_,(tt,eh)=run_arm(name,run,U,X,Tr,a,b,zupt=True); t=tt-tt[0]; m=np.median(np.abs(eh),1); tr[name]=(t,m)
        ax.plot(t,m,lw=1.2 if name!='H0' else 1.8,label=name)
    t,m0=tr['H0']; k=t>60; p=np.polyfit(t[k],m0[k],1); ax.plot(t,np.polyval(p,t),'k--',lw=0.8,label='H0 linear fit')
    for name in ARMS2:
        t,m=tr[name]; inside=np.where(m<10)[0]; st=t[inside[0]] if len(inside) else np.nan
        bnd=np.percentile(m[t>=st],95) if np.isfinite(st) else np.nan
        obs=np.nan
        if name!='H0' and np.isfinite(bnd):
            above=np.where(m0>bnd)[0]  # last time H0 goes from below to above for good
            if len(above) and above[-1]==len(t)-1:
                below=np.where(m0<=bnd)[0]; obs=t[below[-1]+1] if len(below) else 0.0
        rows.append(dict(run=run,arm=name,duration_s=round(t[-1],1),head_rmse_deg=per.head_rmse.median() if name=='H0' else None,
            median_abs_err_end_deg=m[-30:].mean(),inside10_from_s=st,bound_p95_deg=bnd,
            H0_drift_deg_per_min=p[0]*60,H0_fit_intercept_deg=p[1],
            crossover_fit_s=(bnd-p[1])/p[0] if name!='H0' and p[0]>0 else np.nan,crossover_observed_s=obs))
        print(rows[-1],flush=True)
    ax.set_title(f'{run} full: median |heading error| over 20 seeds (v4, h 1.568 m, ZUPT)',fontsize=9); ax.set_ylabel('deg'); ax.grid(alpha=.3); ax.legend(fontsize=7,ncol=3)
axs[-1].set_xlabel('time since start (s)'); fig.tight_layout(); fig.savefig(OUT+'/exp2_error_vs_time.png',dpi=150)
pd.DataFrame(rows).round(3).to_csv(OUT+'/exp2_error_vs_time.csv',index=False)
