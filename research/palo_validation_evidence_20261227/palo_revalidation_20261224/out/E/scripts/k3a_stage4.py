"""K3a: paired_blocks.py를 README 정의만 보고 다시 쓴 판정과 대조."""
import math, numpy as np
from common import *
def ref(rows, c, rng):
    """독립 구현. rng(n, draws) -> 색인 행렬. 반환: (평균, 하한, 상한) 6행, 판정."""
    a = np.array([r[7:] for r in rows], float); x,y,z,w,p,q,u,v,h,k,s,t = a.T
    m = np.c_[z-w, (y-w)-(x-z), np.log(q/p), 100*(k-h), 100*(v-u), t-s]; n = len(m)
    means = m[rng(n, c['draws'])].mean(1); al = 100*c['alpha']/12
    lo, hi = np.percentile(means, [al, 100-al], axis=0); flat = np.ptp(m, axis=0) < 1e-11
    lo[flat] = np.nan; hi[flat] = np.nan                      # README: 변동이 없으면 비우고 미입증 (NaN 비교는 False)
    ni = np.array([math.log(1+c['pos_ni_pct']/100), c['fail_ni_pp'], c['out2_ni_pp'], c['outage_ni_s']]); cap = t.max() <= c['outage_cap_s']
    gain = lo[0] > c['min_gain']; guard = cap and (hi[2:] < ni).all()
    st = ('LOSS_OR_CAP_BREACH' if hi[0] < -c['min_gain'] or (lo[2:] > ni).any() or not cap else
          'JOINT' if gain and guard and hi[3] < -c['fail_improve_pp'] else 'GAIN_WITH_GUARDS' if gain and guard else 'UNRESOLVED')
    return np.c_[m.mean(0), lo, hi], st, bool(lo[1] > c['min_dpol'])
def mt(seed):   # 파이썬 random과 같은 MT19937 초기화(init_by_array)를 numpy로 재현
    R = np.random.RandomState([seed]); return lambda n,d: np.floor(R.random_sample((d,n))*n).astype(int)
def pcg(seed):
    R = np.random.default_rng(seed); return lambda n,d: R.integers(0,n,(d,n))
def table(n, seed=0, gain=1.5, dpol=1.2, pos=.95, out=-1, fail=-12, outage=-1., jit=1.):
    """평균 효과를 지정한 합성 블록. 단위는 도구의 출력 단위(deg, 비, %p, s)."""
    g = np.random.default_rng(seed); e = lambda s: jit*s*g.standard_normal(n); R=[]
    G,D,PP,O,F,T = gain+e(.2), dpol+e(.2), np.log(pos)+e(.02), out+e(.5), fail+e(1.), outage+e(.2)
    for i in range(n):
        h2=5.; h3=h2-G[i]; h10=8.; h1g=D[i]+h3+(h10-h2)
        R.append([f'b{i}','d1',*[100]*5,h10,h1g,h2,h3,.2,.2*math.exp(PP[i]),.5,.5+O[i]/100,.5,.5+F[i]/100,5.,5.+T[i]])
    return R
def check(name, rows, c, want=None, want_dpol=None):
    rc, fl, tab, err = run4(rows, c); assert rc == 0, err
    b, st, dp = ref(rows, c, mt(c['seed'])); T = np.array([[float(r[k]) if r[k] else np.nan for k in ('mean','low','high')] for r in tab])
    same = np.nanmax(abs(T-b)); assert (np.isnan(T) == np.isnan(b)).all() and same < 1e-9, (name, T, b)
    sims = np.array([ref(rows, c, pcg(s))[0][:,1:] for s in range(20)]); sd = np.nan_to_num(sims.std(0, ddof=1)); z = np.nan_to_num(abs(T[:,1:]-sims.mean(0)))/np.maximum(sd, 1e-12)
    z = z[~np.isnan(T[:,1:])].max(); assert z < 6, (name, z)
    assert fl['screen'] == st and fl['dpol_gain'] == dp, (name, fl, st, dp)
    if want: assert st == want, (name, st, want)
    if want_dpol is not None: assert dp == want_dpol, (name, dp)
    print(f'{name:34s} {st:20s} dpol_gain={dp!s:5s} 같은 seed 최대차 {same:.1e}  독립 seed 최대 z {z:.2f}'); return st
