"""Candidates on the robot or in the balance of direct path and reflections, confirmed mounting (tag 180, anchor 180, -45 feed) and stored mounting.
 refl a      : every reflected path a times stronger relative to the direct path (= direct path blocked by 20 log a dB), all bearings
 front a w   : the same only when the anchor is within +-w deg of the robot front (blocked from the front)
 plate h     : reflection from a metal deck h cm below the tag; body from +7 cm front to -21 cm rear, +-15 cm (Waffle Pi outline, ASSUMED), soft edge 2 cm; 'full' = unlimited deck
 theta/phi   : tag gain of the vertical-plane field component a dB below the horizontal one at 90 deg off axis (sin^2 law), with phase p (candidate 10 of the earlier study)"""
from scan import *; import scan as S
MNT = dict(stored=(lambda: S.BK, np.eye(3), AR), confirmed=(lambda: S.BK[::-1], rz(180), rz(180)@AR)); D = np.diag([-1., -1., 1.]); wr = lambda a: (a+180) % 360-180
def one(a):
    i, m, kind, p = a; Bf, t, Ra = MNT[m]; B = Bf(); tau, an, J = T0[S.INV[i]]; yaw = S.YAW[i]; Rt = rz(yaw)@t; k0 = int(np.argmin(tau)); th, ph = an[2][k0], an[3][k0]; rel = wr(np.rad2deg(ph)-yaw); w = np.ones(len(tau)); tau, an, J = tau.copy(), [x.copy() for x in an], J.copy()
    if kind == 'refl' or (kind == 'front' and abs(wr(rel-p[2] if len(p) > 2 else rel)) < p[1]): w[:] = p[0]; w[k0] = 1
    if kind == 'plate':
        h, full = p; e = np.pi/2-th; rho = h/np.tan(e); fx, fy = rho*np.cos(np.deg2rad(rel)), rho*np.sin(np.deg2rad(rel)); sm = lambda d: 1/(1+np.exp(-d/.01)); W = 1. if full else sm(.07-fx)*sm(fx+.21)*sm(.15-fy)*sm(fy+.15)
        tau = np.r_[tau, tau[k0]+2*h*np.sin(e)/299792458.]; an = [np.r_[an[0], an[0][k0]], np.r_[an[1], an[1][k0]], np.r_[an[2], np.pi-th], np.r_[an[3], ph]]; J = np.concatenate([J, (D@J[k0])[None]]); w = np.r_[w, W]
    J = J*w[:, None, None]; mod = None
    if kind == 'tp':
        dB, pd_ = p
        def mod(F, Rt_, an_):
            tt, pp = P.sph_basis(an_[2], an_[3]); s2 = np.sin(an_[2])**2; c = 10**(-dB/20*s2)*np.exp(-1j*np.deg2rad(pd_)*s2); out = []
            for f in F: x = (f*tt).sum(-1); y = (f*pp).sum(-1); out.append((x*c)[..., None]*tt+y[..., None]*pp)
            return out
    a_, b_ = fp(H((tau, an, J), B, Rt, Ra, mod)); return (a_-b_)/(a_+b_)
if __name__ == '__main__':
    S.init(); T0 = pickle.load(open('/home/user/w/cause/base_trace.pkl', 'rb')); C = [('none', ())]+[('refl', (a,)) for a in (2, 3, 5, 10)]+[('front', (a, w)) for a in (3, 10) for w in (45, 90)]+[('plate', (h/100, f)) for h in (3, 5, 7, 9, 12) for f in (False, True)]+[('tp', (d, p)) for d in (-6, -3, 3, 6) for p in (0, 60, -60)]
    J = [(i, 'confirmed', k, p) for k, p in C for i in range(895)]; 
    with get_context('fork').Pool(4) as p: o = np.array(p.map(one, J, chunksize=60)).reshape(len(C), 895)
    d = pd.DataFrame([dict(cond='MEASURED', **score(MS))]+[dict(cond=f'{k} {p}', **score(s)) for (k, p), s in zip(C, o)]); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/body.csv', index=False); np.save('/home/user/w/cause/body_s.npy', o); pd.set_option('display.width', 220); print(d.drop(columns='curve').round(3).to_string())
