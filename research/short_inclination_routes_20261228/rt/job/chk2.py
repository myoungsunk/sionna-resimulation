import sys; sys.argv=['x']; sys.path.insert(0,'/mnt/project-files/psi0_cause_20261228/code'); from rt_s_confirmed import *
z=np.load('/mnt/project-files/sim_validation_20261228/results/b3_sweep.npz'); sc=scene(); B=[bank(n) for n in('LP_plus45','LP_minus45')]; j=[1,3,6]; pos=np.array([[5.3564+a,z['dy'][k],.232] for k in j for a in z['dx']]); tr=trace(sc,rt.PathSolver(),pos)
S=np.array([[(lambda a,b:(a-b)/(a+b))(*fp(chan(r,q,B))) for q in z['yaw']] for r in tr]).reshape(3,22,36); d=S-z['s'][j]; print('vs stored off-centre RT sweep: rms',np.sqrt(np.mean(d**2)),'max',np.abs(d).max())
