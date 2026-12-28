"""kern3.py -> kern4.py: a given leave-out pattern (policy 'ctl') and a record of what was left out. Nothing else changes."""
import os; from pathlib import Path
s = (Path(os.environ['PALO_X444'])/'kappa_range/code/kern3.py').read_text()
def rep(a, b):
    global s; assert s.count(a) == 1, (s.count(a), a); s = s.replace(a, b)
rep("'turn', 'both']", "'turn', 'both', 'ctl']"); rep("Pyy, nis, krm):", "Pyy, nis, krm, ctl, chosen):"); rep("(pol == 5 and diag and turn)", "(pol == 5 and diag and turn) or (pol == 6 and ctl[xi, q]); chosen[xi, q] = drop")
rep("full=False, krm=1.):", "full=False, krm=1., ctl=None):"); rep("nis, float(krm))", "nis, float(krm), np.zeros((len(t), S), np.bool_) if ctl is None else np.r_[ctl, np.zeros((len(t)-len(ctl), S), np.bool_)], chosen)"); rep("nis = np.zeros((S, 2))\n", "nis = np.zeros((S, 2)); chosen = np.zeros((len(t), S), np.bool_)\n"); rep("return L, dict(y=y,", "return L, dict(chosen=chosen, cnt=cnt, y=y,")
rep("    def run(s, X, pol,", "    def speed(s, X):\n        t = X[(X[:, 0] >= s.w[0]) & (X[:, 0] <= s.w[1]), 0]; u = s.U; l = np.searchsorted(u[:, 0], t-.5); h = np.searchsorted(u[:, 0], t, 'right'); return (s.cum[h]-s.cum[l])/np.maximum(h-l, 1)\n    def run(s, X, pol,")
Path(__file__).with_name('kern4.py').write_text(s)
