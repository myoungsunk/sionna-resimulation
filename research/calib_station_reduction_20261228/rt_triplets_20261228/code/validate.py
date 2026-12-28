"""Check of the generated RT s against the stored F6 RT (sweep: H_full.npy, B and Zigzag: drive_txn_vs_rt_firstpath.csv) and against measured s."""
import numpy as np, pandas as pd
R='/home/user/w/rt/'; r=lambda a,b:np.sqrt(np.mean((a-b)**2)).round(4); z=np.load(R+'s/sweep.npz'); H=np.load(R+'rf/H_full.npy',mmap_mode='r')[z['idx']][...,0]
W=np.abs(np.fft.ifft(np.asarray(H)*np.hanning(257)[:,None],n=1028,axis=1))**2; A=np.sqrt(W.sum(-1)); i=np.argmax(A>=.3*A.max(1,keepdims=True),1); p=W[np.arange(len(W)),i]; st=(p[:,1]-p[:,0])/p.sum(1)
PO=pd.read_csv('/home/user/w/research/awpl_c6_range_error_20261217/inputs/poses.csv'); a=abs(PO.dx_m.values); m=PO.s_PRIMARY.values
print('sweep vs stored rms',r(z['s'],st),'max',abs(z['s']-st).max().round(3),'corr',np.corrcoef(z['s'],st)[0,1].round(5),'| vs measured rms',r(z['s'],m),'corr',np.corrcoef(z['s'],m)[0,1].round(3))
C=pd.read_csv('/mnt/project-files/rxlevel_recal_vs_rt_20261213/drive_txn_vs_rt_firstpath.csv'); D=pd.read_csv(R+'pc/P4/server_trace/DYNAMIC_8RUNS_POSES.csv')
X=dict(B='/home/user/w/c6x/inputs_r30/B_box.npz',Zigzag='/home/user/w/research/awpl_c6_range_error_20261217/inputs/Zigzag.npz')
for n,q in(('B','B'),('Zigzag','C2')):   # aligned by transaction time (row number and txn differ where transactions are missing)
    m=C[C.run==q].merge(D[D.run==q][['txn','t_mono_s']],on='txn'); s=np.load(R+f's/{n}.npz')['s']; T=np.load(X[n])['X'][:,0]; i=np.searchsorted(T,m.t_mono_s-1e-4).clip(0,len(s)-1); e=s[i]-m.s_rt_fp.values
    print(n,len(m),'rms',np.sqrt(np.mean(e**2)).round(4),'max',abs(e).max().round(3),'share>.05',np.mean(abs(e)>.05).round(4),'corr',np.corrcoef(s[i],m.s_rt_fp)[0,1].round(5))
