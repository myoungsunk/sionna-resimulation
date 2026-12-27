import os,sys
CODE='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/inputs' if r13 else 'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_root'; os.environ['WORK']='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/bc2_work' if r13 else 'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work'
    Tr,_=truth(run); X=txn(run); X=X[X.ok==True]; X=X[(X.t>=Tr.t.min())&(X.t<=Tr.t.max())]
    dx=np.interp(X.t,Tr.t,Tr.x)-AXd; dy=np.interp(X.t,Tr.t,Tr.y)-AYd; z=zidx(dx)
    yaw=np.rad2deg(np.interp(X.t,Tr.t,Tr.yaw))%180
    print(run,'txn',len(dx),'dx %.2f..%.2f |dy|max %.2f'%(dx.min(),dx.max(),np.abs(dy).max()),'near/mid/far',np.round(np.bincount(z,minlength=3)/len(z),2),'yaw mod180 hist(30deg)',np.round(np.histogram(yaw,bins=6,range=(0,180))[0]/len(yaw),2))
