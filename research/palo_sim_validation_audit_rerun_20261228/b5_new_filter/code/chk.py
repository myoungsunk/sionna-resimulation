import sys; sys.path.insert(0,'/home/user/w/v3/job')
from b5 import *
import csv
W={}
for l in open('/mnt/project-files/jacobian_causal_kappa_20261228/results/extra.log'): pass
R=[]
for n in DRV:
    U,X,T,P=pose(n); c=kap(n,U,X); cf={**kernx.cfg(c),'jac':'exact'}; s=kernb.starts(U,T); a=[np.median(kernb.run(U,X,T,cf,s,ur=u,us=v)['head']) for u,v in((0,0),(1,0),(1,1))]; R.append(a); print(n,np.round(a,3))
print(np.mean(R,0).round(3))
