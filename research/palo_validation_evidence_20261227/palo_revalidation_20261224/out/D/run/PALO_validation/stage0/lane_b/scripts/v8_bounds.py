"""V8: 독립 하한 대조, 표본 수 공식, 포함확률, 본페로니. 인자: --kit <키트 폴더> --out <폴더>"""
import argparse, importlib.util, json, math
from decimal import Decimal, getcontext
from pathlib import Path
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument('--kit', type=Path, required=True); ap.add_argument('--out', type=Path, required=True)
a = ap.parse_args()
spec = importlib.util.spec_from_file_location('certify_area', a.kit/'certify_area.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
getcontext().prec = 60
CFG = dict(p_required=.95, max_position_m=.3, max_heading_deg=5., max_age_s=.5)
res, fails = {}, []
def check(name, ok, **kw):
    res[name] = dict(ok=bool(ok), **kw); print(('OK   ' if ok else 'FAIL ')+name, kw)
    if not ok: fails.append(name)

def upper_tail(n, k, p):
    """P(X>=k), 60자리 십진수, 이항항 직접 누적 (scipy 미사용)."""
    q = 1-p; t = q**n; low = Decimal(0)
    for i in range(k):
        low += t; t = t*(n-i)/(i+1)*p/q
    return 1-low
def cp_lower(n, k, alpha):
    if k == 0: return 0.
    lo, hi, al = Decimal(0), Decimal(1), Decimal(alpha)
    for _ in range(60):
        m = (lo+hi)/2
        if upper_tail(n, k, m) < al: lo = m
        else: hi = m
    return float((lo+hi)/2)

def frames(nk):
    """strata별 (n,k)를 갖는 한 배치의 evaluate 입력."""
    dom = pd.DataFrame(dict(cell=[f'c{i}' for i in range(len(nk))], heading='0', area_m2=1.))
    lay = pd.DataFrame(dict(layout=['L'], n_installed=[1], k_active=[1]))
    r = pd.concat([pd.DataFrame(dict(layout='L', cell=f'c{i}', heading='0', block=[str(b) for b in range(n)], expected_samples=1, pos=np.where(np.arange(n) < k, .1, 9.))) for i, (n, k) in enumerate(nk)], ignore_index=True)
    o = r.drop(columns=['expected_samples', 'pos']).assign(actual_samples=1, all_valid=1, max_position_m=r.pos, max_heading_deg=1., max_age_s=.1)
    return dom, lay, r.drop(columns='pos'), o

# 1. 독립 하한 대조 (evaluate의 실제 출력과)
nk = sorted({(n, k) for n in (1, 2, 5, 20, 58, 59, 60, 93, 120, 300, 1000) for k in (0, 1, n//2, n-2, n-1, n) if 0 <= k <= n})
rows = []
for alpha in (.5, .05, .01):
    g = mod.evaluate(*frames(nk), dict(CFG, alpha=alpha))[0].set_index('cell')
    for i, (n, k) in enumerate(nk):
        rows.append((alpha, len(nk), n, k, g.lower[f'c{i}'], cp_lower(n, k, alpha/len(nk))))
for n, k in ((58, 58), (59, 59), (120, 119), (93, 92)):   # K=1
    rows.append((.05, 1, n, k, mod.evaluate(*frames([(n, k)]), dict(CFG, alpha=.05))[0].lower[0], cp_lower(n, k, .05)))
t = pd.DataFrame(rows, columns=['alpha', 'K', 'n', 'k', 'kit_lower', 'independent_lower']); t['absdiff'] = (t.kit_lower-t.independent_lower).abs()
t.to_csv(a.out/'v8_bound_compare.csv', index=False)
check('bound_vs_independent_1e-10', t.absdiff.max() <= 1e-10, cases=len(t), max_absdiff=float(t.absdiff.max()))

# 2. 닫힌 식과 n=59
z = t[t.k == t.n]
check('k=n equals (alpha/K)^(1/n)', ((z.alpha/z.K)**(1/z.n)-z.independent_lower).abs().max() < 1e-10)
check('n59', .05**(1/58) < .95 <= .05**(1/59), n58=.05**(1/58), n59=.05**(1/59))

# 3. ceil(log(alpha/K)/log p) = kit 하한식으로 센 최소 무실패 n
from scipy.stats import beta
bad, need = [], []
for p in (.9, .95, .99):
    for al in (.05, .01):
        for K in (1, 2, 6, 12, 100, 1600, 12800, 10**6):
            f = math.ceil(math.log(al/K)/math.log(p)); n = 1
            while beta.ppf(al/K, n, 1) < p: n += 1
            need.append((p, al, K, f, n))
            if n != f: bad.append(need[-1])
pd.DataFrame(need, columns=['p', 'alpha', 'K', 'formula_n', 'search_n']).to_csv(a.out/'v8_required_n.csv', index=False)
check('required_n_formula', not bad, cases=len(need), mismatches=bad, p95_a05={K: f for p, al, K, f, n in need if p == .95 and al == .05})

# 4. 포함확률: 전수 합(정확)과 몬테카를로
SEED, REPS = 20261222, 200_000
rng = np.random.default_rng(SEED); cov = []
for n in (1, 20, 59, 93, 120, 300):
    L = np.array([cp_lower(n, k, .05) for k in range(n+1)])
    assert abs(L[1:]-beta.ppf(.05, np.arange(1, n+1), n-np.arange(1, n+1)+1)).max() < 1e-10
    for p in (.5, .8, .9, .95, .97, .99, .999):
        pm = np.array([math.exp(math.lgamma(n+1)-math.lgamma(k+1)-math.lgamma(n-k+1)+k*math.log(p)+(n-k)*math.log1p(-p)) for k in range(n+1)])
        cov.append((n, p, pm[L <= p].sum(), (L[rng.binomial(n, p, REPS)] <= p).mean()))
c = pd.DataFrame(cov, columns=['n', 'p', 'exact_coverage', 'mc_coverage']); c.to_csv(a.out/'v8_coverage.csv', index=False)
se = math.sqrt(.05*.95/REPS)
check('coverage_exact>=0.95', c.exact_coverage.min() >= .95-1e-12, min_exact=float(c.exact_coverage.min()))
check('coverage_mc>=0.95 (-3SE)', c.mc_coverage.min() >= .95-3*se, seed=SEED, reps=REPS, min_mc=float(c.mc_coverage.min()), se=se, max_mc_minus_exact=float((c.mc_coverage-c.exact_coverage).abs().max()))

# 5. 본페로니: 모든 항목이 p_req 경계(최악 귀무)일 때 하나라도 합격할 확률
fw = []
for K in (1, 6, 12, 60, 400):
    n0 = math.ceil(math.log(.05/K)/math.log(.95))
    for n in (n0, n0+1, 2*n0, 400):
        L = np.r_[0, beta.ppf(.05/K, np.arange(1, n+1), n-np.arange(1, n+1)+1)]
        hit = (L >= .95)
        dep = hit[rng.binomial(n, .95, REPS)].mean()            # 완전 종속(모든 항목 동일 결과)
        ind = np.mean(np.concatenate([hit[rng.binomial(n, .95, (2000, K))].any(1) for _ in range(20)]))
        fw.append((K, n, ind, dep))
f = pd.DataFrame(fw, columns=['K', 'n', 'fwer_independent', 'fwer_fully_dependent']); f.to_csv(a.out/'v8_fwer.csv', index=False)
check('fwer<=0.05 (+3SE)', f.iloc[:, 2:].max().max() <= .05+3*math.sqrt(.05*.95/40000), seed=SEED, reps_ind=40000, reps_dep=REPS, max_ind=float(f.fwer_independent.max()), max_dep=float(f.fwer_fully_dependent.max()))

# 6. 같은 것을 evaluate() 자체로 (K=6, n=94)
R = 2000; hits = 0; fr = frames([(94, 94)]*6)
for _ in range(R):
    o = fr[3].assign(max_position_m=np.where(rng.random(len(fr[3])) < .95, .1, 9.))
    hits += mod.evaluate(*fr[:3], o, dict(CFG, alpha=.05))[0].certified.any()
exact = 1-(1-.95**94)**6
check('fwer_via_evaluate', hits/R <= .05+3*math.sqrt(.05*.95/R), reps=R, rate=hits/R, theory=exact)

# 7. 전제 위반/운용: 코드가 막지 못하는 상황의 크기
dep = .95**math.ceil(59/5)
sep = {m: 1-(1-.95**59)**m for m in (1, 2, 5, 10, 20)}   # 배치마다 폴더를 나눠 K=1로 따로 판정
def peek(looks=(59, 93, 124, 153, 181, 208, 234, 260, 286, 311), R=100_000):   # 0,1,2..회 실패까지 허용하는 n마다 재판정
    x = np.cumsum(rng.random((R, max(looks))) < .95, axis=1); h = np.zeros(R, bool)
    for n in looks:
        k = x[:, n-1]; h |= beta.ppf(.05, np.maximum(k, 1), n-k+1) >= .95
    return h.mean()
peek_rate = float(np.mean([peek(R=20_000) for _ in range(5)]))
print('INFO dependence: 59 visits = 12 clusters of ~5 -> false pass', dep)
print('INFO separate folders, single-stratum, any false pass by #layouts', sep)
print('INFO optional stopping with 10 looks, single stratum', peek_rate)
power = pd.DataFrame([(S, p, n := math.ceil(math.log(.05/S)/math.log(.95)), p**(n*S)) for S in (1, 12, 100, 1600) for p in (.99, .999, .9999)], columns=['strata', 'true_p', 'min_n', 'P_all_pass'])
power.to_csv(a.out/'v8_power_at_min_n.csv', index=False); print(power.to_string(index=False))
res['info'] = dict(cluster5_false_pass=dep, separate_folder_fwer=sep, optional_stopping_10_looks=peek_rate)
(a.out/'v8_bounds.json').write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding='utf-8')
raise SystemExit(1 if fails else 0)
