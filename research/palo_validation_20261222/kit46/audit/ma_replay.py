"""Offline Stage 3 audit with upstream C6 and timestamp-aligned observations.
Usage python ma_replay.py ROOT_STAGE3_PARENT ROOT_A [n_cores] [stress]
Requires the same six input files as f0_replay.py and Stage 2 arrays at ROOT_STAGE3_PARENT.
No need for raw RT data. 'stress' includes clipping only as a post hoc diagnostic.
"""
from pathlib import Path
import sys, os, tempfile, shutil
from concurrent.futures import ProcessPoolExecutor
V,A=[Path(x).resolve() for x in sys.argv[1:3]]
C6=A/'c6_snapshot'
S3=V/'stage3/out'
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']: os.environ[name]='1'
sys.path.insert(0,str(C6/'code'))
import numpy as np,pandas as pd,ekf
original=ekf.Model.hs
R=['Loop','Zigzag','B']
E=pd.read_csv(S3/'epoch_match.csv',float_precision='round_trip')
S=pd.read_csv(S3/'seeds_f2.csv')
D={}
def prep():
    limits=[];timing=[]
    for ir,r in enumerate(R):
        path=A/'supplementary_inputs/B.npz' if r=='B' else C6/('inputs/'+r+'.npz')
        with np.load(path) as q: d={k:q[k] for k in q.files}
        z=np.load(V/('stage2/post/out/'+('loop' if r=='Loop' else 'bz')+'/obs.npz'))
        I={f:i for i,f in enumerate(z['trace_file'])}; file=E[E.route==r]
        assert len(file)==len(d['X']) and np.allclose(file.t,d['X'][:,0],rtol=0,atol=1e-8)
        U,X,T=[d[k] for k in ['U','X','Tr']];w=d['win']
        U=U[(U[:,0]>=w[0])&(U[:,0]<=w[1])]
        keep=(X[:,0]>=w[0])&(X[:,0]<=U[-1,0]); ii=keep&np.isfinite(X[:,1])
        j=np.clip(np.searchsorted(U[:,0],X[keep,0]),1,len(U)-1); t1,t2=X[keep,0],U[j,0]
        dyaw=np.abs(np.rad2deg(np.interp(t2,T[:,0],T[:,3])-np.interp(t1,T[:,0],T[:,3])))
        timing.append((r,len(t1),ii.sum(),np.median(t2-t1)*1e3,np.percentile(t2-t1,95)*1e3,np.max(t2-t1)*1e3,np.percentile(dyaw,95),dyaw.max(),np.diff(t1).max()))
        ix=np.array([I[s] for s in file.trace_file[ii]]);assert len(ix)==len(set(ix))
        v=z['s'][ix,:,3]; assert np.isfinite(v).all() and (np.abs(v)<=1).all()
        x,y=[np.interp(X[:,0],T[:,0],T[:,i]) for i in [1,2]]
        n1=np.random.default_rng([20261222,ir]).normal(size=len(X))*np.sqrt(ekf.vt(x,y,np.array(ekf.COV['R_ss'])))
        cols={}
        for n,delta in [('N1',n1[ii]),('N2',X[ii,1]-v[:,0])]:
            for ig,g in enumerate(z['tags']):
                col=np.full(len(X),np.nan);col[ii]=v[:,ig]+delta; cols[g,n]=col
                if n=='N2' and g==0: assert np.max(np.abs(col[ii]-X[ii,1]))<1e-12
                limits.append((r,g,n,int(ii.sum()),int((abs(col)>1).sum()),float(np.mean(abs(col[ii])>1)),np.nanmin(col),np.nanmax(col)))
        D[r]=d,cols
    limits=pd.DataFrame(limits,columns='route tag noise n outside_n outside_p lo hi'.split())
    timing=pd.DataFrame(timing,columns='route n_rf n_s lag50_ms lag95_ms lag_max_ms ref_shift95_deg ref_shift_max_deg max_gap_s'.split())
    for p,t in [('support',limits),('timing',timing)]:t.to_csv(p+'.csv',index=False)
    print(timing.to_string(),flush=True);print(limits.groupby(['route','noise']).outside_p.agg(['min','max','mean']).to_string(),flush=True)
def run(job):
    r,g,n,mode=job;data,cols=D[r]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);(root/'inputs').mkdir();(root/'calibration').mkdir()
        shutil.copyfile(S3/'ma_stations22.csv',root/'calibration/stations_22.csv')
        d=data.copy(); X=d['X'].copy();z=cols[g,n];X[:,1]=np.clip(z,-1,1) if mode=='clip' else z
        d['X']=X;np.savez(root/f'inputs/{r}.npz',**d)
        ekf.CONFIG['filter']['routes']['B']={};ekf.ROOT=root
        ekf.Model.hs=lambda m,x,p:original(m,x,p+np.deg2rad(g))
        perf,tr,c=ekf.run(r,'H2')
    ref=S[(S.model=='Ma') & (S.noise==n) & (S.route==r) & (S.tag==g)].set_index('seed').loc[perf.seed]
    err=np.max(abs(ref.L.to_numpy()-perf.head_rmse.to_numpy()))
    p95=np.percentile(tr['p']*.01,95,axis=0);dp=np.max(abs(ref.pos_p95.to_numpy()-p95))
    return dict(route=r,tag=g,noise=n,mode=mode,nseed=len(perf),median_L=perf.head_rmse.median(),max_dL=err,median_p95=np.median(p95),max_dp=dp)
if __name__=='__main__':
    prep()
    if len(sys.argv)>3 and int(sys.argv[3])==0:sys.exit()
    jobs=[(r,g,n,m) for r in R for g,n in D[r][1] for m in (['plain','clip'] if 'stress' in sys.argv else ['plain'])]
    import multiprocessing as mp
    with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv)>3 else 3,mp_context=mp.get_context('fork')) as pool:
        results=[]
        for row in pool.map(run,jobs):
            results.append(row)
            if len(results)%6==0:pd.DataFrame(results).to_csv('ma_replay.csv',index=False)
    out=pd.DataFrame(results);out.to_csv('ma_replay.csv',index=False)
    print(out.groupby('mode').agg({'nseed':'sum','max_dL':'max','max_dp':'max'}))
    assert out[out['mode']=='plain'].max_dL.max()<1e-7
