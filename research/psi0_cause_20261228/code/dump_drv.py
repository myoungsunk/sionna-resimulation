import io, sys, contextlib; sys.path.insert(0,'/home/user/w/c6x/code'); from other_drives import *
A=[]
for j,(n,_) in enumerate(JOBS[:8]):
    U,X,T=load(n,'data'); f=[np.interp(X[:,0],T[:,0],T[:,k]) for k in(1,2,3)]; k=np.isfinite(X[:,1]); A.append(np.c_[f[0]-kern.AX,f[1]-kern.AY,f[2],X[:,1],np.load(f'/home/user/w/rt/s2/{n}.npz')['s'],np.full(len(X),j),f[0]+2.0476936631970397,f[1]+.005714327166974][k])
np.save('/home/user/w/cause/drv.npy',np.concatenate(A))
