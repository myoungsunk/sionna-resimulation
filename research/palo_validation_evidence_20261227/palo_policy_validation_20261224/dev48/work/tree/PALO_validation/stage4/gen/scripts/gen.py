"""Stage 4A 관측 생성기. 진입점 하나: generate(route, gamma, seed, fit) 또는
  python -B gen.py --route Loop --gamma 22.5 --seed 0 --train B Zigzag --out x.npz [--poses 표.csv --trace 폴더 --inputs 입력.npz]
순서: RT 첫 경로 포트 전력 -> dB 잡음(공통, 포트별, 시간 상관, 보정 편향) -> 수신 판정 -> 선형 전력에서 s -> 거리 -> 필터 입력 X.
포트 이름은 실측 A/B (A = HFSS LP-45, B = LP+45), s = (A-B)/(A+B)."""
import sys, argparse, functools
from pathlib import Path
sys.dont_write_bytecode = True
V = Path(__file__).resolve().parents[3]; G = V/'stage4/gen'; sys.path[:0] = [str(V/'stage3/scripts'), str(V/'stage2/post/scripts')]
from common import *
from scipy.signal import lfilter
from scipy.optimize import curve_fit
HZ = ekf.H; EDGE = [0, .8, 2, 9]; KN = np.array([-20., -12., -6., -3., 0.]); ANT = 16436; BASE = dict(sens=0., cap='train')
db = lambda p: 10*np.log10(p)

@functools.lru_cache(None)
def slots(route, inp=None):
    """창 안의 모든 거래 슬롯과 참 자세. inp: 새 경로의 입력 npz(U, X, Tr, win, txn)."""
    if inp: INPUT[route] = Path(inp)
    z = inputs(route); w = z['win']; X = z['X']; k = (X[:, 0] >= w[0]) & (X[:, 0] <= w[1]); n = z['txn'][k]; q = pd.DataFrame(dict(txn=np.arange(n[0], n[-1]+1))); q['t'] = np.interp(q.txn, n, X[k, 0])
    q = q.merge(pd.DataFrame(dict(txn=n, s=X[k, 1], rng=X[k, 2], row=True)), on='txn', how='left'); q['row'] = q.row.notna()
    q['x'], q['y'], q['yaw'] = truth(route, q.t.values); q['rho'] = np.hypot(q.x-ekf.AXd, q.y-ekf.AYd); q['L'] = np.hypot(q.rho, HZ); q['z'] = np.digitize(q.rho, EDGE[1:3]); return q

