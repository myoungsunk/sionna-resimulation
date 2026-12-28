import sys; sys.path.insert(0,'/mnt/project-files/rt_triplets_20261228/code')
from rt_triplets import *
def h(name):
    M=Data(); m22=calibrate(range(22),M); sg=m22['sig']; D=rtdata(0,sg); r22=calibrate(range(22),D); C=[calibrate(s,D) for s in T]; U,X,Tr=load(name,'data'); s=np.load(R/f's/{name}.npz')['s']; X=X.copy(); X[:,1]=s+np.random.default_rng(5).normal(0,sg,len(s))
    kern._IN[name]=(U,X,Tr); t=[np.interp(X[:,0],Tr[:,0],Tr[:,k]) for k in(1,2,3)]; pr=r22['fit'].pred(t[0]-kern.AX,t[2]); e=s-pr; dy=abs(t[1]-kern.AY); m=np.load(R/'x') if 0 else load(name,'data')[1][:,1]
    k30=lambda c:{**c,'ks':30.}; cf=[kern.cfg(m22,1,0)]+[kern.cfg(c,rng=m22) for c in C+[r22]]+[kern.cfg(k30(c)) for c in C+[r22]]; o=np.median(kern.run(name,cf)['head'],1)
    return name,sg,np.sqrt(np.mean(e**2)),np.sqrt(np.nanmean((m-m22['fit'].pred(t[0]-kern.AX,t[2]))**2)),o[1:12],o[12:]
if __name__=='__main__':
    with Pool(4) as p: q=p.map(h,[j[0] for j in JOBS[:8]],chunksize=1)
    for z in q: print(z[0],'sig %.3f'%z[1],'drive s rms err RT %.3f meas %.3f'%z[2:4])
    print('range22',np.mean([z[4] for z in q],0).round(2)); print('kappa30',np.mean([z[5] for z in q],0).round(2))
