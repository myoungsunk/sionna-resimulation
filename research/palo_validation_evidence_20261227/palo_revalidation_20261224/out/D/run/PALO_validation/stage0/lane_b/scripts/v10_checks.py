"""V10: 작업점 오차식, C_cert 대조, N* 논리, 비용식."""
import argparse, importlib.util, itertools, json, math
from pathlib import Path
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument('--kit', type=Path, required=True); ap.add_argument('--out', type=Path, required=True)
a = ap.parse_args()
spec = importlib.util.spec_from_file_location('certify_area', a.kit/'certify_area.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
rng = np.random.default_rng(20261222); res = {}
R = lambda t: np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])

# 1. |R(psi+e)l - R(psi)l| = 2L sin(|e|/2)
err = 0
for _ in range(20000):
    psi, e = rng.uniform(-math.pi, math.pi, 2); l = rng.normal(size=2)*2
    err = max(err, abs(np.linalg.norm(R(psi+e)@l-R(psi)@l)-2*np.linalg.norm(l)*math.sin(abs(e)/2)))
assert err < 1e-12
e = math.radians(5)
res['L2_5deg_cm'] = dict(chord=400*math.sin(e/2), lateral_Lsin=200*math.sin(e), longitudinal=200*(1-math.cos(e)), arc=200*e, identity_max_err=err)
assert round(res['L2_5deg_cm']['chord'], 1) == 17.4
# 충분조건: 작업점 오차 <= 위치오차 + 방향 기여, 등호 도달
worst = max(np.linalg.norm(.3*np.array([math.cos(t), math.sin(t)])+R(e)@[2, 0]-[2, 0]) for t in np.linspace(0, 2*math.pi, 36001))
res['task_bound_m'] = dict(sum=.3+4*math.sin(e/2), attained=worst); assert abs(worst-res['task_bound_m']['sum']) < 1e-6

# 2. C_cert 독립 구현 vs evaluate (무작위 200건, 미방문·결측 포함)
from scipy.stats import beta
cfg = dict(alpha=.05, p_required=.6, max_position_m=.3, max_heading_deg=5., max_age_s=.5)
mx = 0; seen = set()
for _ in range(200):
    cells = [f'c{i}' for i in range(rng.integers(1, 6))]; area = {c: rng.uniform(.1, 5) for c in cells}
    strata = [(c, str(h)) for c in cells for h in range(rng.integers(1, 4))]
    lays = [f'L{j}' for j in range(rng.integers(1, 4))]
    visited = [s for s in strata if rng.random() < .97] or strata[:1]
    ns = {s: int(rng.integers(8, 40)) for s in visited}
    r = pd.DataFrame([(j, *s, str(b), 3) for j in lays for s in visited for b in range(ns[s])], columns=['layout', 'cell', 'heading', 'block', 'expected_samples'])
    good = rng.random(len(r)) < .97
    o = r.drop(columns='expected_samples').assign(actual_samples=3, all_valid=1, max_position_m=np.where(good, .1, 1.), max_heading_deg=1., max_age_s=.1)
    d = pd.DataFrame([(*s, area[s[0]]) for s in strata], columns=['cell', 'heading', 'area_m2'])
    out = mod.evaluate(d, pd.DataFrame(dict(layout=lays, n_installed=1, k_active=1)), r, o, cfg)[2].set_index('layout')
    K = len(lays)*len(strata)
    for j in lays:
        num = 0
        for c in cells:
            Ls = []
            for s in strata:
                if s[0] != c: continue
                m = (r.layout == j) & (r.cell == c) & (r.heading == s[1]); k, n = int(good[m.values].sum()), int(m.sum())
                Ls.append(beta.ppf(.05/K, k, n-k+1) if k else 0.)
            num += area[c]*(min(Ls) >= .6)
        C = num/sum(area.values()); mx = max(mx, abs(C-out.coverage_lower[j])); seen.add(0 if C == 0 else 1 if abs(C-1) < 1e-12 else .5)
        assert bool(out.all_cells_pass[j]) == (abs(C-1) < 1e-12)