@functools.lru_cache(None)
def power(route, gamma, poses=None, trace=None, inp=None):
    """슬롯별 RT 첫 경로 전력 dB (실측 A, B), 첫 탭 미검출 표시. 저장된 13각은 obs.npz, 그 밖의 각도나 새 경로는 trace 를 후처리한다."""
    q = slots(route, inp)
    if poses is None:
        lp = route == 'Loop'; P_ = pd.read_csv(V/'stage2/loop_rt/trace/LOOP_POSES.csv' if lp else V.parent/'research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv'); trace = V/'stage2/loop_rt/trace' if lp else V.parent/'research/pol_heading_causal_20261221/P4/server_trace/rt1/trace'
        if 'trace_file' not in P_: P_['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(P_))]
        o = pd.concat([P_[P_.run == r] for r in (['Loop'] if lp else ['B', 'C2'])]); k = np.flatnonzero(o.run == {'Zigzag': 'C2'}.get(route, route)); d = o.iloc[k]
    else: d = pd.read_csv(poses); k = None
    if k is not None and gamma in TAGS:
        z = np.load(V/f"stage2/post/out/{'loop' if lp else 'bz'}/obs.npz"); assert (z['trace_file'] == o.trace_file.values.astype(str)).all(); g = TAGS.index(gamma); pb, pa, tap = z['PB'][k, g, FP], z['PA'][k, g, FP], z['tap'][k, g, 0, 3]
    else:
        f = G/f'cache/pw_{route}_{gamma:g}.npz'
        if not f.exists(): import rtpost; o_ = rtpost.synth(trace, d, tags=[gamma], workers=12); np.savez(f, PA=o_['PA'][:, 0, FP], PB=o_['PB'][:, 0, FP], tap=o_['tap'][:, 0, 0, 3], t=d.t_mono_s.values)
        z = np.load(f); assert np.array_equal(z['t'], d.t_mono_s.values); pa, pb, tap = z['PA'], z['PB'], z['tap']
    t = d.t_mono_s.values; j = np.abs(t[None]-q.t.values[:, None]).argmin(1); gap = np.abs(t[j]-q.t.values)
    assert np.percentile(gap, 90) < 1e-3 and gap.max() < 2, (route, gap.max()); return db(pb[j]), db(pa[j]), tap[j] == 0, gap > 1e-3

def depth(a, b):
    """포트 깊이: 두 포트 합 대비 dB."""
    t = 10*np.log10(10**(a/10)+10**(b/10)); return np.r_[a-t, b-t]
def hat(v, kn):
    v = np.clip(v, kn[0], kn[-1]); return np.stack([np.interp(v, kn, np.eye(len(kn))[i]) for i in range(len(kn))], 1)
def acf(e, n=100):
    e = np.asarray(e, float); e = e-np.nanmean(e); return np.r_[1, [np.nanmean(e[k:]*e[:-k]) for k in range(1, n)]/np.nanmean(e**2)]
def efold(e, dt, n=300):
    a = acf(e, min(n, len(e)//2)); i = np.flatnonzero(a < np.exp(-1)); return np.nan if not len(i) else dt*(i[0]-1+(a[i[0]-1]-np.exp(-1))/(a[i[0]-1]-a[i[0]]))
def fit_acf(L, n):
    """L: 표준화 잔차 목록. rho(k) = w exp(-k/tau)."""
    k = np.arange(1, n); A = np.average([acf(e, n)[1:] for e in L], axis=0, weights=[np.isfinite(e).sum() for e in L]); return tuple(curve_fit(lambda k, w, t: w*np.exp(-k/t), k, A, (.8, 20), bounds=((0, .3), (1, 500)))[0])
def series(g, n, w, tau):
    phi = np.exp(-1/tau); u = g.standard_normal(n); u[1:] *= np.sqrt(1-phi**2); return np.sqrt(w)*lfilter([1], [1, -phi], u)+np.sqrt(1-w)*g.standard_normal(n)
def zsd(e, z): return np.array([np.nanstd(e[z == k]) if (z == k).sum() > 30 else np.nanstd(e) for k in range(3)])
QG = np.linspace(.0005, .9995, 400)
def marg(z, table):
    from scipy.special import ndtr
    return np.interp(ndtr(z), QG, table)
def meas(route):
    """실측 포트 전력(보정 후 dBm)과 실패 원인을 슬롯에 맞춘 표."""
    global _M
    try: _M
    except NameError: _M = pd.read_csv(G/'out/meas_txn.csv')
    q = slots(route); return q.merge(_M[_M.route == route][['txn', 'ok', 'failure', 'fp_A', 'fp_B', 'P_A', 'P_B']], on='txn', how='left')

def fit(train, plevel=5, rlevel=5):
    """맞춤 경로만 쓴다. 반환: 계수 사전."""
    D = {r: (meas(r), power(r, 0)) for r in train}; c = dict(train=list(train), plevel=plevel, rlevel=rlevel); E = {}; N = {r: len(q) for r, (q, _) in D.items()}; Z = {r: np.r_[q.z, q.z] for r, (q, _) in D.items()}; H = {r: hat(depth(*p[:2]), KN) for r, (_, p) in D.items()}
    e = {r: np.r_[q.P_A-p[0], q.P_B-p[1]] for r, (q, p) in D.items()}; cat = lambda d: np.concatenate([d[r] for r in train])
    m = {r: np.array([np.nanmean(e[r][:N[r]]), np.nanmean(e[r][N[r]:])]) for r in train}; c['bias'] = np.average([m[r] for r in train], axis=0, weights=[N[r] for r in train]); c['bias_sd'] = np.abs(m[train[0]]-m[train[1]])/np.sqrt(2)
    c['dmean'] = np.zeros(len(KN)); y = {r: e[r]-np.repeat(c['bias'], N[r]) for r in train}; ok = np.isfinite(cat(y))
    if plevel >= 4: c['dmean'] = np.linalg.lstsq(cat(H)[ok], cat(y)[ok], rcond=None)[0]; y = {r: y[r]-H[r]@c['dmean'] for r in train}
    a = cat(y); sd = np.nanstd(a); c['sd'] = np.full((3, len(KN)), sd)
    if plevel >= 2: c['sd'] = np.repeat(zsd(a, cat(Z))[:, None], len(KN), 1)
    if plevel >= 3:
        for k in range(3):
            i = ok & (cat(Z) == k); W = cat(H)[i]; prior = 30; c['sd'][k] = np.sqrt((W.T@a[i]**2+prior*c['sd'][k]**2)/(W.sum(0)+prior))      # 표본이 적은 칸은 구간 분산 쪽으로 당긴다
    u = {r: y[r]/np.sum(H[r]*c['sd'][Z[r]], 1) for r in train}; s = np.nanstd(cat(u)); c['sd'] = c['sd']*s; u = {r: v/s for r, v in u.items()}; pr = [(u[r][:N[r]], u[r][N[r]:]) for r in train]
    A, B_ = (np.concatenate([p[i] for p in pr]) for i in (0, 1)); k = np.isfinite(A) & np.isfinite(B_); c['rho'] = float(np.clip(np.corrcoef(A[k], B_[k])[0, 1], 0, 1))
    c['w'], c['tau'] = fit_acf([v for p in pr for v in p], 100) if plevel >= 1 else (0., 1.); c['marg'] = np.nanquantile(cat(u), QG) if plevel >= 5 else None
    # 수신 판정
    X_, Y_ = [], []; link = diag = tot = out = nr = 0
    for r, (q, _) in D.items():
        f = q.failure.fillna(''); absent = q.ok.isna(); tot += len(q); link += (absent | ((q.ok == False) & ~f.str.contains('RX_TIMEOUT_[AB]'))).sum(); diag += (q.row & q.s.isna()).sum(); v = q.rng.dropna(); nr += len(v); out += ((v <= .5) | (v >= 15)).sum()
        for P_ in 'AB': X_.append(q[f'P_{P_}'].interpolate(limit_direction='both').values); Y_.append(f.str.contains(f'RX_TIMEOUT_{P_}').values.astype(float))
    x, y1 = np.concatenate(X_), np.concatenate(Y_); b = np.array([-5., 0.]); F = np.c_[np.ones(len(x)), (x+100)/10]
    for _ in range(50): p = 1/(1+np.exp(-F@b)); b = b+np.linalg.solve((F*(p*(1-p))[:, None]).T@F+1e-6*np.eye(2), F.T@(y1-p))
    c.update(miss=b, link=link/tot, diag=diag/tot, rout=out/nr, pmin=min(min(q.P_A.min(), q.P_B.min()) for q, _ in D.values()), pmax=max(max(q.P_A.max(), q.P_B.max()) for q, _ in D.values()))
    # 거리: 오차 = 거리 - 기하. 전력 항은 실측 A 포트
    R = {r: q.iloc[(q.txn % 2 == 0).values] for r, (q, _) in D.items()}; er = {r: np.where((q.rng > .5) & (q.rng < 15), q.rng-q.L, np.nan) for r, q in R.items()}; el = {r: (q.rho**2/q.L**2).values for r, q in R.items()}
    HP = {r: hat(q.P_A.values, PK)*np.isfinite(q.P_A.values)[:, None] for r, q in R.items()}; col = [lambda r: np.ones((len(er[r]), 1))]+([lambda r: el[r][:, None]] if rlevel >= 1 else [])+([lambda r: np.nan_to_num(HP[r][:, :-1])] if rlevel >= 4 else [])
    M_ = {r: np.hstack([g(r) for g in col]) for r in train}; a = cat(er); ok = np.isfinite(a) & np.isfinite(np.concatenate([R[r].P_A for r in train])); be = np.linalg.lstsq(cat(M_)[ok], a[ok], rcond=None)[0]; c['rb'] = np.r_[be, np.zeros(1+1+len(PK)-1-len(be))]
    y = {r: er[r]-M_[r]@be for r in train}; mr = [np.nanmean(y[r]) for r in train]; c['rbias_sd'] = abs(mr[0]-mr[1])/np.sqrt(2); a = cat(y); zz = np.concatenate([R[r].z for r in train]); c['rsd'] = zsd(a, zz) if rlevel >= 3 else np.full(3, np.nanstd(a)); u = {r: y[r]/c['rsd'][R[r].z] for r in train}
    c['rw'], c['rtau'] = fit_acf(list(u.values()), 60) if rlevel >= 2 else (0., 1.); c['rmarg'] = np.nanquantile(cat(u), QG) if rlevel >= 5 else None; return c
PK = np.array([-105., -97., -90., -80.])
def calibrate_miss(c, n=6):
    """사후 변형(정식 판정에는 쓰지 않음): 맞춤 경로의 합성 누락률이 실측과 같아지도록 시간초과 절편만 옮긴다. 감도 하한과 시간초과를 겹쳐 세는 문제를 없앤다."""
    c = {**c, 'miss': c['miss'].copy()}; b0 = c['miss'][0]; lo, hi = -8., 2.; w = [len(slots(r)) for r in c['train']]; real = np.average([slots(r).s.isna().mean() for r in c['train']], weights=w)
    for _ in range(12):
        c['miss'][0] = b0+(lo+hi)/2; v = np.average([np.mean([generate(r, 0, 1000+i, c).s.isna().mean() for i in range(n)]) for r in c['train']], weights=w); lo, hi = (lo, (lo+hi)/2) if v > real else ((lo+hi)/2, hi)
    c['miss_shift'] = c['miss'][0]-b0; return c

def generate(route, gamma, seed, c, scen=BASE, src=()):
    """한 벌. 반환: 슬롯별 표(전력 dBm, s, 거리, 누락 원인). 난수는 (seed, 경로)에만 달려 장착각끼리 짝이 맞는다."""
    q = slots(route, *src[2:]); a, b, tap0, filled = power(route, gamma, *src); n = len(q); g = np.random.default_rng([seed, sum(map(ord, route)), 4]); z = q.z.values
    H = hat(depth(a, b), KN); sd = np.sum(H*c['sd'][np.r_[z, z]], 1); u = [series(g, n, c['w'], c['tau']) for _ in range(3)]; v = [np.sqrt(c['rho'])*u[0]+np.sqrt(1-c['rho'])*k for k in u[1:]]
    if c['marg'] is not None: v = [marg(k, c['marg']) for k in v]
    e = np.r_[v[0], v[1]]*sd+H@c['dmean']+np.repeat(c['bias']+c['bias_sd']*g.standard_normal(2), n); p = np.stack([a+e[:n], b+e[n:]])
    lo = c['pmin']+scen['sens']; hi = dict(none=np.inf, train=c['pmax'], low=c['pmax']-3)[scen['cap']]; sat = p > hi; pc = np.minimum(p, hi)
    to = (g.random((2, n)) < 1/(1+np.exp(-(c['miss'][0]+c['miss'][1]*(p+100)/10)))); below = p < lo; U = g.random((3, n)); link = U[0] < c['link']; dm = U[1] < c['diag']
    code = np.select([link, tap0, below[0] | below[1], to[0], to[1], dm], ['LINK', 'FIRST_TAP_UNDETECTED', 'BELOW_SENSITIVITY', 'RX_TIMEOUT_A', 'RX_TIMEOUT_B', 'DIAG_MISSING'], '')
    lost = np.isin(code, ['LINK', 'FIRST_TAP_UNDETECTED', 'BELOW_SENSITIVITY', 'RX_TIMEOUT_A', 'RX_TIMEOUT_B']); P = np.where(lost | dm | np.stack([below[0], below[1]]) | to, np.nan, pc); m = 10**(P/10); s = (m[0]-m[1])/(m[0]+m[1])
    ev = (q.txn % 2 == 0).values; el = (q.rho**2/q.L**2).values; k = c['rb']; j = np.flatnonzero(ev); w = np.full(n, np.nan); w[j] = series(g, len(j), c['rw'], c['rtau'])
    if c['rmarg'] is not None: w[j] = marg(w[j], c['rmarg'])
    bad = U[2] < c['rout']; r = q.L.values+k[0]+k[1]*el+hat(p[0], PK)[:, :-1]@k[2:]+c['rbias_sd']*g.standard_normal()+w*c['rsd'][z]; rc = np.select([~ev, lost, bad], ['NOT_A_LEG', 'TXN_LOST', 'RANGE_OUTLIER'], ''); r = np.where(rc == '', r, np.nan)
    o = pd.DataFrame(dict(txn=q.txn, t=q.t, x=q.x, y=q.y, yaw=q.yaw, pA_dbm=P[0], pB_dbm=P[1], s=s, range_m=r, missing_code=code, range_code=rc, sat_A=sat[0], sat_B=sat[1], rt_filled=filled)); f = o.s[o.s.notna()]
    assert (f.abs() <= 1).all() and (np.nansum(m, 0)[o.s.notna()] > 0).all() and not (m == 0).any() and (o.s.notna() == (np.isfinite(P).all(0))).all(); return o

def xrows(o): return np.c_[o.t, o.s, o.range_m]
if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--route', required=True); a.add_argument('--gamma', type=float, default=0); a.add_argument('--seed', type=int, default=0); a.add_argument('--train', nargs=2, default=['Loop', 'B']); a.add_argument('--plevel', type=int, default=5); a.add_argument('--rlevel', type=int, default=5); a.add_argument('--sens', type=float, default=0); a.add_argument('--cap', default='train', choices=['none', 'train', 'low']); a.add_argument('--misscal', action='store_true'); a.add_argument('--out', required=True)
    for k in ('poses', 'trace', 'inputs'): a.add_argument('--'+k)
    a = a.parse_args(); src = (a.poses, a.trace, a.inputs) if a.poses else (); o = generate(a.route, a.gamma, a.seed, (calibrate_miss if a.misscal else dict)(fit(a.train, a.plevel, a.rlevel)), dict(sens=a.sens, cap=a.cap), src); d = dict(inputs(a.route)); d['X'] = xrows(o); d['txn'] = o.txn.values; np.savez_compressed(a.out, **d); o.to_csv(Path(a.out).with_suffix('.csv'), index=False); print(o.missing_code.value_counts().to_string(), o[['pA_dbm', 'pB_dbm', 's', 'range_m']].describe().round(3).to_string(), sep='\n')
