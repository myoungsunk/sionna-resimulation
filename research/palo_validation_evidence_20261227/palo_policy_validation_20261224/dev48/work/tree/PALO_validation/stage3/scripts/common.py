"""Stage 3 공통: 고정된 C6 필터(ekf.py 원문)를 메모리에서 읽어 입력, 관측 모델 호출, 초기 회전, 기록만 바꾼다. 원본 파일은 고치지 않는다."""
import os, sys
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[v] = '1'
sys.dont_write_bytecode = True
from contextlib import nullcontext
from pathlib import Path
import numpy as np, pandas as pd
V = Path(__file__).resolve().parents[2]; S3 = V/'stage3'; OUT = S3/'out'; CACHE = S3/'cache'
A = V/'stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'; B = V/'stage0/src/repo/research/awpl_rotation_info_20261221'
sys.path[:0] = [str(A/'c6_snapshot/code'), str(V/'stage1/scripts')]
import ekf
TAGS = [0, 17.5, 20, 22.5, 25, 27.5, 45, -17.5, -20, -22.5, -25, -27.5, -45]; ROUTES = ['Loop', 'Zigzag', 'B']; SEED = 20261222; FP = 3   # obs.npz 변형 3 = 첫 경로, 중복 전부 제거
INPUT = {r: A/f'c6_snapshot/inputs/{r}.npz' for r in ('Loop', 'Zigzag')} | {'B': A/'supplementary_inputs/B.npz'}

PATCH = [("with np.load(path, allow_pickle=False) as file:", "with LOAD(route) as file:"),
 ("hv,hx,hp=model.hs(St[:,0],St[:,2]); Hr[:,0],Hr[:,2]=hx,hp", "hv,hx,hy,hp=SMODEL(St[:,0],St[:,1],St[:,2]); Hr[:,0],Hr[:,1],Hr[:,2]=hx,hy,hp"),
 ("        ups=(['r'] if arm", "        St=INIT(St)\n        ups=(['r'] if arm"),
 ("                    K=PH/Sn[:,None]; K[~ok]=0;", "                    REC[q].append((row.t,ni.copy(),ok.copy()))\n                    K=PH/Sn[:,None]; K[~ok]=0;"),
 ("rb=St[:,4].copy()))\n", "rb=St[:,4].copy()))\n                EPO.append((St[:,:3].copy(),P[:,2,2].copy()))\n")]
SRC = (A/'c6_snapshot/code/ekf.py').read_text(encoding='utf-8')
for o, n in PATCH: assert SRC.count(o) == 1, o; SRC = SRC.replace(o, n)
ns = dict(ekf.__dict__); exec(compile(SRC, 'ekf_stage3', 'exec'), ns); ns['CONFIG']['filter']['routes']['B'] = {}
M4 = ekf.Model(pd.read_csv(A/'c6_snapshot/calibration/stations_22.csv', float_precision='round_trip'))
COV = ekf.COV; _inp = {}

def inputs(r):
    if r not in _inp:
        with np.load(INPUT[r], allow_pickle=False) as f: _inp[r] = {k: f[k] for k in f.files}
    return _inp[r]

def truth(r, t):
    T = inputs(r)['Tr']; return [np.interp(t, T[:, 0], T[:, k]) for k in (1, 2, 3)]

def station(m, tag):
    """x 만의 스테이션 모델을 psi+tag 로 평가."""
    g = np.deg2rad(tag)
    def f(x, y, psi): h, hx, hp = m.hs(x, psi+g); return h, hx, 0.0, hp
    return f

def ma():
    """RT 중앙선 스윕 26개 -> 22개 지점. M4 와 같은 병합 규칙."""
    q = pd.read_csv(B/'inputs/station_pose_vs_rt.csv'); return merged(q, 's_sim')

def merged(q, col):
    m4 = pd.read_csv(A/'c6_snapshot/calibration/stations_22.csv', float_precision='round_trip'); rows = []
    def fit(k):
        d = q[(q.station == k) & np.isfinite(q[col])]; p = np.deg2rad(d.psi_deg.values)
        return np.linalg.lstsq(np.c_[np.ones(len(p)), np.cos(2*p), np.sin(2*p)], d[col].values, rcond=None)[0]
    for r in m4.itertuples(): rows.append((r.dx, *np.mean([fit(k) for k in r.station.split('+')], 0)))
    return ekf.Model(pd.DataFrame(rows, columns=['dx', 'c0', 'a', 'b']))

