s=open('/home/user/w/v2/job/kernx.py').read()
def r(a,b):
    global s; assert s.count(a)==1,(a,s.count(a)); s=s.replace(a,b)
r("P0h=3.0, tag=None):","P0h=3.0, tag=None, zupt=None, zsd=.03):")
r("        while xi < len(X) and xt[xi] <= ut[k]:","        if zupt is not None and zupt[k]:\n            Sn = P[3, 3]+np.deg2rad(zsd)**2; K = P[:, 3]/Sn; nz = uw[k]-bg\n            for j in range(NS): st[j] += K[j]*nz\n            P -= K[:, None]*P[3][None].copy(); P[...] = .5*(P+P.transpose(1, 0, 2))\n        while xi < len(X) and xt[xi] <= ut[k]:")
r("trc.append((t, np.rad2deg(eh), np.sqrt(ex*ex+ey*ey)))","trc.append((t, eh.copy(), np.stack([ex, ey])))")
open('/home/user/w/v2/job/kernz.py','w').write(s)
