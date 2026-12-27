"""세 주행 x 합성 20벌: 같은 합성 관측에 스테이션 모델(평균, 분산)만 바꿔 넣는다. 결과: out/three_per_set.csv, three_models.csv, three_mismatch.csv"""
import sys, warnings
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from station import *
from concurrent.futures import ProcessPoolExecutor
warnings.filterwarnings('ignore', 'divide by zero'); OUT = Path(__file__).parents[1]/'out'; SPL = dict(Loop=(('B', 'Zigzag'), 3, 5), B=(('Loop', 'Zigzag'), 3, 2), Zigzag=(('Loop', 'B'), 4, 2)); NAMES = ['L', 'L_rf', 'pos95', 'n_s', 'nis_rej', 'dropped', 'accept']
rms = lambda e: float(np.sqrt(np.nanmean(e**2)))

def biasdraw(q, c, route, seed):
    """gen.generate 가 그 벌에 뽑은 포트별 편향(평균과의 차). 같은 난수 순서를 따라간다."""
    g = np.random.default_rng([seed, sum(map(ord, route)), 4]); [gen.series(g, len(q), c['w'], c['tau']) for _ in range(3)]; return c['bias_sd']*g.standard_normal(2)
def configs(c, i, extra):
    """이름 -> (평균 모델, V_s, kappa_s)."""
    Mg, Vg, Kg, ig = calibrate(*synth(c, 'gen', i)); Md = calibrate(*synth(c, 'det'))[0]; Mr = calibrate(*synth(c, 'raw'))[0]; Ms, Vs, Ks, _ = calibrate(*synth(c, 'gen', i, extra))
    return {'C6|C6': (M_C6, VS6, KS6), 'C6|refit': (M_C6, Vg, Kg), 'RTgen|C6': (Mg, VS6, KS6), 'RTgen|refit': (Mg, Vg, Kg), 'RTdet|C6': (Md, VS6, KS6), 'RTraw|C6': (Mr, VS6, KS6), 'RTsame|C6': (Ms, VS6, KS6), 'RTsame|refit': (Ms, Vs, Ks)}, ig
def runs(D, t, s, r, C, tag, base=True, h1=None):
    """행마다 시드 중앙값과, 같은 시드끼리 뺀 뒤 중앙값을 낸 이득(gain = fixed - 정책, gain_H1 = H1 - fixed, 1초 격자)."""
    X = np.c_[t, s, r]; med = lambda v: dict(zip(NAMES, np.median(v, 0))); H = {p: D.run(X, p) for p in ('H0', 'H1')}; L = [dict(**tag, model='-', policy=p, **med(v)) for p, v in H.items()] if base else []
    for n, m in C.items():
        V = {p: D.run(X, p, *m) for p in POL[2:]}; L += [dict(**tag, model=n, policy=p, **med(v), gain=np.median(V['fixed'][:, 0]-v[:, 0]), gain_H1=np.median(H['H1'][:, 0]-v[:, 0])) for p, v in V.items()]
    return L
def job(j):
    route, i = j; z = gen.inputs(route); D = Drive(z['U'], z['Tr'], z['win']); q = gen.slots(route); x, yaw = q.x.values, q.yaw.values; c = gen.fit(*SPL[route]); a, b, tap0, fill = gen.power(route, 0); L = []; E = []
    s0 = np.where(tap0, np.nan, ratio(a, b)); mis = lambda w, s, C: [dict(route=route, set=i, world=w, model=n, rms=rms(s-m[0].hs(x, yaw)), mean=float(np.nanmean(s-m[0].hs(x, yaw)))) for n, m in C.items() if n.endswith('|C6')]
    if i < 0:                                                                                                                    # 실측 기준과 R0
        X = z['X']; C = {'C6|C6': (M_C6, VS6, KS6)}; L += runs(D, X[:, 0], X[:, 1], X[:, 2], C, dict(route=route, set=0, world='real')); E += mis('real', q.s.values, C)
        Mr, Vr, _, _ = calibrate(*synth(c, 'raw'), ks=KS6); C = {'C6|C6': (M_C6, VS6, KS6), 'C6|refit': (M_C6, Vr, KS6), 'RTraw|C6': (Mr, VS6, KS6), 'RTraw|refit': (Mr, Vr, KS6)}; L += runs(D, q.t.values, s0, q.rng.values, C, dict(route=route, set=0, world='R0+realrange')); E += mis('R0', s0, C); return L, E, []
    o = gen.generate(route, 0, i, c); ex = biasdraw(q, c, route, i); C, ig = configs(c, i, ex); t, s, r = o.t.values, o.s.values, o.range_m.values
    f = lambda v: np.array([float(f'{u:.9g}') for u in v]); t, s, r = f(t), f(s), f(r)                                           # Stage 4A 캐시가 저장한 자릿수(%.9g)
    L += runs(D, t, s, r, C, dict(route=route, set=i, world='4A+synrange')); L += runs(D, t, s, q.rng.values, C, dict(route=route, set=i, world='4A+realrange')); E += mis('4A', s, C)
    Mr, Vr, _, _ = calibrate(*synth(c, 'raw'), ks=KS6); C0 = {'C6|C6': (M_C6, VS6, KS6), 'C6|refit': (M_C6, Vr, KS6), 'RTraw|C6': (Mr, VS6, KS6), 'RTraw|refit': (Mr, Vr, KS6)}; L += runs(D, t, s0, r, C0, dict(route=route, set=i, world='R0+synrange'), base=False)
    return L, E, [dict(route=route, set=i, model=n, V0=m[1][0], V1=m[1][1], V2=m[1][2], kappa=m[2], eta_mean=float(np.hypot(m[0].A, m[0].B).mean()), sigma_packet=ig['sigma'], bias_A=ex[0], bias_B=ex[1]) for n, m in C.items()]
if __name__ == '__main__':
    J = [(r, i) for r in SPL for i in range(-1, 20)]
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job, J))
    for k, n in enumerate(('three_per_set', 'three_mismatch', 'three_models')): pd.DataFrame([v for r in R for v in r[k]]).to_csv(OUT/f'{n}.csv', index=False, float_format='%.10g')
