import os,sys
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
rows=[]
for i,r in ST.iterrows():
    Si=ST.drop(i).reset_index(drop=True); g=S[S.station==r.station]; d=dict(station=r.station,dx=r.dx,zone=['near','mid','far'][int(zidx(np.array([r.dx]))[0])],n_pose=len(g))
    for k in ('M4','M5'):
        e=g.s_meas.values-Model(Si,k).hs(g.dx_m.values+AXd,np.deg2rad(g.psi_deg.values))[0]; d[f'loso_s_rms_{k}']=np.sqrt(np.mean(e**2)); d[f'loso_s_bias_{k}']=e.mean()
    p=np.deg2rad(g.psi_deg.values); d['swing_s']=np.sqrt(r.a**2+r.b**2); d['c0']=r.c0
    tt=T[(T.new_name==r.station)&(T.rng>0.5)&(T.rng<15)]; e=tt.rng.values-Model4(Si,'M4','elev').hr(tt.dx.values+AXd,tt.dy.values+AYd)[0]
    d['loso_r_rms_m']=np.sqrt(np.mean(e**2)); rows.append(d)
R=pd.DataFrame(rows); R.to_csv('/home/user/work/r30w/st/station_sweep_loso.csv',index=False); print(R.round(3).to_string())