res['C_cert_max_diff'] = mx; assert mx < 1e-12 and seen == {0, .5, 1}

# 3. N*: 휴리스틱 두 상한만으로는 감소가 성립하지 않는 최소 반례 (결정적 집합 덮개)
cover = {1: {1, 2, 3, 4}, 2: {1, 2, 5}, 3: {3, 4, 6}}; U = set(range(1, 7))
def greedy():
    s, left = [], set(U)
    while left: b = max(cover, key=lambda i: len(cover[i] & left)); s.append(b); left -= cover[b]
    return len(s)
exact = next(k for k in range(1, 4) if any(set().union(*(cover[i] for i in c)) == U for c in itertools.combinations(cover, k)))
res['greedy_vs_exact'] = dict(greedy=greedy(), exact=exact); assert (greedy(), exact) == (3, 2)
# 통계적 미입증을 기각으로 읽을 때: 두 방식 모두 참값이 p_req를 넉넉히 넘어도 갈린다
rows = []
for S in (1, 12, 100):
    n = math.ceil(math.log(.05/(2*S))/math.log(.95))   # 두 배치 동시 판정, 무실패만 합격
    for pp, pb in ((.99, .99), (.999, .99)):
        P, B = pp**(n*S), pb**(n*S); rows.append((S, n, pp, pb, P, B, P*(1-B)))
pd.DataFrame(rows, columns=['strata', 'n', 'p_prop', 'p_base', 'P_prop_pass', 'P_base_pass', 'P_prop_only_passes']).to_csv(a.out/'v10_spurious_reduction.csv', index=False)
print(pd.read_csv(a.out/'v10_spurious_reduction.csv').to_string(index=False))
# 하한 확보용: 단측 상한 < 0.95 로 '기각'하려면 필요한 최소 실패 수
rej = {n: next(f for f in range(1, n+1) if (beta.ppf(.95, n-f+1, f) if f < n else 1-.05**(1/n)) < .95) for n in (20, 59, 93, 120)}
res['min_failures_to_reject_one_stratum'] = rej
# 전수 탐색 시 배치 수가 K에 들어가면 필요한 방문 수
res['n_required_100strata'] = {f'{c}C<= {m}': (Lc := sum(math.comb(c, i) for i in range(1, m+1)), math.ceil(math.log(.05/(100*Lc))/math.log(.95))) for c, m in ((10, 3), (20, 3), (20, 4))}
# 주기준(전 구역 합격)은 교집합-합집합 검정이므로 셀 보정 없이도 오합격 <= alpha
S, n = 12, 59
res['IUT_all_pass_false_rate_one_bad_stratum'] = dict(exact_others_perfect=.95**n, n_unadjusted=n, n_bonferroni=math.ceil(math.log(.05/S)/math.log(.95)))
# 절감률: 구간이 있으면 1-UB_prop/LB_base가 하한
for Np, Nb in itertools.product(range(1, 7), repeat=2):
    for ub, lb in itertools.product(range(Np, 7), range(1, Nb+1)): assert 1-Np/Nb >= 1-ub/lb-1e-12

# 4. 비용식: 이중 합산과 손익분기
C = lambda F, N, ca, Nr, ct, cal, op, mt: F+N*ca+Nr*ct+cal+op+mt
survey = 20   # 앵커당 측량비가 c_a와 C_cal 양쪽에 들어가면
b, p = C(100, 4, 100, 5, 10, 50, 0, 0), C(100, 2, 100, 5, 40, 90, 0, 0)
b2, p2 = b+4*survey, p+2*survey
res['cost_example'] = dict(delta_once=b-p, delta_double=b2-p2, distortion=(b2-p2)-(b-p), breakeven_Nr=((4-2)*100+50-90)/(40-10))
assert (b2-p2)-(b-p) == (4-2)*survey and b-p > 0
Nr = 16/3; assert abs(C(100, 4, 100, Nr, 10, 50, 0, 0)-C(100, 2, 100, Nr, 40, 90, 0, 0)) < 1e-9
print(json.dumps(res, indent=1)); (a.out/'v10_checks.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
