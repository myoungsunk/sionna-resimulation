"""Feasibility pilot (NOT the main run): base scene, RT s + station-sweep residual, measured range, 5 noise sets, symmetric triplets. Checks only whether inner-vs-outer order is reproduced, and the time per run."""
import sys; sys.path.insert(0,'/mnt/project-files/sim_validation_20261228/code')
from worlds import *; import time
def f(name):
    t0=time.time(); U,X,T,P=pose(name); srt=np.load(RT/f'{name}.npz')['s']; n=len(X); z=np.digitize(np.abs(P[0]),EDGES); F=Field(P,ES,GS); hm=harm(P[0],P[2]); D=Data(); S=SYM+[('nominal22',tuple(range(22)))]; C=prep(D,S); t1=time.time(); R=[]
    for k in range(5):
        g=np.random.default_rng([20261228,99,DRV.index(name),k]); s2=np.clip(srt+hm+F.draw(g)+np.array([g.choice(DS_[ZS==q]) for q in z]),-1,1); s2[~np.isfinite(X[:,1])]=np.nan; Y=X.copy(); Y[:,1]=s2; R+=runset(name,'data',U,Y,T,S,C,FS,FR,C22,dict(noise=k))
    print(name,'setup',round(t1-t0),'s, per noise set',round((time.time()-t1)/5,1),'s',flush=True); return R
if __name__=='__main__':
    with Pool(4) as p: R=[x for q in p.imap_unordered(f,sys.argv[1:],chunksize=1) for x in q]
    pd.DataFrame(R).to_csv('/home/user/w/res/pilot.csv',index=False)
