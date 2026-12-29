from project import project,root
from gate import harmonic,first,audit
import csv,numpy as np,sys
rows=list(csv.DictReader(open("reference_poses.csv")))
vals=[]
for i in range(int(sys.argv[1]),int(sys.argv[2])):
    subset=[r for r in rows if round(float(r['dx'])/.3)==i-10]
    y=np.array([float(r['psi_deg']) for r in subset])
    path=root/('A_%03d.npz'%i)
    if not path.exists():path=root/('exact_%03d.npz'%i)
    h,l,_=project(path,y)
    fits=[]
    for a in sorted(set(r['attempt'] for r in subset)):
        j=np.array([r['attempt']==a for r in subset])
        fits.append([harmonic(y[j],p[j]) for p in [(abs(l)**2).mean(1),abs(first(h)[1])**2,(abs(h)**2).mean(1)]])
    vals.append(abs(np.mean(fits,axis=0)))
    print(i,vals[-1],flush=True)
np.savetxt('control_%02d.txt'%int(sys.argv[1]),vals,fmt='%.17g')
