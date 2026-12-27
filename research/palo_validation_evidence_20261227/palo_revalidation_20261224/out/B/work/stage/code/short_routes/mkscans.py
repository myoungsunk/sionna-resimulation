import sys,pickle,os
sys.path.insert(0,'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/code'); from load import scans,lidar,wmm
for r in sys.argv[1:]:
    S=scans(r); pickle.dump(S,open(f'{os.environ["WORK"]}/scans_{r}.pkl','wb'))
    L=lidar(r); print(r,'scans',len(S),'lidar rows',len(L),'ok',int(L.ok.sum()),'x range %.2f..%.2f y %.2f..%.2f'%(L.fx.min(),L.fx.max(),L.fy.min(),L.fy.max()),'wmm',wmm(r),flush=True)
