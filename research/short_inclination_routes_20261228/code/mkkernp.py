"""kernmp.py = kernm.py + leave-out rules for s (pol: all, axis, flat, diag) + final heading error + share left out. Text patch, everything else identical."""
s = open('/mnt/project-files/sim_validation_20261228/code/kernm.py').read()
def r(a, b):
    global s; assert s.count(a) == 1, (a, s.count(a)); s = s.replace(a, b)
r('geo=None, mask=None):', "geo=None, mask=None, pol='all'):")
r('def upd(idx, h, nu, R):', 'def upd(idx, h, nu, R, keep=1.):')
r('K = PH/Sn*ok', 'K = PH/Sn*(ok*keep)')
r('xi = n = nm = 0;', 'xi = n = nm = 0; nd = np.zeros(S); ns = 0;')
r('C, D = np.cos(2*psi), np.sin(2*psi)\n', "C, D = np.cos(2*psi), np.sin(2*psi); G = 2*(q[2]*C-q[1]*D); a45 = np.abs((np.rad2deg(psi)+45) % 90-45); dr = {'all': np.zeros(S, bool), 'axis': a45 < 7.5, 'diag': a45 > 37.5, 'flat': np.abs(G) < np.sin(np.deg2rad(15))*2*np.hypot(q[1], q[2])}[pol]; nd += dr; ns += 1\n")
r('2: 2*(q[2]*C-q[1]*D)}, z1-(q[0]+q[1]*C+q[2]*D), R)', '2: G}, z1-(q[0]+q[1]*C+q[2]*D), R, ~dr)')
r('n=n, n_in=nm)', 'n=n, n_in=nm, out=nd/max(ns, 1), end=np.rad2deg(eh))')
open('/home/user/w/job/kernmp.py', 'w').write(s)
