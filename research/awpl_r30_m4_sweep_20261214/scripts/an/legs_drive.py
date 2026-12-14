import os,sys; CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
import load
M=Model4(ST,'M4','elev'); out=[]
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'
    os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
    Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&(X.range_direct_m>0.5)&(X.range_direct_m<15)].copy()
    X=X[(X.t>=Tr.t.min())&(X.t<=Tr.t.max())]
    xx,yy=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y)); X['e']=X.range_direct_m-M.hr(xx,yy)[0]; X['z']=zidx(xx-AXd)
    pa=10**(X.fp_A_dbm/10); pb=10**(X.fp_B_dbm/10); X['strong']=np.where(X.pair_leg=='A',pa>pb,pb>pa)
    for leg in ['A','B']:
        e=X[X.pair_leg==leg].sort_values('t').e.values
        q=X[X.pair_leg==leg]
        out.append(dict(run=run,leg=leg,n=len(e),mean=e.mean(),std=e.std(),rho1=np.corrcoef(e[:-1],e[1:])[0,1],
          mean_strong=q.e[q.strong].mean(),std_strong=q.e[q.strong].std(),mean_weak=q.e[~q.strong].mean(),std_weak=q.e[~q.strong].std(),frac_strong=q.strong.mean(),
          std_near=q.e[q.z==0].std(),std_mid=q.e[q.z==1].std(),std_far=q.e[q.z==2].std()))
    S=X[X.strong]; out.append(dict(run=run,leg='strong(A/B)',n=len(S),mean=S.e.mean(),std=S.e.std(),rho1=np.corrcoef(S.sort_values('t').e.values[:-1],S.sort_values('t').e.values[1:])[0,1]))
D=pd.DataFrame(out); print(D.round(3).to_string())
D.to_csv('/home/user/work/r30w/an/legs_drive.csv',index=False)
