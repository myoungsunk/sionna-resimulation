"""P8b 집계. 저장소 루트에서 PYTHONPATH="…/P8b/code;…/P8/code" python -B …/analyze.py
평가 구간은 AWPL 구간(B·C2 박스 시작, 짧은 주행은 P8 구간)으로 모든 구성을 같게 자른다. 블록 bootstrap은 P8 analyze_main.boot와 같은 방식(30 s, run→블록 2단계)."""
import numpy as np, pandas as pd
import awpl as A
O = A.P/'results'; RUNS = (*A.RUNS, 'Loop'); NB = 4000; W = 30.
rng = np.random.default_rng(20261221)
def tag(m): return 'man' if m is None else str(m)

def get(m, run, arm):
    """반환 (t, h[deg], p[cm]) 또는 None. P8 구성은 P8 runs/main(m 3종) 또는 P8b runs/man/…P8_P1."""
    f = A.P/f'runs/{tag(m)}/{run}__{arm}.npz'
    if arm.startswith('P8_SHUF_') and f.exists(): z = np.load(f); return z['t'], z['h'].astype(float), z['p'].astype(float)
    if arm in ('P8_P1', 'P8_SEP', 'P8_B0', 'P8_B1'):
        a = arm[3:]
        if m is None:
            f = A.P/f'runs/man/{run}__P8_{a}.npz'
            if not f.exists(): return None
            z = np.load(f); return z['t'], z['h'].astype(float), z['p'].astype(float)
        f = A.cm.D/f'P8/runs/main/{m}/{run}__{a}.npz'
        if not f.exists(): return None
        z = np.load(f); return z['t'], z['head'].astype(float), z['xy'].astype(float)
    f = A.P/f'runs/{tag(m)}/{run}__{arm}.npz'
    if not f.exists():
        alias = {'Fd': 'Fc', 'Rd': 'Re'}.get(arm)
        if alias is None: return None
        f = A.P/f'runs/{tag(m)}/{run}__{alias}.npz'
        if not f.exists(): return None
    z = np.load(f); return z['t'], z['h'].astype(float), z['p'].astype(float)

def window(m, run):
    z = np.load(A.P/f'runs/{tag(m)}/{run}__AWPL.npz'); return z['win']

def cut(m, run, arm):
    g = get(m, run, arm)
    if g is None: return None
    t0, t1 = window(m, run); k = (g[0] >= t0-1e-9) & (g[0] <= t1+1e-9); return g[0][k], g[1][k], g[2][k]

_X = {}
def dxat(m, run, t):
    if (m, run) not in _X:
        if run == 'Loop': z = np.load(A.C6/'inputs/Loop.npz'); _X[m, run] = (z['Tr'][:, 0], z['Tr'][:, 1])
        else: T = A.cm.load(run, m)[2]; _X[m, run] = (T.t.to_numpy(), T.x.to_numpy())
    tt, xx = _X[m, run]; return np.interp(t, tt, xx)-A.ekf.AXd
def met(h, p, k=None):
    if k is not None: h, p = h[k], p[k]
    sr = np.sqrt((h**2).mean(0)); return dict(rmse=np.sqrt((h**2).mean()), rmse_seed_median=np.median(sr), pos_rmse_seed_median_cm=np.median(np.sqrt((p**2).mean(0))), n=len(h))

def pair(m, run, a, c):
    x, y = cut(m, run, a), cut(m, run, c)
    if x is None or y is None: return None
    kx = np.isin(np.round(x[0], 6), np.round(y[0], 6)); ky = np.isin(np.round(y[0], 6), np.round(x[0], 6))
    assert kx.sum() == ky.sum() and kx.sum() > 0.9*min(len(x[0]), len(y[0])), (m, run, a, c, kx.sum(), len(x[0]), len(y[0]))
    t = x[0][kx]; return t-t[0], (x[1][kx]**2).mean(1), (y[1][ky]**2).mean(1)

