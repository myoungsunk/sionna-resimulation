"""C6 fixed-mount adaptive software pilot. Same inputs and timing convention as 7a82dd8d."""
from pathlib import Path
import numpy as np, csv,sys,hashlib
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).parent/'code'))
import kernel_multi as base
root=Path(__file__).parent
# Original source is unchanged on disk and pinned to a verified byte sequence.
src=(root/'code/kernel_multi.py').read_text()
assert hashlib.sha256(src.encode()).hexdigest()=='fc5e64f9d3029352891db93473aaca8b9e9c21565e464eb792f4f9a6aba8b67c'
hook="""
        if q=='s':
            if policy=='random': ok &= ~mask[xi]
            diag=np.abs((np.rad2deg(St[:,2])+45)%90-45)>37.5
            turn=gyro[xi]>=threshold
            if policy=='diag': ok &= ~diag
            if policy=='turn': ok &= ~np.full(S,turn)
            if policy=='both':
                countbyseed[:]+= diag & turn
                ok &= ~(diag & turn)
"""
assert src.count('        ntry[q] += S')==1
new=src.replace('        ntry[q] += S',hook+'        ntry[q] += S')
table=np.genfromtxt(root/'c6_snapshot/calibration/stations_22.csv',delimiter=',',names=True,dtype=None,encoding='utf-8')
class Column:
    def __init__(self,v):self.v=v
    def to_numpy(self):return self.v
model=base.StationModel({key:Column(table[key]) for key in table.dtype.names})
paths=['Loop','Zigzag','B']
def test(args):
    d,policy,threshold=args
    with np.load(root/'c6_snapshot/inputs'/f'{d}.npz',allow_pickle=False) as f:
        U,X,Tr,(t0,t1)=f['U'],f['X'],f['Tr'],f['win']
    X=X[(X[:,0]>=t0)&(X[:,0]<=t1)]
    u=U[(U[:,0]>=t0)&(U[:,0]<=t1)]
    t=X[:,0]
    # mean absolute yaw rate, trailing 0.5 s inclusive, gyro only
    i=np.searchsorted(u[:,0],t-0.5);j=np.searchsorted(u[:,0],t,'right')
    csum=np.r_[0.,np.cumsum(abs(np.rad2deg(u[:,2])))]
    gyro=(csum[j]-csum[i])/np.maximum(1,j-i)
    mask=None
    if policy=='random':
        # Same skip count per seed as the joint rule, random omission, not online.
        inds=np.flatnonzero(np.isfinite(X[:,1])&(t<=u[-1,0]))
        mask=np.zeros((len(t),len(base.SEEDS)),bool)
        for k,count in enumerate(np.load(root/(d+'_counts.npy'))):
            rng=np.random.default_rng([20261224,threshold,k])
            mask[rng.choice(inds,int(count),replace=False),k]=True
    countbyseed=np.zeros(len(base.SEEDS),int)
    scope=dict(mask=mask,countbyseed=countbyseed,__file__=str(root/'code/kernel_multi.py'),policy=policy,threshold=threshold,gyro=gyro)
    exec(compile(new,'instrumented.py','exec'),scope)
    inps=(U,Tr,t0,t1,t,X[:,1],X[:,2:3],[(base.AX1,base.AY1)],model,True)
    r=scope['run'](*inps)
    if policy=='both' and threshold==2: np.save(root/(d+'_counts.npy'),countbyseed)
    if policy=='fixed':
        o=base.run(*inps)
        for k in ('t','eh','exy'):assert np.array_equal(o[k],r[k])
        assert round(float(np.median(r['head_rmse'])),2)==dict(Loop=5.36,Zigzag=2.03,B=3.79)[d]
    # Fraction among existing RF error samples, not a service certification
    out=(abs(r['eh'])>5)|(r['exy']>0.30)
    return [dict(drive=d,policy=policy,threshold_dps=threshold,seed=seed,rf_epochs=len(r['t']),heading_rmse_deg=r['head_rmse'][k],position_rmse_m=r['xy_rmse'][k],position_p95_m=r['xy_p95'][k],rf_exceed_pct=out[:,k].mean()*100,accepted_s_pct_all_seeds=100*r['accept_s']) for k,seed in enumerate(base.SEEDS)]
if __name__=='__main__':
    jobs=[(d,p,w) for d in paths for p,w in [('fixed',0),('diag',0),('turn',2),('both',2),('both',1),('both',5)]]
    with ProcessPoolExecutor(max_workers=4) as pool:out=list(pool.map(test,jobs))
    with ProcessPoolExecutor(max_workers=4) as pool:
        out+=list(pool.map(test,[(d,'random',j) for j in range(10) for d in paths]))
    def save(file,rows):
        with open(root/file,'w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    save('seed.csv',[r for group in out for r in group])
    med=[{k:(g[0][k] if k in ('drive','policy','threshold_dps') else float(np.median([r[k] for r in g]))) for k in g[0] if k!='seed'} for g in out]
    save('summary.csv',med)
    for row in med: print(*[round(x,4) if type(x)==float else x for x in row.values()], flush=True)
