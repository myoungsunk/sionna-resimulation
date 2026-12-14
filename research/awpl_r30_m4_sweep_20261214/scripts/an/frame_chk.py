import os,sys; CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
import load
print('AXd',AXd,'AYd',AYd if 'AYd' in dir() else None)
print('ST dx range',ST.dx.min() if hasattr(ST,'dx') else None)
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'
    os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
    Tr,d=truth(run); T=Tr[(Tr.t>Tr.t.min()+1)].copy()
    v=np.hypot(np.gradient(T.x,T.t),np.gradient(T.y,T.t)); mv=T[v>0.1]
    first=mv.iloc[:40]; hd=np.degrees(np.arctan2(np.gradient(mv.y.values,mv.t.values),np.gradient(mv.x.values,mv.t.values)))
    print(run,'x[%.2f,%.2f] y[%.2f,%.2f]'%(T.x.min(),T.x.max(),T.y.min(),T.y.max()),
      'first-move yaw med %.1f, motion-dir med %.1f'%(np.degrees(np.median(first.yaw)),np.median(hd[:40])),
      'yaw-vs-motion diff med (fwd seg) %.1f'%np.median(((np.degrees(mv.yaw.values)-hd+180)%360-180)[np.abs(((np.degrees(mv.yaw.values)-hd+180)%360-180))<90]))