def boot(m, a, c, runs):
    """ΔRMSE(a−c): 주행별 점추정·구간, 평균과 2단계 구간."""
    q = []
    for r in runs:
        pr = pair(m, r, a, c)
        if pr is None: return None
        t, ea, ec = pr; b = (t//W).astype(int); q.append((np.bincount(b, ea), np.bincount(b, ec), np.bincount(b)))
    f = lambda i, j: np.sqrt(q[i][0][j].sum(-1)/q[i][2][j].sum(-1))-np.sqrt(q[i][1][j].sum(-1)/q[i][2][j].sum(-1))
    pt = [f(i, np.arange(len(q[i][2]))) for i in range(len(q))]
    B = [f(i, rng.integers(0, len(q[i][2]), (NB, len(q[i][2])))) for i in range(len(q))]
    ix = rng.integers(0, len(q), (NB, len(q))); g = np.zeros(NB)
    for s in range(len(q)):
        B2 = [f(i, rng.integers(0, len(q[i][2]), (NB, len(q[i][2])))) for i in range(len(q))]; g += np.array(B2)[ix[:, s], np.arange(NB)]
    return pt, [np.quantile(b, [.025, .975]) for b in B], float(np.mean(pt)), np.quantile(g/len(q), [.025, .975])

# 1) 일반화 표
ARMS = {'DR': 'AWPL_H0', 'DR+range(kr7.16)': 'AWPL_H1', 'DR+range(kr1)': 'AWPL_H1_kr1', 'AWPL': 'AWPL', 'P8_B0': 'P8_B0', 'P8_B1': 'P8_B1', 'P8_P1': 'P8_P1', 'P8_SEP': 'P8_SEP'}
T = []
for m in (2.3, 1.8, 0.0, None):
    for r in RUNS:
        if r == 'Loop' and m is not None: continue
        if not (A.P/f'runs/{tag(m)}/{r}__AWPL.npz').exists(): continue
        for lab, a in ARMS.items():
            g = cut(m, r, a)
            if g is None: continue
            row = dict(m=tag(m), run=r, arm=lab, eval_t0=window(m, r)[0], eval_t1=window(m, r)[1], **met(g[1], g[2]))
            k = np.abs(dxat(m, r, g[0])) <= 2.5; row |= {f'in2p5_{a_}': v for a_, v in met(g[1], g[2], k).items()} if k.any() else {}
            if a.startswith('P8_'):
                full = get(m, r, a); row |= {f'own_window_{k}': v for k, v in met(full[1], full[2]).items()}
            T.append(row)
T = pd.DataFrame(T); T.to_csv(O/'table_main.csv', index=False)

# 2) 판정과 쌍 비교
J = []
for m in (2.3, 1.8, 0.0, None):
    for a, c in (('AWPL', 'AWPL_H0'), ('AWPL', 'P8_P1'), ('AWPL', 'P8_SEP'), ('P8_P1', 'AWPL_H0'), ('AWPL_H1', 'AWPL_H0'), ('AWPL_H1_kr1', 'AWPL_H0'), ('AWPL', 'AWPL_H1'), ('AWPL', 'AWPL_H1_kr1'),
                 ('P8_P1', 'P8_SHUF_full'), ('P8_P1', 'P8_SHUF_xbin'), ('P8_SHUF_xbin', 'P8_SHUF_full'), ('P8_P1', 'P8_SHUF_abin'), ('P8_SHUF_abin', 'P8_SHUF_full')):
        if 'SHUF' in a+c and m != 2.3: continue
        for grp, runs in (('test6', A.TEST), ('all8', A.RUNS), ('B', ('B',)), ('C2', ('C2',)), ('Loop', ('Loop',))):
            if grp == 'all8' and 'SHUF' not in a+c and a != 'AWPL': continue
            if grp == 'Loop' and (m is not None or c.startswith('P8')): continue
            b = boot(m, a, c, runs)
            if b is None: continue
            pt, ci, mean, gci = b
            for r, p_, ci_ in zip(runs, pt, ci):
                J.append(dict(m=tag(m), a=a, c=c, group=grp, run=r, d_rmse=p_, lo=ci_[0], hi=ci_[1], verdict='좋아짐' if ci_[1] < 0 else ('나빠짐' if ci_[0] > 0 else '불확정')))
            if len(runs) > 1: J.append(dict(m=tag(m), a=a, c=c, group=grp, run='MEAN', d_rmse=mean, lo=gci[0], hi=gci[1], verdict='좋아짐' if gci[1] < 0 else ('나빠짐' if gci[0] > 0 else '불확정')))
J = pd.DataFrame(J); J.to_csv(O/'judgement.csv', index=False)
main = J[(J.m == '2.3') & (J.a == 'AWPL') & (J.c == 'AWPL_H0') & (J.group == 'test6')]
n_up = int((main[main.run != 'MEAN'].verdict == '좋아짐').sum()); mrow = main[main.run == 'MEAN'].iloc[0]
verdict = '일반화됨' if (n_up >= 4 and mrow.hi < 0) else ('일반화되지 않음' if n_up <= 3 and not (mrow.hi < 0) else '부분')
pd.DataFrame([dict(rule='m=2.3, pooled RMSE, AWPL-DR, test6', n_improved=n_up, n_runs=6, mean_d=mrow.d_rmse, mean_lo=mrow.lo, mean_hi=mrow.hi, verdict=verdict)]).to_csv(O/'verdict.csv', index=False)
print(main.round(3).to_string()); print('판정', n_up, '/6', verdict)

# 3) 사다리 (평가 구간 고정)
FW = [('kernel', 'P8_P1', 'R1'), ('a_profile', 'R1', 'Fa'), ('b_variance', 'Fa', 'Fb'), ('c_range', 'Fb', 'Fc'), ('d_window', 'Fc', 'Fd'), ('e_power', 'Fd', 'AWPL')]
BW = [('e_power', 'R1', 'Re'), ('d_window', 'Re', 'Rd'), ('c_range', 'Rd', 'Rc'), ('b_variance', 'Rc', 'Rb'), ('a_profile', 'Rb', 'AWPL')]
L = []
for m in (2.3, None):
    for r in RUNS:
        if r == 'Loop' and m is not None: continue
        rm = {}
        for a in ('P8_P1', 'R1', 'Fa', 'Fb', 'Fc', 'Fd', 'Re', 'Rd', 'Rc', 'Rb', 'AWPL', 'AWPL_H0'):
            g = cut(m, r, a) if not (r == 'Loop' and a in ('Fd', 'Rd')) else None
            if r == 'Loop' and a == 'Fd': g = cut(m, r, 'Fc')
            if r == 'Loop' and a == 'Rd': g = cut(m, r, 'Re')
            rm[a] = np.sqrt((g[1]**2).mean()) if g is not None else np.nan
        for order, steps in (('forward', FW), ('reverse', BW)):
            for k, (step, a, b) in enumerate(steps):
                L.append(dict(m=tag(m), run=r, order=order, k=k, step=step, frm=a, to=b, rmse_from=rm[a], rmse_to=rm[b], delta=rm[b]-rm[a]))
L = pd.DataFrame(L); L.to_csv(O/'ladder.csv', index=False)
P = L.pivot_table(index=['m', 'run'], columns=['order', 'step'], values='delta'); P.to_csv(O/'ladder_wide.csv')
print(P.round(2).to_string())

# 4) δ 요약: 식별 가능 구간(헤딩 범위 ≥ 45°)에서 주행 δ와 정지 예측 −Δ의 대응
D = pd.read_csv(O/'delta_by_position.csv'); d = D[(D.identifiable == True)]
S = []
for (sd, mod), g in d.groupby(['s', 'model']):
    ex = np.interp(g.dx_lo+.25, *[pd.read_csv(O/'static_alignment.csv').sort_values('dx')[c] for c in ('dx', 'dpsi0_CUR_L3' if sd == 'CURRENT' else 'dpsi0_PRIM_L3')])*-1
    S.append(dict(s=sd, model=mod, n_bins=len(g), corr_with_static=np.corrcoef(g.delta_deg, ex)[0, 1], sign_agree=np.mean(np.sign(g.delta_deg) == np.sign(ex)), median_abs_delta=np.median(np.abs(g.delta_deg)), median_abs_expected=np.median(np.abs(ex))))
pd.DataFrame(S).to_csv(O/'delta_vs_static_summary.csv', index=False); print(pd.DataFrame(S).round(3).to_string())
# 5) 직선형 후보 표
C = pd.read_csv(O/'profile_path_coverage.csv').set_index('run'); Rr = pd.read_csv(O/'profile_residuals.csv'); Rr = Rr[(Rr.m.astype(str) == '2.3') & (Rr.zone == 'all')]
Dw = D[D.dx_lo.isna()].set_index(['run', 's', 'model'])
K = []
for r in A.RUNS:
    j = J[(J.m == '2.3') & (J.a == 'AWPL') & (J.c == 'AWPL_H0') & (J.run == r)]
    pq = Rr[(Rr.run == r) & (Rr.model == 'profile_PRIMARY')].iloc[0]; lq = Rr[(Rr.run == r) & (Rr.model == 'L3') & (Rr.s == 'CURRENT')].iloc[0]
    K.append(dict(run=r, d_awpl_dr=j.d_rmse.iloc[0] if len(j) else np.nan, frac_dy_ge035=C.loc[r, 'frac_dy_ge035'], absdy_p50=C.loc[r, 'absdy_p50'], frac_outside_grid=1-C.loc[r, 'frac_dx_in_grid'],
                  prof_res_rms=pq.rms, prof_res_lag1=pq.lag1, L3_res_rms=lq.rms, L3_res_lag1=lq.lag1, prof_delta_deg=Dw.loc[(r, 'PRIMARY', 'profile'), 'delta_deg'], L3_delta_deg=Dw.loc[(r, 'CURRENT', 'L3'), 'delta_deg'],
                  path_mean_abs_static_dpsi0=Dw.loc[(r, 'CURRENT', 'L3'), 'path_mean_abs_static_dpsi0']))
K = pd.DataFrame(K); K.to_csv(O/'straight_run_candidates.csv', index=False); print(K.round(3).to_string())
