"""kern2.py -> kern3.py: the range variance gets a multiplier krm (kappa_r new / 7.16). Nothing else changes."""
from pathlib import Path
s = (Path(__file__).parents[2]/'why48/code/kern2.py').read_text()
def rep(a, b):
    global s; assert s.count(a) == 1, (s.count(a), a); s = s.replace(a, b)
rep("sy0, Pyy, nis):", "sy0, Pyy, nis, krm):"); rep("_ip(np.sqrt(r2), GRID, VR), False)", "krm*_ip(np.sqrt(r2), GRID, VR), False)"); rep("y0=3., full=False):", "y0=3., full=False, krm=1.):"); rep("np.deg2rad(y0), Pyy, nis)", "np.deg2rad(y0), Pyy, nis, float(krm))")
Path(__file__).with_name('kern3.py').write_text(s)
