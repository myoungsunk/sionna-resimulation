import os,sys; CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
import load
M=Model4(ST,'M4','elev')
def fit(e,p):
    A=np.c_[np.ones(len(p)),np.cos(p),np.sin(p),np.cos(2*p),np.sin(2*p)]; c=np.linalg.lstsq(A,e,rcond=None)[0]; return c
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'
    os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
    Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&(X.range_direct_m>0.5)&(X.range_direct_m<15)&(X.t>=Tr.t.min())&(X.t<=Tr.t.max())].copy()
    xx,yy,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw)); X['e']=X.range_direct_m-M.hr(xx,yy)[0]; X['p']=pp
    s=[]
    for leg in 'AB':
        q=X[X.pair_leg==leg]; c=fit(q.e.values,q.p.values); s.append(f"{leg}: c0 {c[0]:+.3f} cos {c[1]:+.3f} sin {c[2]:+.3f} cos2 {c[3]:+.3f} sin2 {c[4]:+.3f}")
    print(run,' | '.join(s))
