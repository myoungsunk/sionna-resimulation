"""P8 관측 모델(L3=M0)과 AWPL 현장 프로파일(M4)을 같은 주행 GT에서 평가: yaw 오프셋·부호, 시각 이동 민감도. 저장소 루트에서 실행. 읽기만."""
import sys,os,numpy as np,pandas as pd
sys.path.insert(0,'research/pol_heading_causal_20261221/P8/code'); sys.dont_write_bytecode=True
import common as C
HERE=os.path.dirname(os.path.abspath(__file__))
fw=C.forward(); h=lambda x,y,yaw:(fw.bank.q_map(C.to_map(np.column_stack((x,y,yaw))),C.V4_ANCHOR),)
# AWPL M4 프로파일 (station 26개, s_meas에 [1,cos2psi,sin2psi] 최소제곱) - model.py와 같은 식
S=pd.read_csv('artifacts/AWPL_STATION_SWEEP_EQ5_20261209/data/station_sweep_points.csv'); rows=[]
for st,g in S.groupby('station'):
    p=np.deg2rad(g.psi_deg.values); c=np.linalg.lstsq(np.c_[np.ones(len(p)),np.cos(2*p),np.sin(2*p)],g.s_meas.values,rcond=None)[0]; rows.append((g.dx_m.iloc[0],*c))
ST=np.array(sorted(rows)); 
def m4(x,psi):
    d=np.clip(x-C.ANCHOR[0],ST[0,0],ST[-1,0]); return np.interp(d,ST[:,0],ST[:,1])+np.interp(d,ST[:,0],ST[:,2])*np.cos(2*psi)+np.interp(d,ST[:,0],ST[:,3])*np.sin(2*psi)
out=[]
for run in sys.argv[1].split(','):
    U,X,T,(lo,hi),delta=C.load(run,None); X=X[np.isfinite(X.s)]; s=X.s.to_numpy(float); t=X.t.to_numpy(float)
    g=C.gt(T,t); my=g[:,2]+delta   # map-ICP yaw
    r=np.hypot(g[:,0]-C.ANCHOR[0],g[:,1]-C.ANCHOR[1])
    rms=lambda e: float(np.sqrt(np.mean(e**2)))
    o=dict(run=run,n=len(s),delta_old_deg=np.degrees(delta))
    for nm,yaw in (('old',g[:,2]),('m0',my),('m+2.3',my-np.radians(2.3)),('m-2.3',my+np.radians(2.3)),('m+1.8',my-np.radians(1.8))):
        o['L3_'+nm]=rms(s-h(g[:,0],g[:,1],yaw)[0]); o['M4_'+nm]=rms(s-m4(g[:,0],yaw))
    o['L3_signflip']=rms(-s-h(g[:,0],g[:,1],my-np.radians(2.3))[0]); o['L3_yawflip']=rms(s-h(g[:,0],g[:,1],-(my-np.radians(2.3)))[0])
    # best-fit constant yaw offset (grid) for each model
    off=np.radians(np.arange(-12,12.01,1.0))
    for nm,f in (('L3',lambda y:h(g[:,0],g[:,1],y)[0]),('M4',lambda y:m4(g[:,0],y))):
        e=[rms(s-f(my-a)) for a in off]; o[nm+'_best_m_deg']=np.degrees(off[int(np.argmin(e))]); o[nm+'_best_rms']=min(e)
    for tau in (-0.6,-0.3,-0.15,0.15,0.3,0.6):
        g2=C.gt(T,t+tau); o['L3_tau%+.2f'%tau]=rms(s-h(g2[:,0],g2[:,1],g2[:,2]+delta-np.radians(2.3))[0])
    far=r>=2; o['L3_far_m+2.3']=rms((s-h(g[:,0],g[:,1],my-np.radians(2.3))[0])[far]); o['M4_far_old']=rms((s-m4(g[:,0],g[:,2]))[far]); o['n_far']=int(far.sum())
    out.append(o); print(pd.Series(o).round(4).to_string(),flush=True); print()
pd.DataFrame(out).round(4).to_csv(HERE+'/conv_check.csv',index=False)
