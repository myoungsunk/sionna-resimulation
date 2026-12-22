"""P5 2단계: 오차 사슬, 형태 분해, 가설 H1~H4. 저장소 루트에서: python -B analysis.py <결과폴더> (poses.csv, l3_curves.csv가 있는 곳)
R=기준 곡선, T=대상 곡선. s = b + eta cos2(psi-psi0) + u. 통계 단위는 물리 블록 22개, 반복 sweep은 블록 안에서 평균한다."""
import itertools, math, sys
from pathlib import Path
import numpy as np, pandas as pd
out = Path(sys.argv[1]); d = pd.read_csv(out/'poses.csv', float_precision='round_trip'); TH = pd.read_csv(out/'threshold_trainval.csv'); A_LIN, A_HIGH = TH.a_rel_min[TH.chosen].item(), .70; NB = 4000; rng = np.random.default_rng(20261221)
COMP = ('b', 'eta', 'psi0', 'u'); STAGE = {'L4_L5': ('s_L4', 's_L5'), 'L5_L6': ('s_L5', 's_L6'), 'L3_L6': ('s_L3', 's_L6'), 'L5_L6dB': ('s_L5', 's_L6_dB'), 'L3_L6dB': ('s_L3', 's_L6_dB')}
w90 = lambda x: (np.asarray(x)+90) % 180-90
def fit(psi, S):
    p = 2*np.radians(psi); X = np.c_[np.ones_like(p), np.cos(p), np.sin(p)]; c = np.linalg.lstsq(X, S, rcond=None)[0]; return c, S-X@c
def par(c): return c[0], np.hypot(c[1], c[2]), np.degrees(np.arctan2(c[2], c[1]))/2
def sse(psi, pR, pT, uR, uT, keep):
    """keep에 든 성분만 대상 값으로 두고 나머지는 기준 값으로 되돌린 곡선과 기준 곡선의 제곱평균 차이."""
    g = lambda k: pT[k] if COMP[k] in keep else pR[k]; f = lambda b, e, p: b+e*np.cos(2*np.radians(psi-p))
    return np.mean((f(g(0), g(1), g(2))+(uT if 'u' in keep else uR)-f(*pR)-uR)**2)
def shap(psi, *a):
    v = {k: sse(psi, *a, k) for n in range(5) for k in itertools.combinations(COMP, n)}; full = v[COMP]; o = {}
    for c in COMP:
        rest = [x for x in COMP if x != c]
        o['drop_'+c] = full-v[tuple(x for x in COMP if x != c)]; o['only_'+c] = v[(c,)]
        o['shap_'+c] = sum(math.factorial(n)*math.factorial(3-n)/24*(v[tuple(x for x in COMP if x in k or x == c)]-v[k]) for n in range(4) for k in itertools.combinations(rest, n))
    assert abs(sum(o['shap_'+c] for c in COMP)-full) < 1e-12; return full, o
_p = np.arange(0, 360, 10.); _r = .9*np.cos(2*np.radians(_p)); _t = .1+.9*np.cos(2*np.radians(_p-8)); _c, _u = fit(_p, np.c_[_r, _t]); _f, _o = shap(_p, par(_c[:, 0]), par(_c[:, 1]), _u[:, 0], _u[:, 1])
assert abs(par(_c[:, 1])[2]-8) < 1e-9 and abs(_o['shap_b']-.01) < 1e-9 and abs(_o['shap_psi0']-(.9**2*2*np.sin(np.radians(8))**2)) < 1e-9 and abs(_o['shap_u']) < 1e-12

