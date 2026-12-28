"""RT sweep off the centreline, confirmed mounting. 7 y x 22 dx x 36 headings."""
import sys; sys.argv=['x']; sys.path.insert(0,'/mnt/project-files/psi0_cause_20261228/code'); from rt_s_confirmed import *
dx=np.round(-3.3+.3*np.arange(22),3); dy=np.array([-.6,-.4,-.2,0,.2,.4,.6]); yaw=np.arange(0,360,10.); pos=np.array([[5.3564+a,b,.232] for b in dy for a in dx]); sc=scene(); t=time.time(); tr=trace(sc,rt.PathSolver(),pos); B=[bank(n) for n in('LP_plus45','LP_minus45')]
S=np.array([[(lambda a,b:(a-b)/(a+b))(*fp(chan(r,q,B))) for q in yaw] for r in tr]).reshape(7,22,36); np.savez('/home/user/w/v2/res/b3_sweep.npz',s=S,dx=dx,dy=dy,yaw=yaw); print(time.time()-t)
