"""Regenerated B0 (corrected worlds.py, old filter) against the stored run; and the variance share computed a second way."""
import sys; sys.path.insert(0,'/home/user/w/v4/job')
from worlds import *
O=['Loop','Zigzag','B','b_seam055','c2a','c2s','c2orig','c2t']; R=[]
def one(n):
    o,v=(np.load(f'/home/user/w/{x}/res/b0_resid_{n}.npz') for x in('v2','v4')); P=pose(n)[3]; q=[]
    for e,G in((ES,GS),(ER,GR)):
        k=np.isfinite(e); A=(PX[k],PY[k],PSI[k]); K=cov(A,A,G); K[np.diag_indices(len(K))]+=.02*G['v']; X=cov(P,A,G); q.append(float(np.mean(np.einsum('ij,ji->i',X,np.linalg.solve(K,X.T)))/G['v']))
    return dict(drive=n,share_s_old=o['frac'][0],share_s_new=v['frac'][0],share_s_check=q[0],share_range_old=o['frac'][1],share_range_new=v['frac'][1],share_range_check=q[1],noise_sets=v['d'].shape[0],max_diff_s=float(np.nanmax(np.abs(o['d'][:,:,1]-v['d'][:,:,1]))),max_diff_range_m=float(np.nanmax(np.abs(o['d'][:,:,2]-v['d'][:,:,2]))),nan_same=bool((np.isnan(o['d'])==np.isnan(v['d'])).all()))
with Pool(4) as p: t=pd.DataFrame(p.map(one,O)); 
pd.set_option('display.width',260,'display.max_columns',30); t.to_csv('res/b0_variance_share_old_vs_new.csv',index=False); print(t.round(4).to_string(index=False)); assert np.abs(t.share_s_new-t.share_s_check).max()<1e-6 and np.abs(t.share_range_new-t.share_range_check).max()<1e-6
k=['drive','s_world','r_world','noise','arm']; a,b=(pd.read_csv(f'/home/user/w/{x}/res/b0.csv') for x in('v2','v4')); m=a.merge(b,on=k,how='outer',suffixes=('_o','_n')); print('rows',len(a),len(b),len(m),'noise sets',b.noise.nunique()); D={c:float((m[c+'_o']-m[c+'_n']).abs().max()) for c in('head','xy','h2','mean','nees','nis_r','nis_s','mirror')}; print('largest filter difference over all rows',D); open('res/b0_filter_check.txt','w').write(t.to_string(index=False)+f'\nrows {len(m)}, 20 noise sets, eight drives; largest absolute difference old run - regenerated run: {D}\n')