bnd = pd.read_csv('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/data/station_fits.csv').pivot(index='station', columns='source', values='rho_at_bound'); rows = []
for st, z in d.sort_values('psi_deg').groupby('station'):
    psi = z.psi_deg.to_numpy(); n = len(z)
    for sg, (r, t) in STAGE.items():
        S = z[[r, t]].to_numpy(); c, u = fit(psi, S); pR, pT = par(c[:, 0]), par(c[:, 1]); full, o = shap(psi, pR, pT, u[:, 0], u[:, 1]); assert abs(full-np.mean((S[:, 1]-S[:, 0])**2)) < 1e-12
        # psi 순서의 원형 블록(4점, 약 40도) 잔차 부트스트랩: 두 곡선의 잔차를 짝지어 다시 뽑아 공동으로 재적합
        F = S-u; q = []
        for _ in range(1000):
            i = ((rng.integers(0, n, n//4+1)[:, None]+np.arange(4)).ravel()[:n]) % n; cb = fit(psi, F+u[i])[0]; a, b = par(cb[:, 0]), par(cb[:, 1]); q.append((b[0]-a[0], b[1]-a[1], w90(b[2]-a[2]-(pT[2]-pR[2])), b[1]))
        lo, hi = np.quantile(q, [.025, .975], axis=0); dp = float(w90(pT[2]-pR[2])); sd = z.sd_dB if t.endswith('dB') else z.sd; nv = np.mean(sd**2/z.n_txn) if 'L6' in t else 0.
        du = u[:, 1]-u[:, 0]; p = np.radians(psi); H = {}
        for k in (1, 3, 4, 6): X = np.c_[np.cos(k*p), np.sin(k*p)]; H[f'du_h{k}_share'] = np.var(X@np.linalg.lstsq(X, du, rcond=None)[0])/max(np.var(du), 1e-15)
        rows.append(dict(station=st, block=z.physical_block.iloc[0], split=z.split.iloc[0], zone=z.zone.iloc[0], fp_squeeze=z.fp_squeeze.iloc[0], dx_m=z.dx_m.iloc[0], r_m=z.r_m.iloc[0], n=n, stage=sg, mse=full, rmse=np.sqrt(full), bias=np.mean(S[:, 1]-S[:, 0]),
            b_R=pR[0], eta_R=pR[1], psi0_R=pR[2], b_T=pT[0], eta_T=pT[1], psi0_T=pT[2], db=pT[0]-pR[0], deta=pT[1]-pR[1], dpsi0=dp, u_R_rms=np.sqrt(np.mean(u[:, 0]**2)), u_T_rms=np.sqrt(np.mean(u[:, 1]**2)), du_rms=np.sqrt(np.mean(du**2)),
            db_lo=lo[0], db_hi=hi[0], deta_lo=lo[1], deta_hi=hi[1], dpsi0_lo=dp+lo[2], dpsi0_hi=dp+hi[2], psi0_unstable=int((hi[2]-lo[2])/2 > 5 or min(pT[1], lo[3]) < .2), txn_sd_med=np.median(sd) if 'L6' in t else np.nan, noise_mse=nv,
            rho_bound_L6dB=int(bnd.meas[st]), rho_bound_L5=int(bnd.sim[st]), **o, **H))
F = pd.DataFrame(rows).sort_values(['stage', 'dx_m']); F.to_csv(out/'decomposition.csv', index=False)
num = F.select_dtypes('number').columns; BL = F.groupby(['stage', 'block', 'split', 'zone', 'fp_squeeze'])[[c for c in num]].mean().reset_index()   # 블록 평균(반복 sweep 묶음)
def boot(num, den=None, f=lambda q: q):
    """행이 물리 블록. 블록을 다시 뽑은 mean(num)/mean(den)의 95% 구간."""
    num = np.asarray(num); den = np.ones(len(num)) if den is None else np.asarray(den); i = rng.integers(0, len(num), (NB, len(num))); return f(num.mean()/den.mean()), *np.quantile(f(num[i].mean(1)/den[i].mean(1)), [.025, .975])
SUB = {'all': lambda x: x, 'train+val': lambda x: x[x.split != 'test'], 'test': lambda x: x[x.split == 'test'], 'Near': lambda x: x[x.zone == 'Near'], 'Mid': lambda x: x[x.zone == 'Mid'], 'Far': lambda x: x[x.zone == 'Far'], 'squeeze': lambda x: x[x.fp_squeeze], 'no_squeeze': lambda x: x[~x.fp_squeeze], 'Mid_squeeze': lambda x: x[x.fp_squeeze & (x.zone == 'Mid')], 'Mid_no_squeeze': lambda x: x[~x.fp_squeeze & (x.zone == 'Mid')]}
C, E = [], []; SUBC = SUB | {'psi0_stable': lambda x: x[x.psi0_unstable == 0], 'no_rho_bound': lambda x: x[(x.rho_bound_L6dB == 0) & (x.rho_bound_L5 == 0)]}
for sg, sn in itertools.product(STAGE, SUBC):
    x = SUBC[sn](BL[BL.stage == sg]); v, lo, hi = boot(x.mse, f=np.sqrt); C.append(dict(stage=sg, subset=sn, blocks=len(x), measure='rmse', value=v, lo=lo, hi=hi))
    v = np.sqrt(x.noise_mse.mean()); C.append(dict(stage=sg, subset=sn, blocks=len(x), measure='noise_rms_of_pose_mean', value=v)); C.append(dict(stage=sg, subset=sn, blocks=len(x), measure='abs_dpsi0_median', value=x.dpsi0.abs().median()))
    for kind, c in itertools.product(('drop', 'only', 'shap'), COMP): v, lo, hi = boot(x[f'{kind}_{c}'], x.mse); C.append(dict(stage=sg, subset=sn, blocks=len(x), measure=f'{kind}_{c}', value=v, lo=lo, hi=hi))
C = pd.DataFrame(C); C.to_csv(out/'contribution.csv', index=False)

# 등가 헤딩 오차. 선형값은 a_rel >= A_LIN(poses.py가 Train+Val에서 고른 값)에서만 쓴다
d['band'] = np.where(d.a_rel < A_LIN, 'low', np.where(d.a_rel < A_HIGH, 'mid', 'high')); d['eps_lin_ok'] = d.eps_lin_L6.where(d.a_rel >= A_LIN)
def bs(x, col, f):
    """pose 값을 물리 블록째로 다시 뽑은 f의 95% 구간."""
    v = x[col].to_numpy(); g = list(x.groupby('physical_block').indices.values()); q = [f(v[np.concatenate([g[i] for i in rng.integers(0, len(g), len(g))])]) for _ in range(1000)]; return f(v), *np.nanquantile(q, [.025, .975])
d['abs_exact'] = d.eps_exact_L6.abs(); d['abs_exact_dB'] = d.eps_exact_L6_dB.abs(); d['abs_exact_L5'] = d.eps_exact_L5.abs(); d['abs_lin'] = d.eps_lin_ok.abs()
for sn, bd in itertools.product(SUB, ('all', 'low', 'mid', 'high')):
    x = SUB[sn](d); x = x[x.band == bd] if bd != 'all' else x
    if x.physical_block.nunique() < 3: continue
    row = dict(subset=sn, band=bd, n=len(x), blocks=x.physical_block.nunique(), no_root_frac=(x.n_root_L6 == 0).mean())
    for nm, c, f in (('abs_exact_med', 'abs_exact', np.median), ('frac_gt5', 'abs_exact', lambda v: np.mean(v > 5)), ('spread_own_med', 'spread_own', np.median), ('spread_const_med', 'spread_const', np.median)): row[nm], row[nm+'_lo'], row[nm+'_hi'] = bs(x, c, f)
    for nm, c in (('abs_exact_dB_med', 'abs_exact_dB'), ('abs_exact_L5_med', 'abs_exact_L5'), ('abs_lin_med', 'abs_lin')): row[nm] = x[c].dropna().median() if x[c].notna().any() else np.nan
    row['abs_es_med'] = (x.s_L6-x.s_L3).abs().median()
    row['abs_exact_p90'] = x.abs_exact.quantile(.9); E.append(row)
pd.DataFrame(E).to_csv(out/'heading_error.csv', index=False)
# station별: 위상 이동(-dpsi0) 대 e/a의 가중평균(sum a e / sum a^2) 대 정확한 해의 중앙값
r = []
for st, z in d.groupby('station'):
    f = F[(F.station == st) & (F.stage == 'L3_L6')].iloc[0]; e = z.s_L6-z.s_L3; k = z[z.a_rel >= A_LIN]
    r.append(dict(station=st, dx_m=f.dx_m, split=f.split, eps_phase=-f.dpsi0, eps_phase_lo=-f.dpsi0_hi, eps_phase_hi=-f.dpsi0_lo, unstable=f.psi0_unstable, eps_wls=(z.a_deg*e).sum()/(z.a_deg**2).sum(), eps_lin_med=k.eps_lin_L6.median(), eps_exact_med=k.eps_exact_L6.median(), eps_exact_iqr=k.eps_exact_L6.quantile(.75)-k.eps_exact_L6.quantile(.25), n=len(k)))
r = pd.DataFrame(r).sort_values('dx_m'); r.to_csv(out/'station_heading.csv', index=False)
# H3: 감도가 낮은 곳과 높은 곳의 잡음 헤딩 폭 비
h3 = [dict(subset=sn, spread=k, **dict(zip(('ratio', 'lo', 'hi'), bs(SUB[sn](d).assign(z=lambda y: y[k]*np.where(y.band == 'low', -1, np.where(y.band == 'high', 1, np.nan))).dropna(subset='z'), 'z', lambda v: np.median(-v[v < 0])/np.median(v[v > 0]))))) for sn in ('all', 'train+val', 'test') for k in ('spread_own', 'spread_const', 'abs_exact')]; pd.DataFrame(h3).to_csv(out/'h3_ratio.csv', index=False)
# H4: 공간 구조. 블록값을 dx 순으로 놓고 이웃 상관(순열 검정), 좌우 비대칭, 반복 sweep 일치도
h4 = []
for sg, c in itertools.product(('L5_L6', 'L3_L6', 'L5_L6dB', 'L4_L5'), ('db', 'deta', 'dpsi0', 'du_rms', 'rmse')):
    x = BL[BL.stage == sg].sort_values('dx_m'); v, X = x[c].to_numpy(), x.dx_m.to_numpy(); nc = lambda a: np.corrcoef(a[1:], a[:-1])[0, 1]; m = lambda a: np.mean((a[1:]-a.mean())*(a[:-1]-a.mean()))/a.var(); o = m(v); pn = [m(rng.permutation(v)) for _ in range(NB)]
    g = np.linspace(.32, 3.0, 28); L, Rr = x[x.dx_m < -.2].iloc[::-1], x[x.dx_m > .2]; al, ar = (np.c_[y.dx_m.abs(), y[c]] for y in (L, Rr)); sg0 = -1 if c == 'dpsi0' else 1; asym = lambda a, b: np.mean(np.interp(g, *a.T)-sg0*np.interp(g, *b.T))   # 거울 대칭이면 0: b, eta, 크기는 좌우가 같고 psi0는 부호가 반대다
    pick = lambda a: a[np.unique(rng.integers(0, len(a), len(a)))]; bb = [asym(pick(ar), pick(al)) for _ in range(NB)]
    f = F[F.stage == sg]; rep = [z[c].diff().iloc[-1] for _, z in f.groupby('block') if len(z) == 2]
    h4.append(dict(stage=sg, param=c, moran=o, perm_p=(1+sum(q >= o for q in pn))/(NB+1), mirror_break=asym(ar, al), asym_lo=np.quantile(bb, .025), asym_hi=np.quantile(bb, .975), mean_left=L[c].mean(), mean_right=Rr[c].mean(), between_block_sd=v.std(ddof=1), repeat_diff_rms=np.sqrt(np.mean(np.square(rep))), repeat_pairs=len(rep)))
pd.DataFrame(h4).to_csv(out/'h4_spatial.csv', index=False); d.to_csv(out/'poses_bands.csv', index=False)
