"""First replay the unmodified GitHub score1s filter, including its original fourth validation arm."""
from setup_ae import *
import time
from concurrent.futures import ProcessPoolExecutor
def one(n):
 t=time.time(); U,X,T=check_input(n)
 r,o,q=sc.score(U,X,T)
 assert r['no_reference']==r['stale']==0
 # Check reconstructing at RF stamps and using reference at RF timestamps
 k=np.searchsorted(U[:,0],X[:,0]);ok=k<len(U)
 R=np.interp(X[ok,0],T[:,0],T[:,3])
 h=np.sqrt((np.rad2deg(sc.wrap(o['hist'][k[ok],2]-R[:,None,None]))**2).mean(0))
 r['check_hist']=float(np.abs(h-o['head']).max());assert r['check_hist']<1e-9
 z=np.stack([q['head'],q['xy'],o['head'],o['xy'],o['rej'],o['rejr'],o['nis'],o['nees']])
 np.savez_compressed(out/('base_'+n+'.npz'),z=z[:,:3,:],initial=o['hist'][0,:,0,:])
 print(n,'grid',r['grid'],'seconds',round(time.time()-t,2),flush=True)
 return dict(drive=n,**r,U=len(U),X=len(X),Tr=len(T),range_valid=np.isfinite(X[:,2]).sum(),s_valid=np.isfinite(X[:,1]).sum(),s_processed=np.sum(np.isfinite(X[:,1])&(X[:,0]<=U[-1,0])),r_processed=np.sum(np.isfinite(X[:,2])&(X[:,0]<=U[-1,0])))
if __name__=='__main__':
 with ProcessPoolExecutor(max_workers=4) as pool: d=pd.DataFrame(pool.map(one,c.O)).set_index('drive')
 ref=pd.read_csv(root/'score1s_eight_drives.csv').set_index('drive').loc[c.O]
 d.to_csv(out/'baseline.csv')
 err=(d[ref.columns]-ref).abs()
 print(err.max(),flush=True)
 err.to_csv(out/'baseline_absolute_error.csv')
 # The reference CSV was exported with 6 significant figures.
 metrics=ref.columns.drop('check_hist')
 aa=d[metrics].apply(lambda col:col.map(lambda x: float('%.6g'%x)))
 diff=(aa-ref[metrics]).abs()
 print('exact 6 significant digits',int((diff==0).values.sum()),diff.size)
 if diff.values.max()!=0:print(diff.loc[:,diff.max()>0])
 assert (err[metrics].values<np.maximum(0.0001,np.abs(ref[metrics].values)*1e-5)).all(),err
 assert np.all(d['grid']==ref['grid']) and d.grid.sum()==5545
 print('REPLAY VERIFIED',flush=True)
