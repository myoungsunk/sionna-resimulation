"""Equal-footing test at the 14 sweep stations beyond 1.65 m. s from the measured sweep; tag and anchor FFD at the confirmed mounting; band centre, direct path unless said.
Written before results. Same held-out folds for all: one 30-deg heading block of one station is left out at a time (random blocks give the same idea; a block stops neighbours leaking).
 RT        : nothing fitted.
 ANCHOR    : anchor pattern wrong. Free incident polarisation (2 complex, 3 real for s) that is a linear function of dx on each side (6 real per side, 12 in all).
 ROOM free : any fixed cause in the room, upper bound: per station free incident direct wave (3) + one extra wave from a free direction (grid of 168) with free polarisation (4) = 9 per station (126).
 ROOM one  : one point reflector fixed in the room (x, y, z) with complex strength, isotropic, delay-weighted with the pulse (5 in all).
 ROBOT one : the same reflector fixed on the robot (5 in all).   ANCHOR one: the same reflector within 0.5 m of the anchor (5).
 ROBOT free: tag pattern error common to all stations: per port and field component, harmonics e^{im phi}, |m| <= 2, times sin^2 theta, complex (40 real in all).
 Combinations: ANCHOR+ROBOT free.   Scores: held-out rms, in-fit rms, psi0 of the four cells (left/right x front/rear). Repeat visits differ by 0.14-0.22, so about 0.10-0.16 rms is the floor of a perfect model."""
import sys; sys.path.insert(0, '/mnt/project-files/psi0_cause_20261228/code'); from scan import *; import scan as S
from scipy.optimize import least_squares
from multiprocessing import get_context
C0 = 299792458.; f0 = 6.5e9; kw = 2*np.pi*f0/C0; ANC = np.array([5.3564, 0., 1.8]); rt = rz(180); ra = rz(180)@AR
def basis_E(): pass
def tag(B, yaw, th, ph):   # response of ports (A=+45, B=-45) to unit theta / phi field from direction (th, ph): (port, comp, n)
    et, ep = P.sph_basis(th, ph); o = []
    for b in B: F = np.stack([P.field_world(BK1[b], rz(y)@rt, th[i:i+1], ph[i:i+1])[0, 0] for i, y in enumerate(yaw)]); o.append(np.stack([(F*et).sum(-1), (F*ep).sum(-1)]))
    return np.stack(o)
