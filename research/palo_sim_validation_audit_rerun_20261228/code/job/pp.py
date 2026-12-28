"""Out-and-back versions of the B6 paths at equal driving time. Leg between u=.15 s and Tm = tN+.15 s, so sample times fall on the .3 s grid in every leg."""
from mc import *
def leg(n, v): r = scaled(n, v); t = np.arange(.3, r['t'][-1]-.04, .3); return r, t
def pingpong(n, v, dur):
    r, t = leg(n, v); Tm = t[-1]+.15; lo = .15; per = 2*(Tm-lo); u = np.arange(0, dur, .05); w = (u-lo) % per; back = (w > Tm-lo) & (u >= lo); pos = np.where(u < lo, u, np.where(back, 2*Tm-lo-w-0*u, lo+w)); pos = np.where(back, Tm-(w-(Tm-lo)), pos); q = rebuild(u, *at(r, pos)); tX = .3*np.arange(1, int((dur-.1)/.3)); w = (tX-lo) % per; bk = w > Tm-lo; p = np.where(bk, Tm-(w-(Tm-lo)), lo+w); i = np.rint(p/.3).astype(int)-1; return q, tX, i, bk, len(t), np.abs(p-.3*(i+1)).max()
if __name__ == '__main__':
    J = dict(np.load('/home/user/w/tr/poses.npz'))
    for n in DRV:
        D = leg(n, .02)[0]['t'][-1]
        for v in SPEED:
            q, tX, i, bk, m, e = pingpong(n, v, D); r, t = leg(n, v); J[f'b7_{n}_{v}_C'] = np.c_[at(r, t-.032)]; x, y, p = at(q, tX); xr, yr, pr = (z[i] for z in at(r, t)); print(n, v, 'dur %.0f' % D, 'updates', len(tX), 'grid err %.1e' % e, 'idx', i.min(), i.max(), m, 'back share %.2f' % bk.mean(), 'pose mismatch max %.3f m %.2f deg' % (np.hypot(x-xr, y-yr).max(), np.rad2deg(np.abs(p-pr)).max()), 'distance %.0f m' % np.abs(q['ds']).sum())
    np.savez('/home/user/w/tr/poses.npz', **J)
