import os,sys; os.environ['OPENBLAS_NUM_THREADS']='1'; sys.path.insert(0,'/home/user/w/v2/c6x/code'); from other_drives import *
D={}
for n,_ in JOBS[:8]:
    U,X,T=load(n,'data'); f=[np.interp(X[:,0],T[:,0],T[:,k]) for k in(1,2,3)]; D[n]=np.c_[f[0]+2.0476936631970397,f[1]+.005714327166974,np.rad2deg(f[2])]; print(n,len(X),np.isfinite(X[:,1]).sum(),np.isfinite(X[:,2]).sum(),'%.0f s'%(U[-1,0]-U[0,0]),(f[0]-kern.AX).min().round(2),(f[0]-kern.AX).max().round(2),(f[1]-kern.AY).min().round(2),(f[1]-kern.AY).max().round(2))
np.savez('/home/user/w/rt/drives.npz',**D)
