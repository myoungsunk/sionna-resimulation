"""kernx.py = kern.py + (init: transform of the start state, P0h: start sigma of heading in deg, last-half metrics, per-arm NIS sums). Text patch, everything else identical."""
s=open('/home/user/w/v2/c6x/code/kern.py').read()
def r(a,b):
    global s; assert s.count(a)==1,(a,s.count(a)); s=s.replace(a,b)
r("trace=False, psi_off_deg=0.0):","trace=False, init=None, P0h=3.0, tag=None):")
r("    x = np.tile(np.interp(a, tt, tx)+d(.1), N); y = np.tile(np.interp(a, tt, ty)+d(.1), N)\n","    x0, y0, p0 = np.interp(a, tt, tx), np.interp(a, tt, ty), np.interp(a, tt, tp); x0, y0, p0 = init(x0, y0, p0) if init else (x0, y0, p0); x = np.tile(x0+d(.1), N); y = np.tile(y0+d(.1), N)\n")
r("    psi = np.tile(np.interp(a, tt, tp)+np.deg2rad(psi_off_deg)*np.where(np.arange(NC) % 2 == 0, 1, -1)+d(np.deg2rad(3)), N)","    psi = np.tile(p0+d(np.deg2rad(3)), N)")
r("P[2, 2] = np.deg2rad(3)**2;","P[2, 2] = np.deg2rad(P0h)**2;")
r("nu_ = np.zeros(2); trc = []","nu_ = np.zeros(2); trc = []; half = .5*(max(U[0, 0], X[0, 0])+min(U[-1, 0], X[-1, 0])); s2 = np.zeros(S); sa = np.zeros(S); sg = np.zeros(S); n2 = 0")
r("            ah = np.abs(eh); seh += eh*eh;","            sg += eh\n            if t >= half: s2 += eh*eh; sa += wrap(eh-np.pi)**2; n2 += 1\n            ah = np.abs(eh); seh += eh*eh;")
r("    if trace: out['trace']","    out['h2'] = g(np.rad2deg(np.sqrt(s2/n2))); out['h2pi'] = g(np.rad2deg(np.sqrt(sa/n2))); out['mean'] = g(np.rad2deg(sg/n))\n    if trace: out['trace']")
s=s.replace('from calib import','from calib import',1); open('/home/user/w/v2/job/kernx.py','w').write(s)
