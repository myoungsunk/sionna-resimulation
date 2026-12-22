# Independent 30% LE from raw H; compares against P4 CSVs. No P4/P3 code imported.
import sys, io, json, zipfile
import numpy as np, pandas as pd
REPO='D:/SLAM_bot'; RES=REPO+'/research/pol_heading_causal_20261221'; P4=RES+'/P4'
sys.path.insert(0,REPO)
def my_s(H):
    """H (pose, 257, rx) TX0. s=(Q_A-Q_B)/(Q_A+Q_B), A=RX1, B=RX0."""
    H=np.asarray(H); n=H.shape[0]; out=np.empty(n)
    w=np.hanning(257)
    for a in range(0,n,512):
        h=H[a:a+512]
        c=np.fft.ifft(h*w[None,:,None],n=1028,axis=1)
        m=np.abs(c)
        for i in range(len(h)):
            strong=np.argmax(m[i].max(axis=0))
            tr=m[i,:,strong]; thr=0.3*tr.max()
            k=int(np.nonzero(tr>=thr)[0][0])
            qB,qA=m[i,k,0]**2,m[i,k,1]**2
            out[a+i]=(qA-qB)/(qA+qB)
    return out
rms=lambda v: float(np.sqrt(np.mean(np.square(v))))
if __name__=='__main__':
    z=zipfile.ZipFile(REPO+'/deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip'); g='02_simulation/results/'
    HL=np.load(io.BytesIO(z.read(g+'H_LoS.npy')))[...,0]; HF=np.load(io.BytesIO(z.read(g+'H_full.npy')))[...,0]
    pw=pd.read_csv(io.BytesIO(z.read(g+'POWER.csv')))
    s4,s5=my_s(HL),my_s(HF)
    sp=pd.read_csv(P4+'/runs/station_poses.csv'); pdist=pd.read_csv(P4+'/runs/pose_distortion.csv.gz')
    print('station vs station_poses.csv: max|dsL4|',abs(s4-sp.s_L4).max(),'max|dsL5|',abs(s5-sp.s_L5).max())
    c=pdist[pdist.set=='CENTER']; print('vs pose_distortion CENTER:',abs(s4-c.s_L4.to_numpy()).max(),abs(s5-c.s_L5.to_numpy()).max())
    pw['s4'],pw['s5']=s4,s5
    p0=pd.read_csv(RES+'/P0/runs/pose_levels/pose_levels_899.csv')
    m=p0.merge(pw,left_on=['station','rf_dir'],right_on=['attempt','rf_dir'],suffixes=('_p0',''))
    print('n899',len(m),'dup keys',m.duplicated(['station','rf_dir']).sum(),'vs P0 max',abs(m.s4-m.s_L4).max(),abs(m.s5-m.s_L5).max())
    print('in899 flag agrees:', set(m.pose_id)==set(sp.pose_id[sp.in899]))
    ds=(m.s5-m.s4).to_numpy(); r=np.hypot(m.x_m-5.3564,m.y_m).to_numpy()
    print('RMS899',rms(ds),'RMS1106',rms(s5-s4))
    for lo,hi in ((0,1),(1,2),(2,9)):
        k=(r>=lo)&(r<hi) if lo else (r<=hi); k=(r>lo)&(r<=hi)
        print(f'r ({lo},{hi}] n={k.sum()} rms={rms(ds[k]) if k.any() else None} sumsq_frac={np.sum(ds[k]**2)/np.sum(ds**2):.4f}')
    print('unique r:',np.round(np.unique(r),3))
    import meas_ffd_forward as M
    bk=M._DirectBank([REPO+f'/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/{p}_bank.npz' for p in M.PORTS],'npz_257')
    def apsi(x,y,yawdeg,anchor):
        st=np.column_stack((x,y,np.deg2rad(yawdeg))); e=np.deg2rad([0,0,1.0])
        s=[bk.q_map(st+k*e,anchor) for k in (0,-1,1)]; return s[0],(s[2]-s[1])/np.deg2rad(2)
    s3,a=apsi(pw.x_m,pw.y_m,pw.yaw_deg,M.RT_ANCHOR); print('L3 vs my L4 max',abs(s3-s4).max(),' a_psi vs csv max',abs(a-c.a_psi.to_numpy()).max(), 'max|a|',abs(a).max())
    pw['a']=a; m=p0.merge(pw,left_on=['station','rf_dir'],right_on=['attempt','rf_dir'],suffixes=('_p0',''))
    for t in (1.0,0.5):
        k=abs(m.a)>=t; e=abs(np.rad2deg((m.s5-m.s4)/m.a))[k]; print(f'899 thr {t}: kept {100*k.mean():.1f}% med {e.median():.3f} p95 {e.quantile(.95):.3f} max {e.max():.2f}')
    # harmonic-derivative cross-check of a_psi (independent of FFD model): per station fit s4 = b + c cos2psi + d sin2psi + 4th
    out={}
    # other sets
    A=REPO+'/artifacts'; MT=A+'/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212'; PL=A+'/F6_RF_PACKAGE_20261210'
    sets=[('MEAS_B',MT+'/B',M.RT_ANCHOR,None),('MEAS_C2',MT+'/C2',M.RT_ANCHOR,None)]+[(f'PLAN_{t}',PL+'/'+t,M.RT_ANCHOR,None) for t in ('B','C2','C','D')]+[(k,P4+f'/server_raw_h/dynamic_{k}',M.V4_ANCHOR,0) for k in ('A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18')]
    allrows=[]
    for name,root,anc,al in sets:
        hl=np.load(root+'/H_LoS.npy',mmap_mode='r'); hf=np.load(root+'/H_full.npy',mmap_mode='r')
        shp=hl.shape
        if al is not None: hl,hf=hl[al],hf[al]
        hl,hf=np.asarray(hl[...,0]),np.asarray(hf[...,0])
        po=pd.read_csv(root+'/POSES.csv').rename(columns={'x_map_m':'x_m','y_map_m':'y_m'})
        a4,a5=my_s(hl),my_s(hf); q=pdist[pdist.set==name]
        s3,a=apsi(po.x_m,po.y_m,po.yaw_deg,anc)
        d=a5-a4; k=abs(a)>=1; e=abs(np.rad2deg(d/a))[k]
        print(f'{name:9s} shape {shp} n={len(po)} csv n={len(q)} max|dL4|={abs(a4-q.s_L4.to_numpy()).max():.2e} max|dL5|={abs(a5-q.s_L5.to_numpy()).max():.2e} L3-L4={abs(s3-a4).max():.2e} a_psi diff={abs(a-q.a_psi.to_numpy()).max():.2e} rms ds={rms(d):.4f} kept={100*k.mean():.0f}% he_med={np.median(e):.3f}')
        allrows.append(pd.DataFrame(dict(set=name,x=po.x_m,y=po.y_m,yaw=po.yaw_deg,s4=a4,s5=a5,a=a)))
    pd.concat(allrows).to_csv('b_other_sets.csv',index=False)
    pw[['pose_id','attempt','rf_dir','x_m','y_m','yaw_deg','s4','s5','a']].to_csv('b_station.csv',index=False)
    print('total poses',len(pw)+sum(len(x) for x in allrows))
