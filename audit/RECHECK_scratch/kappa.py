import sys, numpy as np
R=r"C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work/awpl_c6_release_20261217/research/awpl_c6_range_error_20261217"
sys.dont_write_bytecode=True; sys.path.insert(0,R+'/code'); import calibrate as C
orig=C.correlation
def wrap(table,residual,channel):
    st=orig(table,residual,channel)   # 릴리스 함수 그대로 (내부 check 통과해야 반환)
    ids=table.pose_row.to_numpy(); r=np.asarray(residual,float).copy()
    for p in np.unique(ids): r[ids==p]-=r[ids==p].mean()
    m=ids[1:]==ids[:-1]; c=np.corrcoef(r[1:][m],r[:-1][m])[0,1]
    print(channel,'release lag1 %.4f kappa %.3f n %d poses %d pairs %d | pose-demeaned lag1 %.4f kappa %.3f'%(st['lag1'],st['kappa'],st['n'],st['poses'],st['pairs'],c,(1+c)/(1-c)))
    return st
C.correlation=wrap
out=C.calibrate(); print('calibrate() finished, kappa_r %s kappa_s %s'%(out['kappa_r'],out['kappa_s']))