class Direct:
    """Mb: 직접파 (x, y, psi+tag) 에 관측과 같은 첫 경로 처리. 패턴 보간과 좌표 규약은 ffd_los.py."""
    def __init__(self, full=False):
        import s1
        F = s1.F; self.F = F; z = np.load(s1.sub('LP_plus45', 257)); self.b = [dict(th=np.deg2rad(z['theta_deg']), ph=np.deg2rad(z['phi_deg']))]; self.b = self.b*2 if (CACHE/'E_minus.npy').exists() else [F.load(s1.sub(n, 257)) for n in ('LP_plus45', 'LP_minus45')]
        self.f = 6250.4e6+1.95e6*np.arange(257); N = 1028; self.taps = np.arange(N if full else 96); self.w = np.hanning(257)/self.f
        self.D = np.exp(2j*np.pi*np.outer(np.arange(257), self.taps)/N)/N
        self.E = []                                                                          # (theta, phi, f, 2). 메모리 맵이라 프로세스끼리 공유한다
        for n, b in zip(('plus', 'minus'), self.b):
            p = CACHE/f'E_{n}.npy'
            if not p.exists(): np.save(p, np.stack([b['Et'], b['Ep']], -1).transpose(1, 2, 0, 3))
            self.E.append(np.load(p, mmap_mode='r'))
        self.th0, self.ph0 = self.b[0]['th'][0], self.b[0]['ph'][0]; self.d = np.deg2rad(1.0)
    def pat(self, E, kl):
        """국소 직교 성분 (N, f, 3). ffd_los._interp / field_world 와 같은 식."""
        th = np.arccos(np.clip(kl[:, 2], -1, 1)); ph = np.arctan2(kl[:, 1], kl[:, 0]); p = (ph-self.ph0) % (2*np.pi)
        a = np.clip((th-self.th0)/self.d, 0, E.shape[0]-1-1e-9); b = np.clip(p/self.d, 0, E.shape[1]-1-1e-9); i, j = a.astype(int), b.astype(int); u, v = (a-i)[:, None, None], (b-j)[:, None, None]
        e = E[i, j]*(1-u)*(1-v)+E[i+1, j]*u*(1-v)+E[i, j+1]*(1-u)*v+E[i+1, j+1]*u*v
        ct, st, cp, sp = np.cos(th), np.sin(th), np.cos(ph), np.sin(ph)
        return e[..., :1]*np.stack([ct*cp, ct*sp, -st], 1)[:, None]+e[..., 1:]*np.stack([-sp, cp, 0*sp], 1)[:, None]
    def ports(self, x, y, psi, L=None, tap=None):
        """Hann 창과 1/f 를 곱한 두 포트 응답을 표본 시각으로 옮긴 값 (N, 포트, tap)."""
        F = self.F; k = np.stack([x-F.AX, y-F.AY, np.full(len(x), -F.HEIGHT)], 1); r = np.linalg.norm(k, axis=1); k /= r[:, None]; L = r if L is None else L
        Ea = self.pat(self.E[0], k@F.RX180)@F.RX180.T; c, s = np.cos(psi), np.sin(psi); m = -k
        kl = np.stack([c*m[:, 0]+s*m[:, 1], -s*m[:, 0]+c*m[:, 1], m[:, 2]], 1); ph = self.w*np.exp(-2j*np.pi*self.f*(L/299792458.)[:, None]); V = []
        e0, e1 = c[:, None]*Ea[..., 0]+s[:, None]*Ea[..., 1], -s[:, None]*Ea[..., 0]+c[:, None]*Ea[..., 1]    # 앵커 장을 태그 좌표로
        for E in self.E: l = self.pat(E, kl); V.append((e0*l[..., 0]+e1*l[..., 1]+Ea[..., 2]*l[..., 2])*ph)
        V = np.stack(V, 1); return np.abs(V@self.D if tap is None else np.einsum('npf,fn->np', V, self.D[:, tap]))**2, r
    def h(self, x, y, psi):
        P, r = self.ports(x, y, psi); a = np.sqrt(P.sum(1)); i = np.argmax(a >= .3*a.max(1, keepdims=True), 1); p = P[np.arange(len(x)), :, i]
        return (p[:, 1]-p[:, 0])/p.sum(1), i, r
    def model(self, tag, free=False):
        g = np.deg2rad(tag); dx, dp = .01, np.deg2rad(.5)
        def f(x, y, psi):
            psi = psi+g; h, i, r = self.h(x, y, psi); n = len(x); Z = np.zeros(n)
            X = np.concatenate([x+dx, x-dx, x, x, x, x]); Y = np.concatenate([y, y, y+dx, y-dx, y, y]); S = np.concatenate([psi]*4+[psi+dp, psi-dp])
            p, _ = self.ports(X, Y, S, None if free else np.tile(r, 6), np.tile(i, 6)); s = ((p[:, 1]-p[:, 0])/p.sum(1)).reshape(6, n)
            return h, (s[0]-s[1])/(2*dx), (s[2]-s[3])/(2*dx), (s[4]-s[5])/(2*dp)
        return f

