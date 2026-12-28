import sys; sys.path.insert(0,'/home/user/w/v3/job')
from b0 import *; m=[]
for n in DRV:
    U,X,T,P=pose(n); c={**C22,'ks':KSW,'kr':KRW}; m.append([x['head'] for x in one(n,U,X,T,[kcfg(c,0,0),kcfg(c,1,0),kcfg(c)])]); print(n,np.round(m[-1],3))
    c={**C22,'ks':Path_(U,X[:,0],100).kappa(FS),'kr':Path_(U,X[np.isfinite(X[:,2]),0],50).kappa(FR)}; m[-1]+=[one(n,U,X,T,[kernx.cfg(c)])[0]['head']]
print(np.mean(m,0).round(3))
