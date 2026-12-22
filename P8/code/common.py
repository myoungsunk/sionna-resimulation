"""P8 주 무대 공통부. 기존 EKF(run_measured_ffd_ekf.py)를 고치지 않고, 콜백과 _measured_joseph를 실행 중에 감싸 구성을 바꾼다. 저장소 루트에서 실행."""
import ast, contextlib, json, os, sys
from pathlib import Path
import numpy as np, pandas as pd
D = Path('research/pol_heading_causal_20261221'); I = Path('meas_ffd_ekf_results/phase1_inputs'); S = Path('meas_ffd_ekf_results/phase2_short_cache')
os.environ.update(BC2_ROOT=str((I/'bc2').resolve()), WORK=str((I/'reference_precompute').resolve())); sys.path[:0] = ['.', str(I/'analysis')]
import run_measured_ffd_ekf as E
from meas_ffd_forward import load_forward, V4_ANCHOR, REAR0, LAT0
from scipy.interpolate import RegularGridInterpolator
RUNS = ('B', 'C2', 'A1_R19B', 'A2_R19B', 'A2_R20', 'C2S_R20', 'S1_R18', 'S2_R18'); DEV = ('B', 'C2'); TEST = RUNS[2:]; BADCLOCK = ('A2_R19B', 'C2S_R20', 'S2_R18')
CONTRACT = json.loads(Path('meas_ffd_ekf_results/phase2b_final_check/phase2b_parity.json').read_text(encoding='utf8'))['blind_contract']; RRR = np.array(CONTRACT['Rrr']); ELEV = tuple(CONTRACT['elevation']); SPAN = json.loads((S/'short_routes_export_report.json').read_text(encoding='utf8'))['runs']; SW = .09; SEED = 20261221; GATE = 10.83
K = Path('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git'); SEEDS = tuple(range(10, 30)); wrap = lambda a: (a+np.pi) % (2*np.pi)-np.pi
ANCHOR = np.array([E.AX_MAP-REAR0, E.AY_MAP-LAT0]); JOSEPH = E._measured_joseph

def forward(): return load_forward('deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip', 'deliverables/AWPL_3ZONE_GITHUB_20261210/payload', bank41=(), bank257=(K/'LP_plus45_bank.npz', K/'LP_minus45_bank.npz'))
def rss_p1(fw): return np.asarray(fw.validation_floors['M0'])+E.SIG_SP**2

def load(run, m=None):
    """controls, rf, truth(t,x,y,yaw), (lo,hi). 구간은 기존 실행기의 정의를 그대로 쓴다. m이 None이면 옛 truth yaw(재현 대조용), 아니면 map-ICP yaw - m도."""
    if run in DEV:
        sys.modules.setdefault('model', type(sys)('model')); from truth import truth; from ekf_meas import inputs; from still import still_flags
        rf = pd.read_csv(I/f'bc2/ekf_export/rf_txn_{run}.csv', float_precision='round_trip'); rf['t'] = rf.t_begin_mono_ns*1e-9
        U = inputs(run); U['still'] = still_flags(run, len(U), U.ds.values); T, _ = truth(run)
        M = pd.read_pickle(I/f'reference_precompute/mapicp_{run}.pkl').dropna(subset=['mx']).sort_values('t'); my = np.unwrap(M.myaw); assert len(M) == len(T)
    else:
        rf = pd.read_csv(S/run/f'rf_txn_{run}.csv', float_precision='round_trip'); U = pd.read_csv(S/run/'controls.csv', float_precision='round_trip'); T = pd.read_csv(S/run/'truth.csv', float_precision='round_trip'); my = np.unwrap(T.map_yaw)
    T = T[['t', 'x', 'y', 'yaw']].copy(); T['yaw'] = np.unwrap(T.yaw); delta = my-T.yaw.to_numpy(); assert np.ptp(delta) < 1e-6
    if m is not None: T['yaw'] = T.yaw+delta-np.radians(m)
    rf = rf[rf.ok.eq(True)].sort_values('t', kind='stable').reset_index(drop=True); U = U.sort_values('t'); T = T.dropna().sort_values('t')
    if run in DEV: lo, hi = max(rf.t.iloc[0], T.t.iloc[0])-.5, min(rf.t.iloc[-1], T.t.iloc[-1])
    else: q = SPAN[run]['rf_control_reference_overlap_s']; lo, hi = float(q['start']), float(q['end'])
    return U, rf[rf.t.between(lo, hi)].reset_index(drop=True), T, (lo, hi), float(delta[0])

def gt(T, t): return np.column_stack([np.interp(t, T.t, T[c]) for c in ('x', 'y', 'yaw')])
def to_map(p): return np.column_stack((p[:, 0]+REAR0, p[:, 1]+LAT0, p[:, 2]))