def rotate(deg):
    d = np.deg2rad(deg); c, s = np.cos(d), np.sin(d)
    def f(St):
        St = St.copy(); x, y = St[:, 0]-ekf.AXd, St[:, 1]-ekf.AYd; St[:, 0], St[:, 1] = ekf.AXd+c*x-s*y, ekf.AYd+s*x+c*y; St[:, 2] += d; return St
    return f

def run(r, arm, s=None, smodel=None, rot=0):
    """s: 창 밖까지 포함한 X 행 순서의 편파 열(없으면 실측). 반환: t, 상태(시점, seed, 3), P_psi, NIS 기록."""
    d = dict(inputs(r)); X = d['X'].copy()
    if s is not None: X[:, 1] = s
    d['X'] = X; ns['LOAD'] = lambda _: nullcontext(d); ns['SMODEL'] = smodel or station(M4, 0); ns['INIT'] = rotate(rot) if rot else (lambda St: St); ns['REC'] = rec = dict(r=[], s=[]); ns['EPO'] = epo = []
    per, tr, chk = ns['run'](r, arm); return dict(t=tr['t'], h=tr['h'], p=tr['p'], rmse=per.head_rmse.values, mirror=per.mirror.values, St=np.stack([e[0] for e in epo]), P=np.stack([e[1] for e in epo]), rec=rec, gates=chk['gates'], states=chk['states_P'])

wrapd = lambda a: (np.asarray(a)+180) % 360-180
def longest(bad, t):
    """bad 가 이어진 최장 시간 (s). 끝은 다음 시점, 마지막 시점이면 그 시각."""
    b = np.r_[False, bad, False].astype(int); a = np.flatnonzero(np.diff(b) == 1); z = np.flatnonzero(np.diff(b) == -1); return max((t[min(j, len(t)-1)]-t[i] for i, j in zip(a, z)), default=0.)

