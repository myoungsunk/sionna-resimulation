"""P8b 실행기. C6 필터(ekf.py)를 고치지 않고 모듈 전역(ROOT, CONFIG.routes, Model, COV, GRID)만 바꿔 부른다.
저장소 루트에서 PYTHONPATH=research/pol_heading_causal_20261221/P8/code 로 실행. P8 common(로더, L3 콜백)을 재사용한다."""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.dont_write_bytecode = True
import common as cm
C6 = Path(r'C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work/awpl_c6_release_20261217/research/awpl_c6_range_error_20261217')
sys.path.insert(0, str(C6/'code')); import ekf
P = cm.D/'P8b'; STAGE = P/'stage'; REC = Path('research/awpl_rxlevel_recal_mw_20261213/out')
ORIG = dict(ROOT=ekf.ROOT, GRID=ekf.GRID.copy(), COV=json.loads(json.dumps(ekf.COV)), Model=ekf.Model)
RUNS = cm.RUNS; TEST = cm.TEST
BOX = {'C2': ekf.CONFIG['filter']['routes']['Zigzag']['window_s'][0], 'B': 23848.261}   # C2: C6 정의(첫 꼭짓점). B: 재보정 정의 p01+49.8 s
KS_CURRENT = 7.80   # 원고 변경 기록의 CURRENT κ_s
assert np.allclose(cm.ANCHOR, [ekf.AXd, ekf.AYd], atol=1e-12)

# ---- 보정 산물 ----
def stations(cal):
    """C6 규칙(0.05 m 미만 간격 sweep 평균)으로 26 sweep 계수를 22 station으로 합친다."""
    sw = pd.read_csv(C6/'calibration/sweeps_26.csv', float_precision='round_trip')
    co = pd.read_csv(REC/'station_model_recal.csv', float_precision='round_trip').query('calibration==@cal').set_index('station').loc[sw.station]
    sw[['c0', 'a', 'b']] = co[['c0', 'a', 'b']].to_numpy()
    g = sw.dx.diff().ge(ekf.CONFIG['geometry']['station_merge_gap_m']).cumsum()
    return sw.groupby(g)[['dx', 'dy', 'c0', 'a', 'b', 'r_med']].mean().reset_index(drop=True)
def vs(cal): return pd.read_csv(REC/'zone_table_recal.csv').query("model=='M4' and calibration==@cal").set_index('zone').loc[['near', 'mid', 'far'], 'R_ss'].to_numpy()

PTS = np.array([0, .4, .8-1e-9, .8, 1.4, 2-1e-9, 2., 2.65, 50.])
def knots(v): return np.interp(PTS, ORIG['GRID'], v)
def step(v): return np.asarray(v, float)[np.searchsorted((.8, 2.), PTS, side='right')] if np.ndim(v) else np.full(len(PTS), float(v))

_FW = None
def fw():
    global _FW
    if _FW is None: _FW = cm.forward()
    return _FW

def model_class(obs, rng):
    """obs: profP|profC|L3, rng: C6|P8"""
    st = {'profC': stations('CURRENT')}.get(obs)
    cb = cm.model_cb(fw()) if obs == 'L3' else None
    b0, b1 = cm.ELEV
    class M(ekf.Model):
        def __init__(self, s): super().__init__(s if st is None else st)
        if rng == 'P8':
            def hr(self, x, y):   # run_measured_ffd_ekf.measured_ekf의 거리 예측과 같은 식(b1·ρ/ℓ)
                dx, dy = x-ekf.AXd, y-ekf.AYd; rho = np.hypot(dx, dy); L = np.hypot(rho, ekf.H)
                g = 1/L+b1*(1/((rho+1e-9)*L)-rho/L**3); return L+b0+b1*rho/L, dx*g, dy*g
        if obs == 'L3':
            def hs(self, x, psi):
                # 커널은 hs(St[:,0], St[:,2])로 부른다. 현재 y는 같은 상태 배열의 열 1이다. dh/dy는 커널이 쓰지 않으므로 버린다.
                St = x.base; assert St is not None and St.ndim == 2 and St.shape[1] == 6 and np.shares_memory(x, St) and np.array_equal(St[:, 0], x)
                v, jx, jy, jp = cb(x, St[:, 1], psi); return v, jx, jp
    return M

