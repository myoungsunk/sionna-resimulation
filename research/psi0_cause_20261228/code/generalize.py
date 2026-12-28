"""Do the fitted explanations carry over? Same pattern correction form (|m|<=2 harmonics x sin^2 theta, complex) put on (T) the tag as mounted on the robot, (A) the anchor antenna, (S) both antennas with the same correction = the FFD file itself is wrong.
Tests: 12 heading blocks (as models.py), leave one station out, fit one side -> predict the other side, sweep fit -> eight drives (never used in any fit). Written before results."""
from models import *
def mkE(pos_, c=None):
    v_ = ANC-pos_; r_ = np.linalg.norm(v_, axis=1); t_ = np.arccos(v_[:, 2]/r_); p_ = np.arctan2(v_[:, 1], v_[:, 0]); k = (-v_/r_[:, None])@ra; tl, pl = np.arccos(np.clip(k[:, 2], -1, 1)), np.arctan2(k[:, 1], k[:, 0]); E = P.field_world(BK1[1], ra, np.arccos(-v_[:, 2]/r_), np.arctan2(-v_[:, 1], -v_[:, 0]))[0]
    a_, b_ = P.sph_basis(tl, pl); H_ = np.stack([np.exp(1j*m*(pl+np.pi)) for m in (-2, -1, 0, 1, 2)])*np.sin(tl)**2*SC; e1, e2 = P.sph_basis(t_, p_); W = np.stack([a_, b_])@ra.T   # local theta/phi vectors in the world
    G_ = np.stack([[(W[q]*e).sum(-1) for q in (0, 1)] for e in (e1, e2)]); return t_, p_, np.stack([(E*e1).sum(-1), (E*e2).sum(-1)]), G_, H_
class Set:
    def __init__(s, pos_, yaw_): s.t, s.p, s.E, s.G, s.H = mkE(pos_); s.R = tag((0, 1), yaw_, s.t, s.p); a_ = s.p-np.deg2rad(yaw_); s.Ht = np.stack([np.exp(1j*m*a_) for m in (-2, -1, 0, 1, 2)])*np.sin(s.t)**2*SC
    def pred(s, m, p, k=slice(None)):
        c = np.zeros((2, 2, 5), complex); d_ = np.zeros((2, 5), complex)
        if m in 'TS': c = (p[:20]+1j*p[20:40]).reshape(2, 2, 5)
        if m == 'S': d_ = c[1]
        if m == 'A': d_ = (p[:10]+1j*p[10:20]).reshape(2, 5)
        if m == 'B': c = (p[:20]+1j*p[20:40]).reshape(2, 2, 5); d_ = (p[40:50]+1j*p[50:60]).reshape(2, 5)
        E = s.E[:, k]+np.einsum('eqn,qm,mn->en', s.G[..., k], d_, s.H[:, k]); return sfrom(np.einsum('abn,bn->an', s.R[..., k]+np.einsum('abm,mn->abn', c, s.Ht[:, k]), E))
NP_ = dict(T=40, A=20, S=40, B=60); SW_ = Set(pos, yaw)
def fit1(a):
    m, tr = a; k = np.flatnonzero(tr); return min((least_squares(lambda p: np.r_[SW_.pred(m, p, k)-y[k], .15*p], x0, max_nfev=50) for x0 in (np.zeros(NP_[m]), np.random.default_rng(1).normal(0, .1, NP_[m]))), key=lambda r: r.cost).x
if __name__ == '__main__':
    import os; TR = [('all', np.ones(n, bool))]+[(f'b{k}', FG != k) for k in range(12)]+[(f's{k}', si != k) for k in range(len(stn))]+[('L', dx < 0), ('R', dx > 0)]; J = [(m, t, tr) for m in NP_ for t, tr in TR]
    with get_context('fork').Pool(4) as p: o = dict(zip([(m, t) for m, t, _ in J], p.map(fit1, [(m, tr) for m, _, tr in J], chunksize=1)))
    r_ = lambda e: round(float(np.sqrt(np.mean(e**2))), 3); base = SW_.pred('0', None); print('FFD only', r_(base-y), 'L', r_((base-y)[dx < 0]), 'R', r_((base-y)[dx > 0]), axis(base)); R = []
    for m in NP_:
        q = {t: SW_.pred(m, o[m, t]) for t, _ in TR}; cb = sum(np.where(FG == k, q[f'b{k}'], 0) for k in range(12)); cs = sum(np.where(si == k, q[f's{k}'], 0) for k in range(len(stn))); R.append(dict(model=m, par=NP_[m], fit=r_(q['all']-y), block=r_(cb-y), station=r_(cs-y), st_L=r_((cs-y)[dx < 0]), st_R=r_((cs-y)[dx > 0]), L_to_R=r_((q['L']-y)[dx > 0]), R_to_L=r_((q['R']-y)[dx < 0]), cells_station=axis(cs), LR_cells=axis(np.where(dx < 0, q['R'], q['L'])), size=round(float(np.sqrt(np.mean(o[m, 'all']**2))), 2)))
    pd.set_option('display.width', 250, 'display.max_colwidth', 60); d = pd.DataFrame(R); print(d.to_string()); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/generalize.csv', index=False)
    A = np.load('/home/user/w/cause/drv.npy'); k = np.abs(A[:, 0]) >= 1.65; A = A[k][::3]; D = Set(np.c_[A[:, 6], A[:, 7], np.full(len(A), .232)], np.rad2deg(A[:, 2])); rl = np.abs(wr(np.rad2deg(D.p-A[:, 2]))) < 90; ce = [(A[:, 0] < 0) & rl, (A[:, 0] < 0) & ~rl, (A[:, 0] > 0) & rl, (A[:, 0] > 0) & ~rl]; print('drives n', [int(c.sum()) for c in ce])
    Q = [('RT full', A[:, 4]), ('FFD direct', D.pred('0', None))]+[(m, D.pred(m, o[m, 'all'])) for m in NP_]; 
    for nm, s in Q: e = s-A[:, 3]; print(f'{nm:10s} all {r_(e)}', 'LF LR RF RR', [r_(e[c]) for c in ce], 'per drive', [r_(e[A[:, 5] == j]) for j in range(8)])
