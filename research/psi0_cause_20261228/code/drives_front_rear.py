import sys; sys.path.insert(0,'/home/user/w/c6x/code'); from other_drives import *
w=lambda a:(a+180)%360-180
def ax(s,ps): q=2*ps; X=np.c_[np.ones(len(s)),np.cos(q),np.sin(q)]; c=np.linalg.lstsq(X,s,rcond=None)[0]; return round(np.rad2deg(np.arctan2(c[2],c[1]))/2,1),round(np.hypot(c[1],c[2]),2)
A=[]
for n,_ in JOBS[:8]:
    U,X,T=load(n,'data'); f=[np.interp(X[:,0],T[:,0],T[:,k]) for k in(1,2,3)]; k=np.isfinite(X[:,1]); A.append(np.c_[f[0]-kern.AX,f[1]-kern.AY,f[2],X[:,1],np.load(f'/home/user/w/rt/s2/{n}.npz')['s'],np.full(len(X),len(A))][k])
A=np.concatenate(A); rel=w(np.rad2deg(np.arctan2(-A[:,1],-A[:,0])-A[:,2]))
for sd,m in(('left',A[:,0]<-1.65),('right',A[:,0]>1.65)):
    for h,q in(('front',abs(rel)<90),('rear',abs(rel)>=90)):
        k=m&q; print(sd,h,k.sum(),'yaw spread',np.percentile(np.rad2deg(w(np.rad2deg(A[k,2])))/57.3,[5,50,95]).round(0),'measured',ax(A[k,3],A[k,2]),'RT stored',ax(A[k,4],A[k,2]),'rms',np.sqrt(np.mean((A[k,3]-A[k,4])**2)).round(3),'per drive',[ax(A[k&(A[:,5]==j),3],A[k&(A[:,5]==j),2])[0] if (k&(A[:,5]==j)).sum()>40 else None for j in range(8)])
