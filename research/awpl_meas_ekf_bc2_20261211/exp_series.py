"""Seed-median |heading error| time series for plotting: H0 and H2 M5 kappa_s, B full and C2 full, initial heading error 0 and 30 deg.
Same settings as exp_init.py / exp_time.py (v4 geometry, ZUPT on, 20 seeds; 30 deg: sign alternates over seeds, sigma0 = 30 deg)."""
from v5common import *
OUT=os.path.join(os.environ.get('WORK','.'),'out'); rows=[]
for run in ['B','C2']:
    U,Tr,X=load_run(run); seg,a,b=[s for s in segments(run,X,Tr) if s[0]=='full'][0]
    for off in [0,30]:
        res={}
        for name in ['H0','H2 M5 kappa']:
            _,_,_,(tt,eh)=run_arm(name,run,U,X,Tr,a,b,psi0_off_deg=off,psi0_sig_deg=max(off,3),zupt=True); res[name]=(tt,np.median(np.abs(eh),1))
        assert np.array_equal(res['H0'][0],res['H2 M5 kappa'][0])
        tt=res['H0'][0]
        rows.append(pd.DataFrame(dict(run=run,seg='full',init_err_deg=off,t_s=tt-tt[0],H0_deg=res['H0'][1],H2_M5_kappa_s_deg=res['H2 M5 kappa'][1])))
        print(run,off,len(tt),'end H0 %.2f H2 %.2f'%(res['H0'][1][-1],res['H2 M5 kappa'][1][-1]),flush=True)
pd.concat(rows).round(4).to_csv(OUT+'/exp_series_median_abs_heading_err.csv',index=False)