wr = lambda a: (a+180) % 360-180
if True:
    S.init(); jm = int(np.argmin(abs(g-f0))); BK1 = [P.Bank(dict(theta_deg=np.rad2deg(b.theta), phi_deg=np.rad2deg(b.phi), e_theta=b.e_theta[jm:jm+1], e_phi=b.e_phi[jm:jm+1], freqs_hz=g[jm:jm+1])) for b in S.BK]
    sel = np.flatnonzero(np.abs(DX) >= 1.65); y = MS[sel]; yaw = S.YAW[sel]; pos = S.U[S.INV[sel]]; dx = DX[sel]; stn, si = np.unique(PO.station.values[sel], return_inverse=True); n = len(sel)
    v = ANC-pos; r0 = np.linalg.norm(v, axis=1); th = np.arccos(v[:, 2]/r0); ph = np.arctan2(v[:, 1], v[:, 0]); R0 = tag((0, 1), yaw, th, ph); rel = wr(np.rad2deg(ph)-yaw)
    # incident direct field from the anchor FFD: components on theta, phi at the tag
    et, ep = P.sph_basis(th, ph); ta, pa = np.arccos(-v[:, 2]/r0), np.arctan2(-v[:, 1], -v[:, 0]); EA = P.field_world(BK1[1], ra, ta, pa)[0]; e0 = np.stack([(EA*et).sum(-1), (EA*ep).sum(-1)]); e0 = e0/np.linalg.norm(e0, axis=0)
    q2 = 2*np.deg2rad(yaw); X3 = np.c_[np.ones(n), np.cos(q2), np.sin(q2)]; Fm = np.abs(rel) < 90; cells = [(dx < 0) & Fm, (dx < 0) & ~Fm, (dx > 0) & Fm, (dx > 0) & ~Fm]
    axis = lambda s: [round(float(np.rad2deg(np.arctan2(*np.linalg.lstsq(X3[m], s[m], rcond=None)[0][[2, 1]]))/2), 1) for m in cells]
    fold = si*12+((yaw % 360)//30).astype(int); fu = np.unique(fold); grp = np.random.default_rng(3).permutation(len(fu)) % 12; FG = grp[np.searchsorted(fu, fold)]   # 12 groups of (station, 30-deg block)
def sfrom(a): p = np.abs(a)**2; return (p[0]-p[1])/(p[0]+p[1]+1e-12)
def rep(nm, pred, cv, k): return dict(model=nm, par=k, fit=np.sqrt(np.mean((pred-y)**2)), heldout=np.sqrt(np.mean((cv-y)**2)), ho_L=np.sqrt(np.mean((cv-y)[dx < 0]**2)), ho_R=np.sqrt(np.mean((cv-y)[dx > 0]**2)), LF_LR_RF_RR_heldout=axis(cv))
# --- parametric models: m(p) -> s for all rows
def anchor_e(p):
    p = p.reshape(2, 6); sd = (dx > 0).astype(int); u = (np.abs(dx)-2.5); D1 = (p[sd, 0]+u*p[sd, 1])+1j*(p[sd, 2]+u*p[sd, 3]); c = (p[sd, 4]+u*p[sd, 5]); return np.stack([e0[0]*(1+c)+D1*e0[1], e0[1]-D1.conj()*0+0*e0[0]])
az = np.deg2rad(wr(np.rad2deg(ph)-yaw)); HM_ = np.stack([np.exp(1j*m*az) for m in (-2, -1, 0, 1, 2)])*np.sin(th)**2
def robot_R(p): c = (p[:20]+1j*p[20:]).reshape(2, 2, 5); return R0+np.einsum('abm,mn->abn', c, HM_)*SC
SC = np.sqrt(np.mean(np.abs(R0)**2))
MOD = {'ANCHOR': (12, lambda p: sfrom(np.einsum('abn,bn->an', R0, anchor_e(p)))), 'ROBOT free': (40, lambda p: sfrom(np.einsum('abn,bn->an', robot_R(p), e0))), 'ANCHOR+ROBOT free': (52, lambda p: sfrom(np.einsum('abn,bn->an', robot_R(p[12:]), anchor_e(p[:12]))))}
def fitp(a):
    nm, gr = a; k, m = MOD[nm]; tr = FG != gr if gr >= 0 else np.ones(n, bool); lam = .15
    best = min((least_squares(lambda p: np.r_[(m(p)-y)[tr], lam*p], x0, max_nfev=60) for x0 in (np.zeros(k), np.random.default_rng(1).normal(0, .1, k))), key=lambda r: r.cost); return m(best.x)
# --- room free: per station, direct wave free + one extra wave from a direction grid
GTH, GPH = [a.ravel() for a in np.meshgrid(np.deg2rad([30, 60, 90, 115]), np.deg2rad(np.arange(0, 360, 30)))]
def roomfree(a):
    s_, gr = a; m = np.flatnonzero(si == s_); tr = (FG[m] != gr) if gr >= 0 else np.ones(len(m), bool); yy = y[m]; b0 = R0[:, :, m]; e_ = e0[:, m].mean(1); out = None
    def solve(Rx, x0, k): 
        def md(p): E = np.array([e_[0]*(1+p[0])+1j*p[1]+p[2], e_[1]]); a_ = np.einsum('abn,b->an', b0, E); a_ = a_+(np.einsum('abn,b->an', Rx, p[3:5]+1j*p[5:7]) if k == 7 else 0); return sfrom(a_)
        r = least_squares(lambda p: np.r_[(md(p)-yy)[tr], .1*p], x0, max_nfev=12); return r.cost, md(r.x)
    c1, s1 = solve(None, np.zeros(3), 3); best = (np.inf, None)
    for q in range(len(GTH)): t_ = np.full(len(m), GTH[q]); p_ = np.full(len(m), GPH[q]); Rx = tag((0, 1), yaw[m], t_, p_); r = solve(Rx, np.r_[np.zeros(3), .1, .1, .1, -.1], 7); best = min(best, r, key=lambda z: z[0])
    return m, s1, best[1]
# --- one reflector: room- or robot-fixed
nf = 257; ff = 6250.4e6+1.95e6*np.arange(nf); hn = np.hanning(nf); tt = np.linspace(-6e-9, 6e-9, 1201); pul = np.abs(np.array([np.sum(hn*np.exp(2j*np.pi*(ff-ff.mean())*t)) for t in tt])); pul /= pul.max(); t1 = tt[np.argmax(pul >= .3)]; wd = lambda D: np.interp(t1-D/C0, tt, pul)/.3
AMP = np.array([.1, .2, .4, .8, 1.6]); PHS = np.exp(1j*np.arange(0, 2*np.pi, np.pi/6))
def refl(a):
    kind, q = a; q = np.array(q); Q = np.broadcast_to(q, (n, 3)) if kind != 'robot' else pos+np.einsum('nij,j->ni', np.stack([rz(w_) for w_ in yaw]), q); u = Q-ANC; r1 = np.linalg.norm(u, axis=1); z = Q-pos; r2 = np.maximum(np.linalg.norm(z, axis=1), .03)
    dl = r1+r2-r0; W = wd(dl); t2, p2 = np.arccos(np.clip(z[:, 2]/r2, -1, 1)), np.arctan2(z[:, 1], z[:, 0]); E = P.field_world(BK1[1], ra, np.arccos(np.clip(u[:, 2]/r1, -1, 1)), np.arctan2(u[:, 1], u[:, 0]))[0]/np.linalg.norm(EA, axis=1)[:, None]
    a2, b2 = P.sph_basis(t2, p2); Es = np.stack([(E*a2).sum(-1), (E*b2).sum(-1)]); Rx = tag((0, 1), yaw, t2, p2); d_ = np.einsum('abn,bn->an', R0, e0); x_ = np.einsum('abn,bn->an', Rx, Es)*W*np.exp(-1j*kw*dl)*r0/(np.maximum(r1, .1)*np.maximum(r2, .1))*.1
    al = (AMP[:, None]*PHS).ravel(); s_ = np.stack([sfrom(d_+x_*c) for c in al]); return s_, float(dl.min()), float(dl.max())
def refl_job(a): s_, lo, hi = refl(a); e2 = (s_-y)**2; return np.array([[e2[:, FG == k].sum(1) for k in range(12)]])[0], s_.astype(np.float32), lo, hi
if __name__ == '__main__':
    import time; t0 = time.time(); R = [rep('RT', RTs := np.load('/home/user/w/cause/k.npz')['rt old confirmed'][sel], RTs, 0), rep('direct path FFD', (d0 := sfrom(np.einsum('abn,bn->an', R0, e0))), d0, 0)]
    with get_context('fork').Pool(4) as p:
        J = [(m, k) for m in MOD for k in range(-1, 12)]; o = p.map(fitp, J, chunksize=1)
        for m in MOD: P_ = o[J.index((m, -1))]; cv = np.zeros(n); [cv.__setitem__(FG == k, o[J.index((m, k))][FG == k]) for k in range(12)]; R.append(rep(m, P_, cv, MOD[m][0]))
        print('param', time.time()-t0, flush=True)
        gx = [('room', (x, y_, z)) for x in np.arange(1., 10., .25) for y_ in (-1.75, -1.2, -.95, -.6, -.3, 0, .3, .6, .95, 1.1) for z in (.05, .3, .6, .9, 1.2, 1.5, 1.8, 2.1, 2.4, 2.65)]; ga = [('anchor', (5.3564+a, b, 1.8+c)) for a in np.arange(-.5, .51, .1) for b in np.arange(-.5, .51, .1) for c in (-.2, -.1, 0, .1, .2, .3) if a*a+b*b+c*c > .005]
        gb = [('robot', (a, b, c)) for a in np.arange(-.25, .26, .05) for b in np.arange(-.2, .21, .05) for c in (-.2, -.15, -.1, -.05, 0, .05, .1, .15) if a*a+b*b+c*c > .003]
        for nm, G in (('ROOM one', gx), ('ANCHOR one', ga), ('ROBOT one', gb)):
            r = p.map(refl_job, G, chunksize=8); E2 = np.stack([q[0] for q in r]); tot = E2.sum(1); b = np.unravel_index(tot.argmin(), tot.shape); cv = np.zeros(n)
            for k in range(12): c = np.unravel_index((tot-E2[:, k]).argmin(), tot.shape); cv[FG == k] = r[c[0]][1][c[1]][FG == k]
            R.append(rep(nm, r[b[0]][1][b[1]], cv, 5)); top = np.argsort(tot.min(1))[:6]; print(nm, len(G), 'best', np.round(G[b[0]][1], 2), 'excess path %.2f-%.2f m' % r[b[0]][2:], 'next', [tuple(np.round(G[t][1], 2).tolist()) for t in top], np.sqrt(tot.min(1)[top]/n).round(3), flush=True)
        print('refl', time.time()-t0, flush=True)
    d = pd.DataFrame(R); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/room_vs_robot.csv', index=False); pd.set_option('display.width', 220, 'display.max_colwidth', 60); print('measured', axis(y)); print(d.round(3).to_string())
