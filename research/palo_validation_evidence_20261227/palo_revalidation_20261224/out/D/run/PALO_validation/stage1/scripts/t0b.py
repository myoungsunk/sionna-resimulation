"""T0 보조: 반올림 전 자세(C6 입력 npz)로 다시 계산하면 저장값과 CSV 자릿수까지 같은지."""
from s1 import *
A=V/'stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'; M=model(33); d=pd.read_csv(CODE.parent/'results/meas_drive_epochs.csv.gz')
for r,f in dict(Loop=A/'c6_snapshot/inputs/Loop.npz',Zigzag=A/'c6_snapshot/inputs/Zigzag.npz',B=A/'supplementary_inputs/B.npz').items():
    z=np.load(f); X,T,w=z['X'],z['Tr'],z['win']; X=X[(X[:,0]>=w[0])&(X[:,0]<=w[1])&np.isfinite(X[:,1])]; x,y,p=(np.interp(X[:,0],T[:,0],T[:,k]) for k in (1,2,3)); e=d[d.route==r]; assert len(e)==len(x)
    out={}
    for n,fn in (('s_LoS',S),('dpsi_LoS',h_psi),('Hg_LoS',q_joint)):
        v=np.array([float('%.6g'%k) for k in fn(M,x,y,p)]); out[n]=(float(np.abs(v-e[n].values).max()),int((v!=e[n].values).sum()))
    w=S(M,e.x.values,e.y.values,e.psi.values)-e.s_LoS.values; k=np.abs(w).argmax(); print(r,len(x),'max diff, #mismatch at %.6g:',out,'| rounded-pose worst s',w[k],'at rho',np.hypot(e.dx,e.dy).values[k])
