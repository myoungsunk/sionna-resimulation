"""조건 H(새 FFD)·A″(기존 FFD) 설정에서 뱅크 좌표 변형 64조합의 잡음 없는 s 와 실측 잔차. -> out/frame_variants.csv, out/checks.csv"""
import bank, rtpost, obs as O, sys, time, copy, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
P = rtpost.P; rz = rtpost.rz; M = np.diag([1., -1., 1.]); VA = [(a, m) for m in (0, 1) for a in (0, 90, 180, 270)]
def T(a, m): return np.round(rz(a))@(M if m else np.eye(3))
def flip(b, a, m):
    """확인용: 격자를 직접 옮긴 뱅크. phi 격자는 -180..180, 1도."""
    o = copy.copy(b); et, ep = b.e_theta[:, :, :360], b.e_phi[:, :, :360]
    if m: i = (-np.arange(-180, 180)+180) % 360; et, ep = et[:, :, i], -ep[:, :, i]
    et, ep = np.roll(et, a, 2), np.roll(ep, a, 2); o.e_theta, o.e_phi = (np.concatenate([e, e[:, :, :1]], 2) for e in (et, ep)); return o
def init(k):
    bank.use(k); rtpost.init(257); b = rtpost.G['banks']; assert np.abs(b[0].e_theta[:, :, 0]-b[0].e_theta[:, :, 360]).max() < 1e-3*np.abs(b[0].e_theta).max()
def H_(seg, tag, anc):
    """tag: [(뱅크 두 개, 회전)], anc: [(송신 뱅크, 회전)] -> H (tag, anc, freq, 포트)"""
    H = np.zeros((len(tag), len(anc), 257, 2), complex)
    for k, tau, ang, J, m in seg:
        f = tag[0][0][0].freqs_hz[k]; w = None if len(k) == 257 else k; ph = np.exp(-2j*np.pi*f[:, None]*tau)*m[:, 3]
        E = np.stack([np.einsum('fnij,fnj,fn->fni', J, P.field_world(b, R, ang[0], ang[1], w), ph) for b, R in anc]); F = np.stack([[P.field_world(q, R, ang[2], ang[3], w) for q in b] for b, R in tag]); H[:, :, k] = np.einsum('tqfni,afni->tafq', F, E, optimize=True)
    return H
def s_(H): p, m, _ = rtpost.fp_obs(H); return (m-p)/(m+p)      # 첫째 = LP-45 = 로그 B, 둘째 = LP+45 = 로그 A
def one(j):
    f, y = j; b = rtpost.G['banks']; R = rz(y)@rz(180); A = rtpost.ANCHOR_ROT; return s_(H_(rtpost.segments(f, rtpost.G['bins']), [(b, R@T(*v)) for v in VA], [(b[0], A@T(*v)) for v in VA]))
FL = {}
def chk(j):
    f, y = j; b = rtpost.G['banks']; R = rz(y)@rz(180); A = rtpost.ANCHOR_ROT
    if not FL: FL.update({v: [flip(q, *v) for q in b] for v in VA})
    return np.abs(s_(H_(rtpost.segments(f, rtpost.G['bins']), [(FL[v], R) for v in VA], [(FL[v][0], A) for v in VA]))-one(j)).max()
def azim(b, R, i=128):
    """정면(국소 +z 근처) 전계의 편파 장축 방위각 (deg, -90..90)."""
    e = P.field_world(b, R, np.array([1e-6]), np.array([0.]))[i, 0]; q = np.stack([e.real, e.imag])[:, :2]; w, v = np.linalg.eigh(q.T@q); return (np.rad2deg(np.arctan2(v[1, -1], v[0, -1]))+90) % 180-90
if __name__ == '__main__':
    L, C = [], []; Q = pd.read_csv(bank.RUN4/'out/resid_slots.csv.gz')
    for k, c, n in (('newH', 'H', 'new'), ('oldH', 'Y', 'old')):
        bank.verify(k); init(k); b = rtpost.G['banks']
        for q, pn in ((b[0], 'LP-45'), (b[1], 'LP+45')): z = [azim(q, T(*v)) for v in VA]; C.append((n, f'{pn} 정면 편파 방위각: 항등, 거울상, 90° 회전, 거울상 뒤 90° 회전', ', '.join(f'{z[i]:.2f}' for i in (0, 4, 1, 5)), abs((z[0]+z[4]+90) % 180-90) < 1e-3 and abs((z[1]-z[0]-90+90) % 180-90) < 1e-3))
        S = {}
        for w in ('bz', 'loop'):
            t, d = O.poses(w); J = [(t/f, y) for f, y in zip(d.trace_file, d.yaw_deg)]; t0 = time.time()
            with ProcessPoolExecutor(12, initializer=init, initargs=(k,)) as ex: s = np.array(list(ex.map(one, J, chunksize=10))); 
            with ProcessPoolExecutor(1, initializer=init, initargs=(k,)) as ex: e = max(ex.map(chk, J[::len(J)//150][:150], chunksize=25))
            o = np.load(bank.CACHE[k]/f'obs_{w}.npz'); assert (o['trace_file'] == d.trace_file.values).all(); i = np.abs(s[:, 0, 0]-o['s'][:, 0, 3]).max(); C += [(n, f'{w} 항등과 4차 {c} 관측의 s 최대차 ({len(J)}자세)', f'{i:.1e}', i <= 1e-12), (n, f'{w} 행렬 방식과 격자를 뒤집은 뱅크의 s 최대차 (150자세 × 64조합)', f'{e:.1e}', e <= 1e-10)]
            S[w] = (s, d); np.savez(bank.RUN/f'cache/s64_{n}_{w}.npz', s=s, trace_file=d.trace_file.values.astype(str)); print(n, w, round(time.time()-t0), 's', i, e, flush=True)
        for r in ('Loop', 'Zigzag', 'B'):
            s, d = S['loop' if r == 'Loop' else 'bz']; i = np.flatnonzero(d.run == {'Zigzag': 'C2'}.get(r, r)); q = Q[(Q.route == r) & Q.both]; g = np.abs(d.t_mono_s.values[i][None]-q.t.values[:, None]); assert g.min(1).max() < 1e-3; s = s[i[g.argmin(1)]]; assert np.isfinite(s).all() and np.abs(s[:, 0, 0]-q[f's_{c}']).max() < 1e-7
            for a, u in enumerate(VA):
                for h, v in enumerate(VA): x = s[:, a, h]; L.append(dict(bank=n, tag_rot=u[0], tag_mirror=u[1], anchor_rot=v[0], anchor_mirror=v[1], route=r, n=len(q), rmse=np.sqrt(np.mean((q.s_meas.values-x)**2)), corr=np.corrcoef(q.s_meas, x)[0, 1]))
    pd.DataFrame(L).to_csv(bank.RUN/'out/frame_variants.csv', index=False, float_format='%.6g'); C = pd.DataFrame(C, columns=['bank', 'check', 'value', 'ok']); C.to_csv(bank.RUN/'out/checks.csv', index=False); print(C.to_string()); sys.exit(int(not C.ok.all()))
