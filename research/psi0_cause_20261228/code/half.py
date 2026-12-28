"""a) which antenna turns the axis in RT: ideal (Ludwig-3) antenna on the anchor or the tag. b) psi0 from poses with the anchor in front of the robot vs behind it, sweep and drives. c) robot-frame residual learnt on the right side, applied to the left."""
from scan import *; import scan as S
class Ideal:
    def __init__(s, sg): s.sg = sg; s.freqs_hz = g
def fw(b, Rt, th, ph):
    if not isinstance(b, Ideal): return P0(b, Rt, th, ph)
    k = P.direction(th, ph)@Rt; t = np.arccos(np.clip(k[:, 2], -1, 1)); f = np.arctan2(k[:, 1], k[:, 0]); a = f-b.sg*np.pi/4; et, ep = P.sph_basis(t, f); E = (np.cos(a)[:, None]*et-np.sin(a)[:, None]*ep)*np.maximum(np.cos(t), 0)[:, None]; return np.broadcast_to(E@Rt.T, (len(g),)+E.shape)*1.
P0 = P.field_world; I_ = [Ideal(1), Ideal(-1)]
def ideal(a):
    i, w = a; tau, an, J = T0[S.INV[i]]; k = [int(np.argmin(tau))]; tau, an, J = tau[k], [x[k] for x in an], J[k]; tx = (I_ if w in ('anchor', 'both') else S.BK)[1]; rx = (I_ if w in ('tag', 'both') else S.BK)[::-1]
    E = np.einsum('nij,fnj->fni', J, fw(tx, rz(180)@AR, an[0], an[1])); Hh = np.stack([np.einsum('fni,fni->f', fw(b, rz(S.YAW[i])@rz(180), an[2], an[3]), E) for b in rx], -1)*np.exp(-2j*np.pi*g[:, None]*tau); a_, b_ = fp(Hh); return (a_-b_)/(a_+b_)
if __name__ == '__main__':
    S.init(); T0 = pickle.load(open('/home/user/w/cause/base_trace.pkl', 'rb')); Q = [(i, w) for w in ('none', 'anchor', 'tag', 'both') for i in range(895)]; r0 = None
    with get_context('fork').Pool(4) as p: o = np.array(p.map(ideal, Q, chunksize=60)).reshape(4, 895)
    d = pd.DataFrame([dict(cond='MEASURED', **score(MS))]+[dict(cond='ideal: '+w, **score(s)) for w, s in zip(('none', 'anchor', 'tag', 'both'), o)]); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/ideal.csv', index=False); print(d.drop(columns='curve').round(3).to_string()); [print(c, k) for c, k in zip(d.cond, d.curve)]
    RTc = np.load('/home/user/w/cause/k.npz'); wr = lambda a: (a+180) % 360-180; psi = PO.psi_deg.values; rel = wr(np.where(DX < 0, 0., 180.)-psi); out = np.abs(DX) >= 1.65
    def ax(s, ps, m):
        q = 2*np.deg2rad(ps[m]); X = np.c_[np.ones(m.sum()), np.cos(q), np.sin(q)]; c = np.linalg.lstsq(X, s[m], rcond=None)[0]; return np.rad2deg(np.arctan2(c[2], c[1]))/2, np.hypot(c[1], c[2])
    print('\nb) out zone, sweep'); 
    for sd, sm in (('left', DX < 0), ('right', DX > 0)):
        for h, hm in (('front', np.abs(rel) < 90), ('rear', np.abs(rel) >= 90), ('all', np.abs(rel) < 999)):
            m = out & sm & hm; print(sd, h, m.sum(), 'measured %.1f (%.2f)' % ax(MS, psi, m), ' '.join(f'{n} %.1f (%.2f)' % ax(RTc[n], psi, m) for n in ('rt stored', 'rt old confirmed', 'newphys')))
    print('per left station front/rear measured:'); [print(round(np.median(DX[k]), 2), *(np.round(ax(MS, psi, k & h), 1)[0] for h in (np.abs(rel) < 90, np.abs(rel) >= 90))) for k in ((PO.station == n).values for n in PO.station.unique()) if abs(np.median(DX[k])) >= 1.65]
    print('\nc) robot-frame residual transferred'); b = ((rel % 360)//30).astype(int)
    for n in ('rt stored', 'rt old confirmed', 'newphys'):
        e = MS-RTc[n]; s = RTc[n].copy()
        for t, f in ((DX < 0, DX > 0), (DX > 0, DX < 0)): pr = np.array([e[out & f & (b == k)].mean() for k in range(12)]); s[out & t] += pr[b[out & t]]
        z = score(s); y = score(RTc[n]); print(n, {k: (round(y[k], 3), round(z[k], 3)) for k in ('L', 'R', 'ampL', 'ampR', 'rmsL', 'rmsR')})
