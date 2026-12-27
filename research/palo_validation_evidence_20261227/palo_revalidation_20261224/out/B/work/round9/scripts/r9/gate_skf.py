import os,sys; CODE='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
exec(open('D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9/scripts/r9/skf.py').read())
import load
run='C2'; U=inputs(run); Tr,_=truth(run); X=txn(run); X=X[X.ok==True].copy(); X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max()); M=Model4(ST,'M4','elev')
a,_,_=run_ekf2(U,X,Tr,M,'H2',t0,t1,rss=ZS['M4'],rrr=RR['elev'],dyf=np.ones(3),variant='A',kappa_s=KAP['C2'])
b,_=run_skf(U,X,Tr,M,t0,t1,RR['elev'],np.zeros(3),KAP['C2']*ZS['M4'],0.2,np.deg2rad(12))
print('ekf2',a.head_rmse.median(),a.xy_rmse.median(),a.nees3.median(),'skf B=0',b.head_rmse.median(),b.xy_rmse.median(),b.nees3.median())
print('max |diff| per seed head',np.abs(a.head_rmse.values-b.head_rmse.values).max())
