"""Exp 1: unknown initial heading. Only the filter's initial heading changes: error +-10/30/90 deg (sign alternates over the 20 seeds),
initial sigma equal to that error. Dead reckoning (H0) cannot observe it. v4 geometry."""
from v5common import *
OUT=os.path.join(os.environ.get('WORK','.'),'out'); rows=[]
RUNS=os.environ.get('RUNS','B,C2').split(',')
for run in RUNS:
    U,Tr,X=load_run(run)
    for seg,a,b in segments(run,X,Tr):
        for off in [0,10,30,90]:
            for name in ['H0','H1','H2s pose','H2 M5 kappa','H2 M4 pose']:
                per,ex,tr,(tt,eh)=run_arm(name,run,U,X,Tr,a,b,psi0_off_deg=off,psi0_sig_deg=max(off,3),zupt=True)
                ae=np.abs(eh); t=tt-tt[0]; last=t>t[-1]-60
                def ct(th):
                    c=[]
                    for j in range(ae.shape[1]):
                        bad=np.where(ae[:,j]>th)[0]; c.append(np.nan if len(bad) and bad[-1]==len(t)-1 else (t[bad[-1]+1] if len(bad) else 0.0))
                    return np.array(c)
                conv=ct(5); c10=ct(10)
                rows.append(dict(run=run,seg=seg,init_err_deg=off,arm=name,head_rmse_deg=per.head_rmse.median(),
                    last60_rmse_deg=np.median(np.sqrt((eh[last]**2).mean(0))),
                    conv_s_median=np.nanmedian(conv) if np.isfinite(conv).any() else np.nan,
                    seeds_converged=int(np.isfinite(conv).sum()),conv10_s_median=np.nanmedian(c10) if np.isfinite(c10).any() else np.nan,seeds_conv10=int(np.isfinite(c10).sum()),flipped_180=int((ae[last].mean(0)>150).sum()),
                    xy_rmse_cm=100*per.xy_rmse.median()))
                r=rows[-1]; print(run,seg,off,name,'rmse %.2f last60 %.2f conv %.0f s (%d/20) flip %d'%(r['head_rmse_deg'],r['last60_rmse_deg'],r['conv_s_median'],r['seeds_converged'],r['flipped_180']),flush=True)
        pd.DataFrame(rows).round(3).to_csv(OUT+f'/exp1_init_heading_{"_".join(RUNS)}.csv',index=False)
