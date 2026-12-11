"""Exp 4 (semi-synthetic): IMU grade sweep. Datasheet gyro noise added to the MEASURED gyro, the same for every arm.
White rate noise at the datasheet rate noise density; a constant bias per realisation (4 realisations, +-sigma).
'cal': bias left after a start-up zero-rate calibration = datasheet bias change over temperature x 5 K (ADIS16470: in-run bias stability);
'uncal': no calibration, bias = datasheet initial zero-rate offset tolerance. The filter's ARW and bias sigma0 include the added terms."""
from v5common import *
OUT=os.path.join(os.environ.get('WORK','.'),'out')
G={  # rate noise density dps/sqrt(Hz), cal bias dps, uncal bias dps (datasheet)
 'ADIS16470':(0.008,8/3600,None),
 'BMI088':(0.014,0.015*5,1.0),
 'ICM-20948':(0.015,0.05*5,5.0),
 'MPU-6050':(0.005,20/125*5,20.0)}
ZU=os.environ.get('ZUPT','0')=='1'; RUNS=os.environ.get('RUNS','B,C2').split(',')
rows=[]
for run in RUNS:
    U0,Tr,X=load_run(run); dt=np.median(np.diff(U0.t))
    for seg,a,b in segments(run,X,Tr):
        if seg=='lap2_partial': continue
        cases=[('measured',0.0,0.0)]+[(f'{g} {lvl}',nd,bias) for g,(nd,bc,bu) in G.items() for lvl,bias in [('cal',bc),('uncal',bu)] if bias is not None]
        for case,nd,bias in cases:
            nreal=1 if case=='measured' else 4
            for rz in range(nreal):
                rng=np.random.default_rng(100+rz); U=U0.copy()
                if case!='measured':
                    sgn=1 if rz%2==0 else -1
                    U['wz']=U0.wz+np.deg2rad(nd/np.sqrt(dt))*rng.standard_normal(len(U0))+np.deg2rad(sgn*bias)
                kw=dict(zupt=ZU,arw_deg=float(np.hypot(0.08,nd)),bg0_deg=float(np.hypot(0.03,bias)))
                for name in ['H0','H2s pose','H2 M5 kappa']:
                    per,ex,tr,_=run_arm(name,run,U,X,Tr,a,b,**kw)
                    rows.append(dict(zupt=ZU,run=run,seg=seg,imu=case,noise_density_dps_rtHz=nd,bias_dps=bias,realisation=rz,arm=name,
                        head_rmse_deg=per.head_rmse.median(),xy_rmse_cm=100*per.xy_rmse.median(),nees3=per.nees3.median()))
                    r=rows[-1]; print(run,seg,case,rz,name,'%.2f deg %.1f cm'%(r['head_rmse_deg'],r['xy_rmse_cm']),flush=True)
            pd.DataFrame(rows).round(4).to_csv(OUT+f'/exp4_raw_zupt{int(ZU)}_{"_".join(RUNS)}.csv',index=False)