def tap_jac():
    """P2 격자의 탭 평균 기울기 (ds/dx, ds/dy, ds/dyaw). 앵커 기준 상대 좌표라 앵커 좌표 16 mm 차이는 들어오지 않는다. yaw 기울기는 s_tapmean을 푸리에로 미분."""
    z = np.load(D/'P2/runs/grid_l3.npz'); r, ph, ps = z['r_m'], z['phi_deg'], z['psi_deg']; n = len(ps); k = np.fft.fftfreq(n, 1/n); k[n//2] = 0
    sp = np.fft.ifft(1j*k*np.fft.fft(z['s_tapmean'], axis=2), axis=2).real; w = lambda a: np.concatenate((a, a[:, :1]), 1); w2 = lambda a: np.concatenate((a, a[:, :, :1]), 2)
    f = [RegularGridInterpolator((r, np.r_[ph, ph[0]+360], np.r_[ps, ps[0]+360]), w2(w(a))) for a in (z['s_x'], z['s_y'], sp)]
    def J(x, y, yaw):
        dx, dy = x-ANCHOR[0], y-ANCHOR[1]; q = np.column_stack((np.minimum(np.hypot(dx, dy), r[-1]), (np.degrees(np.arctan2(dy, dx))-ph[0]) % 360+ph[0], (np.degrees(yaw)-ps[0]) % 360+ps[0])); return [g(q) for g in f]
    return J

class Obs:
    """편파 콜백 겸 _measured_joseph 감싸개. 편파 갱신마다 R을 정하고 갱신 전후 헤딩 오차를 기록한다. mode: fixed|soft|huber|series|oracle_good|lanes"""
    def __init__(s, model, tk, yaw_gt, n, mode='fixed', tau=None, series=None, jac=None, R=None, plan=None):
        s.h, s.yg, s.mode, s.tau, s.series, s.jac, s.R, s.plan = model, yaw_gt, mode, tau, series, jac, R, plan; s.k = 0; s.pend = False; s.range_dE = np.zeros(n)
        s.rec = {q: np.full((len(tk), n), np.nan, np.float32) for q in ('e0', 'e1', 'P0', 'P1', 'a', 'K', 'nu', 'R', 'nis', 'dz')}; s.yr = None
    def __call__(s, x, y, yaw):
        v, jx, jy, jp = s.h(x, y, yaw); s.pend = True
        if s.jac: jx, jy, jp = s.jac(x, y, yaw)
        return v, jx, jy, jp
    def joseph(s, x, P, h, nu, R, gate):
        if not s.pend: return JOSEPH(x, P, h, nu, R, gate)
        s.pend = False; k = s.k; s.k += 1; a = h[:, 2]; R = np.array(R, float)
        if s.R is not None: R[:] = s.R
        if s.mode == 'soft': R *= np.maximum(1, (s.tau/np.maximum(np.abs(a), 1e-3))**2)
        if s.mode == 'series': R[:] = s.series[k]
        ph = np.einsum('sij,sj->si', P, h); hph = np.einsum('si,si->s', h, ph)
        if s.mode == 'huber':
            u, g = np.abs(nu)/np.sqrt(R), hph/R; o = u/(1+g) > 1.345; R[o] /= 1.345/(u[o]-1.345*g[o])
        if s.mode == 'lanes':   # 가지 j는 이 갱신 직전의 가지 0 상태에서 갱신 하나만 빼고 이어 간다
            for j in s.plan.get(k, ()): x[j], P[j] = x[0], P[0]
        x0, P0 = x.copy(), P.copy(); out = JOSEPH(x, P, h, nu, R, gate); e0, e1 = wrap(x0[:, 2]-s.yg[k]), wrap(x[:, 2]-s.yg[k]); undo = np.zeros(len(x), bool)
        if s.mode == 'oracle_good': undo = e1**2 >= e0**2
        if s.mode == 'lanes': undo[list(s.plan.get(k, ()))] = True
        x[undo], P[undo] = x0[undo], P0[undo]; e1 = np.where(undo, e0, e1)
        Kp = np.where(out[1] & ~undo, ph[:, 2]/(hph+R), 0)
        for q, v in zip(('e0', 'e1', 'P0', 'P1', 'a', 'K', 'nu', 'R', 'nis'), (e0, e1, P0[:, 2, 2], P[:, 2, 2], a, Kp, nu, R, out[0])): s.rec[q][k] = v
        s.rec['dz'][k] = hph
        return out
    @contextlib.contextmanager
    def on(s):
        E._measured_joseph = s.joseph
        try: yield s
        finally: E._measured_joseph = JOSEPH

def model_cb(fw):
    f = fw.with_map_frame((REAR0, LAT0))
    def h(x, y, yaw): v, j = f.predict_and_jacobian(np.column_stack((x, y, yaw)), 'M0'); return v, j[:, 0], j[:, 1], j[:, 2]
    return h

def replay(fw, D_, arm, s=None, policy='P0_Fixed', seeds=SEEDS, rss=None, elev=ELEV, **kw):
    """D_ = load() 결과. 반환 (trace, rec). s를 주면 관측 열을 바꾼다."""
    U, X, T, (lo, hi), _ = D_
    if s is not None: X = X.assign(s=s)
    act = U[U.t.between(lo, hi)]; p0 = gt(T, [act.t.iloc[0]])[0]; ok = np.isfinite(X.s.to_numpy(float)); o = Obs(model_cb(fw), X.t[ok], gt(T, X.t[ok])[:, 2], len(seeds), **kw)
    with o.on(): tr = E.measured_ekf(U, X, t0=lo, t1=hi, anchor=ANCHOR, init_pose=p0, arm=arm, polarization=o, rss0=rss_p1(fw) if rss is None else rss, rrr=RRR, elev_coefficients=elev, policy='N/A' if arm in ('H0', 'H1') else policy, seeds=seeds)
    assert arm in ('H0', 'H1') or o.k == ok.sum() or o.k == len(np.flatnonzero(ok & (X.t.to_numpy() <= tr['t'][-1])))
    return tr, o.rec

def d8_ridge():
    """기존 D8의 ridge 함수만 원문 그대로 가져온다(모듈 import는 다른 저장소 의존성을 끌어온다)."""
    p = Path('artifacts/EKF3_P0_VERIFY_20261013_01a132b7/checkout/research/EKF3_INDEPENDENT_20261013/diagnostics/d8_polarization_quality.py'); t = ast.parse(p.read_text(encoding='utf8'))
    ns = {'np': np}; exec(compile(ast.Module([f for f in t.body if isinstance(f, ast.FunctionDef) and f.name == 'ridge'], []), str(p), 'exec'), ns); return ns['ridge']
