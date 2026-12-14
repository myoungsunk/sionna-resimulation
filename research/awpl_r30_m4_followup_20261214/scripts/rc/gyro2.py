import os,sys
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
rows=[]
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
    U=inputs(run); Tr,_=truth(run); u=U[(U.t>=Tr.t.min())&(U.t<=Tr.t.max())].reset_index(drop=True)
    yi=np.interp(u.t,Tr.t,np.unwrap(Tr.yaw.values)); st=np.abs(u.ds)<1e-6
    W=[]
    for ws in np.arange(u.t.iloc[0],u.t.iloc[-1]-20,10.0):
        m=((u.t>=ws)&(u.t<ws+20)).values; uu=u[m]; T_=uu.t.iloc[-1]-uu.t.iloc[0]
        g=(yi[m][-1]-yi[m][0])/T_; i=np.sum(uu.wz.values[1:]*np.diff(uu.t.values))/T_
        W.append((np.rad2deg(g),np.rad2deg(i-(yi[m][-1]-yi[m][0])/T_*0+0) - np.rad2deg(g)))
    W=np.array(W); g=W[:,0]; e=W[:,1]
    A=np.c_[np.ones(len(g)),np.maximum(g,0),np.minimum(g,0)]; c=np.linalg.lstsq(A,e,rcond=None)[0]
    rows.append(dict(run=run,net_yaw_deg=np.rad2deg(yi[-1]-yi[0]),frac_wz_zero=(u.wz==0).mean(),wz_zero_when_stopped=(u.wz[st]==0).mean() if st.any() else np.nan,
       frac_stopped=st.mean(),b_asym=c[0],k_pos=c[1],k_neg=c[2],turn_pos_share=(g>0).mean()))
R=pd.DataFrame(rows); R.to_csv('/home/user/work/r30w/rc/gyro_deadband_asym.csv',index=False); print(R.round(4).to_string())
