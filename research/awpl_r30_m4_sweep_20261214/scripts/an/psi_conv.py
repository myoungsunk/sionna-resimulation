import os,sys; CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
import load
M=Model(ST,'M5')
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'
    os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
    Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&np.isfinite(X.s)]; X=X[(X.t>=Tr.t.min())&(X.t<=Tr.t.max())]
    xx,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.yaw))
    r={k:np.sqrt(np.mean((X.s.values-M.hs(xx,p)[0])**2)) for k,p in [('psi',pp),('-psi',-pp),('psi+90',pp+np.pi/2),('psi+45',pp+np.pi/4)]}
    print(run,' '.join(f'{k}:{v:.3f}' for k,v in r.items()),' s std %.3f'%X.s.std())