def variances(svar, rvar):
    """반환 (GRID, COV). AWPL 그대로면 원래 전역을 쓴다(해시 재현)."""
    if svar == 'kVP' and rvar == 'C6': return ORIG['GRID'], json.loads(json.dumps(ORIG['COV']))
    c = json.loads(json.dumps(ORIG['COV']))
    s = {'kVP': 8.76*knots(vs('PRIMARY')), 'kVC': KS_CURRENT*knots(vs('CURRENT')),
         'stepP1': step(cm.rss_p1(fw())), 'stepP1prim': step(np.asarray(fw().validation_floors['M0'])+0.0700539755944018**2)}[svar]
    r = {'C6': ORIG['COV']['kappa_r']*knots(ORIG['COV']['V_r_m2']), 'P8': step(cm.RRR)}[rvar]
    c.update(V_s=s.tolist(), V_r_m2=r.tolist(), kappa_s=1.0, kappa_r=1.0); return PTS, c

# ---- 입력 ----
def s_primary(run, rf):
    if run in ('B', 'C2'):
        d = pd.read_csv(REC/f'rf_txn_{run}_recal.csv', float_precision='round_trip').set_index('txn')
        return rf.txn.map(d.s_PRIMARY.where(d.s_common_valid.astype(str).str.lower().eq('true'))).to_numpy(float)
    d = pd.read_csv(P/f'results/s_recal_{run}.csv', float_precision='round_trip').set_index('txn')
    return rf.txn.map(d.s_PRIMARY).to_numpy(float)

def inputs(run, m, sdata, win):
    """m: 2.3|1.8|0.0|None(원고 참값). sdata: PRIMARY|CURRENT. win: p8|box"""
    if run == 'Loop': return loop_inputs(sdata)
    U, rf, T, (lo, hi), _ = cm.load(run, m)
    s = s_primary(run, rf) if sdata == 'PRIMARY' else rf.s.to_numpy(float)
    r = np.where(rf.pair_leg.eq('A'), rf.range_direct_m.to_numpy(float), np.nan)
    t0 = BOX[run] if (win == 'box' and run in BOX) else lo
    return dict(U=U[['t', 'ds', 'wz']].to_numpy(float), txn=rf.txn.to_numpy(int), X=np.column_stack((rf.t, s, r)), Tr=T[['t', 'x', 'y', 'yaw']].to_numpy(float), win=np.array([t0, hi]))

def loop_inputs(sdata):
    z = dict(np.load(C6/'inputs/Loop.npz'))
    if sdata == 'CURRENT':
        o = pd.read_csv(r'C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work/r30/r30_b_loop3__extract-2/rf_txn_r30_b_loop3_v5.csv', float_precision='round_trip').query('ok==True')
        assert np.array_equal(o.txn.to_numpy(int), z['txn']); z['X'] = z['X'].copy(); z['X'][:, 1] = o.s_CURRENT.to_numpy(float)
    return z

def run(name, run_, m, arm, obs='profP', svar='kVP', rvar='C6', sdata='PRIMARY', win='box', kr=None):
    """C6 ekf.run을 부른다. 반환 dict(t, h[deg], p[cm], seed_rmse, rej, upd)."""
    key = f'{name}__{run_}__{m}__{os.getpid()}'.replace('.', 'p'); z = inputs(run_, m, sdata, win)   # pid: 작업자마다 다른 임시 입력(12-22 충돌 뒤)
    (STAGE/'inputs').mkdir(parents=True, exist_ok=True); np.savez(STAGE/'inputs'/f'{key}.npz', **z)
    cal = STAGE/'calibration/stations_22.csv'
    if not cal.exists(): cal.parent.mkdir(parents=True, exist_ok=True); cal.write_bytes((C6/'calibration/stations_22.csv').read_bytes())
    ekf.ROOT = STAGE; ekf.CONFIG['filter']['routes'][key] = {}
    ekf.GRID, cov = variances(svar, rvar); ekf.COV.clear(); ekf.COV.update(cov)
    ekf.Model = ORIG['Model'] if (obs == 'profP' and rvar == 'C6') else model_class(obs, rvar)
    try: res, tr, ch = ekf.run(key, arm, kr=kr)
    finally:
        ekf.ROOT, ekf.GRID, ekf.Model = ORIG['ROOT'], ORIG['GRID'], ORIG['Model']; ekf.COV.clear(); ekf.COV.update(json.loads(json.dumps(ORIG['COV']))); ekf.CONFIG['filter']['routes'].pop(key)
        (STAGE/'inputs'/f'{key}.npz').unlink()   # 임시 입력(내가 만든 파일)만 지운다
    return dict(t=tr['t'], h=tr['h'], p=tr['p'], seed_rmse=res.head_rmse.to_numpy(), rej=json.dumps(ch['rejected']), upd=json.dumps(ch['updates']), win=z['win'])
