import sys; sys.path.insert(0,'/mnt/project-files/sim_validation_20261228/code')
from mc import *; import b2, subprocess
r,X=drive('Zigzag'); np.savez('/home/user/w/tr/poses.npz', b2_Zigzag=np.c_[at(r,X[:,0])])
print(subprocess.run([sys.executable,'/mnt/project-files/short_inclination_routes_20261228/code/rtposes.py','0','1'],capture_output=True,text=True).stdout)
s=np.load('/home/user/w/tr/rtpart_0.npz')['s']; np.save('/home/user/w/tr/rt_none_b2_Zigzag.npy',np.c_[(1+s)/2,(1-s)/2])
b2.CAL1=calw1(SW,range(10)); b2.CONDS=('G1',); o=b2.f('Zigzag'); q=pd.read_csv('/mnt/project-files/sim_validation_20261228/results/b2.csv.gz'); q=q[(q.drive=='Zigzag')&(q.cond=='G1')]
k=['world','arm']; print(pd.concat([o.groupby(k)[['head','xy']].mean().add_prefix('mine '),q.groupby(k)[['head','xy']].mean().add_prefix('stored ')],axis=1)); m=o.merge(q,on=k+['run']); print('max abs diff per run',(m.head_x-m.head_y).abs().max(),(m.xy_x-m.xy_y).abs().max())
print('X spacing',np.median(np.diff(X[:,0])),'range missing',np.mean(~np.isfinite(X[:,2])),'s missing',np.mean(~np.isfinite(X[:,1])))
print('kappa s W1/W2, W2 params',FS,FR,GS,GR); print('station psi0 deg, eta measured', np.round(np.rad2deg(.5*np.arctan2(C22['mC'][:,2],C22['mC'][:,1])),1), np.round(np.hypot(*C22['mC'][:,1:].T),2)); c=b2.CAL1[0][0]; print('RT', np.round(np.rad2deg(.5*np.arctan2(c['mC'][:,2],c['mC'][:,1])),1), np.round(np.hypot(*c['mC'][:,1:].T),2)); print('W1 params',b2.CAL1[0][1],'sqrt Vs',np.sqrt(c['vs']),np.sqrt(C22['vs']), 'Vr',np.sqrt(C22['vr']))