def metrics(r, o):
    """seed 별 지표 표."""
    t, e = o['t'], o['h']; x, y, psi = truth(r, t); X, Y = o['St'][:, :, 0], o['St'][:, :, 1]; Ph = o['St'][:, :, 2]; pe = np.hypot(X-x[:, None], Y-y[:, None]); sg = np.rad2deg(np.sqrt(o['P'])); u = np.abs(e)/sg
    we = np.hypot(X+2*np.cos(Ph)-(x+2*np.cos(psi))[:, None], Y+2*np.sin(Ph)-(y+2*np.sin(psi))[:, None]); dx, dy = x-ekf.AXd, y-ekf.AYd; d = np.hypot(dx, dy); far = d >= .5
    ea = wrapd(np.rad2deg(np.arctan2(Y-ekf.AYd, X-ekf.AXd)-np.arctan2(dy, dx)[:, None])); eb = wrapd(e-ea); big = (np.abs(e) >= 10) & far[:, None]; rt = big & (np.abs(eb) <= np.abs(e)/3); el = t-inputs(r)['win'][0]; n = e.shape[1]
    m = dict(seed=ekf.SEEDS, L=np.sqrt((e**2).mean(0)), pos_p95=np.percentile(pe, 95, axis=0), work_p95=np.percentile(we, 95, axis=0), out2sig=(u > 2).mean(0), nees=(u**2).mean(0), L60=np.sqrt((e[el <= 60]**2).mean(0)),
             fail_longest_s=[longest(np.abs(e[:, k]) > 5, t) for k in range(n)], n_big=big.sum(0), n_rot=rt.sum(0), mirror=o['mirror'], nonfinite=(~np.isfinite(e)).sum(0)+(~np.isfinite(u)).sum(0))
    for q in 'rs':
        R = o['rec'][q]; m[f'nis_{q}'] = np.mean([a[1] for a in R], 0) if R else np.nan; m[f'rej_{q}'] = 1-np.mean([a[2] for a in R], 0) if R else np.nan
    z = ekf.zidx(dx)
    for k, nm in enumerate(('near', 'mid', 'far')):
        for sd, w in (('L', dy > 0), ('R', dy <= 0)): c = (z == k) & w; m[f'bias_{nm}_{sd}'] = e[c].mean(0) if c.any() else np.nan
    return pd.DataFrame(m)

def observations(r):
    """RT 첫 경로 s(각도별)를 X 행에 맞춘다. 반환: s_RT (행, 13), 대응 상태 표."""
    from_loop = r == 'Loop'; z = np.load(V/f"stage2/post/out/{'loop' if from_loop else 'bz'}/obs.npz")
    P = pd.read_csv(V/'stage2/loop_rt/trace/LOOP_POSES.csv' if from_loop else V.parent/'research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv')
    if 'trace_file' not in P: P['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(P))]
    run_ = {'Loop': ['Loop'], 'B': ['B', 'C2'], 'Zigzag': ['B', 'C2']}[r]; P = P[P.run.isin(run_)]
    order = pd.concat([P[P.run == q] for q in run_]); assert (order.trace_file.values.astype(str) == z['trace_file']).all()   # run.py 의 저장 순서
    k = np.flatnonzero(order.run.values == {'Loop': 'Loop', 'B': 'B', 'Zigzag': 'C2'}[r]); q = order.iloc[k]; X = inputs(r)['X']; tx = X[:, 0]
    j = np.abs(q.t_mono_s.values[None]-tx[:, None]).argmin(1); dt = np.abs(q.t_mono_s.values[j]-tx); ok = dt < 1e-3
    assert len(set(j[ok])) == ok.sum() and (list(z['tags']) == TAGS)
    s = np.full((len(tx), 13), np.nan); s[ok] = z['s'][k[j[ok]], :, FP]; dir_ = np.full_like(s, np.nan); dir_[ok] = z['s'][k[j[ok]], :, 0]
    x, y, psi = truth(r, tx); w = inputs(r)['win']; c = pd.DataFrame(dict(route=r, t=tx, in_window=(tx >= w[0]) & (tx <= w[1]), s_meas_finite=np.isfinite(X[:, 1]), rt=ok, dt=dt, trace_file=np.where(ok, q.trace_file.values[j], ''),
        dpos=np.hypot(q.x_map_m.values[j]-2.0476936631970295-x, q.y_map_m.values[j]-.00571432716697462-y), dyaw=wrapd(q.yaw_deg.values[j]-np.rad2deg(psi)))); c['pose_row'] = q.index.values[j]
    return s, dir_, c

def noise(r, seed=SEED):
    t = inputs(r)['X'][:, 0]; x, y, _ = truth(r, t); return np.random.default_rng([seed, ROUTES.index(r)]).standard_normal(len(t))*np.sqrt(COV['kappa_s']*ekf.vt(x, y, np.array(COV['V_s'])))

def stream(r, s_g, s_0, kind, seed=SEED):
    """s_g: 해당 각도의 RT s, s_0: 0도 RT s."""
    m = inputs(r)['X'][:, 1]; return np.where(np.isfinite(m), s_g+(noise(r, seed) if kind == 'N1' else m-s_0), np.nan)