n = 20; ids = [f'b{i}' for i in range(n)]; c = cfg4(ids)
check('네 조건 모두 충족', table(n), c, 'JOINT', True)
check('실패율 감소 부족', table(n,fail=-1), c, 'GAIN_WITH_GUARDS', True)
check('편파 기여 없음', table(n,dpol=0), c, 'JOINT', False)
check('gain 손실', table(n,gain=-1.5), c, 'LOSS_OR_CAP_BREACH')
check('위치 악화 30%', table(n,pos=1.3), c, 'LOSS_OR_CAP_BREACH')
check('실패율 +8 %p', table(n,fail=8), c, 'LOSS_OR_CAP_BREACH')
check('2시그마 이탈 +12 %p', table(n,out=12), c, 'LOSS_OR_CAP_BREACH')
check('중단 평균 +3 s', table(n,outage=3), c, 'LOSS_OR_CAP_BREACH')
r = table(n); r[3][-1] = 10.5; check('한 블록만 절대 상한 초과', r, dict(c,outage_ni_s=5), 'LOSS_OR_CAP_BREACH')
r = table(n); r[3][-1] = 10.0; check('절대 상한과 같음(허용)', r, dict(c,outage_ni_s=5), 'JOINT')
check('gain이 최소 효과 부근', table(n,gain=.5), c, 'UNRESOLVED')
check('위치 허용폭 부근', table(n,pos=1.1), c, 'UNRESOLVED')
r = table(n); [x.__setitem__(16,.3) for x in r]; [x.__setitem__(15,.3) for x in r]; check('실패율 변동 없음(붕괴)', r, c, 'UNRESOLVED')
# 손계산: gain=(5-3,5-3.4)=2,1.6 -> 1.8 / dpol=(y-w)-(x-z): (7-3)-(6-5)=3, (7-3.4)-(6.5-5)=2.1 -> 2.55 / ln비: ln2, ln(1/2) -> 0
h = [['b0','d1',*[9]*5,6,7,5,3,.1,.2,.1,.2,.5,.2,2,1],['b1','d1',*[9]*5,6.5,7,5,3.4,.2,.1,.1,.4,.5,.3,2,3]]
rc,fl,tab,_ = run4(h, cfg4(['b0','b1'])); got = [float(t['mean']) for t in tab]
assert np.allclose(got, [1.8,2.55,0,-25,20,0], atol=1e-12); print('손계산 평균 6개 일치', got)
seen = {}                                                   # 무작위 표 60개
g = np.random.default_rng(3)
for s in range(60):
    m = int(g.integers(4,25)); p = dict(gain=g.choice([1.5,.8,-1]), dpol=g.uniform(-1,2), pos=g.choice([.95,1.05,1.15]), out=g.choice([-1,3,7]), fail=g.choice([-12,-5,0,3]), outage=g.choice([-1,.5,1.5]))
    if s % 3 == 0: p.update(pos=.95,out=-1,outage=-1,gain=1.5)
    rows = table(m, 100+s, jit=g.choice([.3,1,3]), **p); cc = cfg4([f'b{i}' for i in range(m)], seed=s, draws=4800)
    rc, fl, tab, e = run4(rows, cc); assert rc == 0, e
    b, st, dp = ref(rows, cc, mt(s)); T = np.array([[float(r[k]) for k in ('mean','low','high')] for r in tab])
    assert abs(T-b).max() < 1e-9 and fl['screen'] == st and fl['dpol_gain'] == dp; seen[st] = seen.get(st,0)+1
assert len(seen) == 4; print('무작위 60표 판정·구간 일치', seen); print('K3a PASS')
