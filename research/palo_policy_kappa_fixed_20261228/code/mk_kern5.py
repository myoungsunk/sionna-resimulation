"""kern4.py -> kern5.py: three more leave-out rules (axis, flat, flat15) and the position error. Nothing else changes."""
from pathlib import Path
s = Path(__file__).with_name('kern4.py').read_text()
def rep(a, b):
    global s; assert s.count(a) == 1, (s.count(a), a); s = s.replace(a, b)
rep("'both', 'ctl']", "'both', 'ctl', 'axis', 'flat', 'flat15']")
rep("(pol == 6 and ctl[xi, q]);", "(pol == 6 and ctl[xi, q]) or (pol == 7 and abs((np.rad2deg(St[2])+45) % 90-45) < 7.5) or (pol >= 8 and abs(Hr[2]) < (np.sin(np.deg2rad(15.)) if pol == 8 else .5)*2*np.hypot(A_, B_));")
rep("return L, dict(chosen=chosen,", "return L, dict(pos=np.sqrt(((st[:, :, :2]-s.true[:, None, :2])[s.valid]**2).sum(2).mean(0)), chosen=chosen,")
Path(__file__).with_name('kern5.py').write_text(s)
