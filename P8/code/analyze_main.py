"""P8 주 무대 집계. 저장소 루트에서: python -B analyze_main.py. 입력 runs/main, 출력 results/*.csv. 블록은 30초(민감도 60초), 단위는 run과 블록."""
from common import *
import json, os
sys.path.insert(0, str(D/'P7/code')); import fusion_model as FM
O = Path(os.environ.get('P8_OUT', D/'P8/results')); O.mkdir(exist_ok=True); MM = tuple(float(v) for v in os.environ.get('P8_MM', '2.3,1.8,0').split(',')); NB = int(os.environ.get('P8_NB', 4000)); tau = json.loads((D/'P8/runs/main/tau.json').read_text())['tau']; P2 = f'P2_{tau}'
ARMS = ['B0', 'B1', 'P1', 'P1w', P2, 'P3', 'P4', 'P4c', 'P5', 'SEP', 'UNB', 'UNB1', 'SHUF', 'SHUFw', 'JTAP', 'JTAPw', 'ORA_R', 'ORA_G', 'P1s', 'P1ws', 'SEPs', 'UNBs', 'ORA_Rs']
get = lambda m, r, a: np.load(D/f'P8/runs/main/{m}/{r}__{a}.npz')
GROUPS = {'all8': RUNS, 'clock_ok5': tuple(r for r in RUNS if r not in BADCLOCK), 'test6': TEST, 'test_clock_ok3': tuple(r for r in TEST if r not in BADCLOCK), 'dev2': DEV}
R, SQ = [], {}
for m in MM:
    for r in RUNS:
        for a in ARMS:
            z = get(m, r, a); h = z['head'].astype(float); t = z['t']; e2 = h**2; ap = np.abs(h); row = dict(m=m, run=r, arm=a.split('_')[0] if a == P2 else a, n_txn=len(t), rmse=np.sqrt(e2.mean()), rmse_seed_median=np.median(np.sqrt(e2.mean(0))), rmse_seed_min=np.sqrt(e2.mean(0)).min(), rmse_seed_max=np.sqrt(e2.mean(0)).max(), bias=h.mean(), max_abs=ap.max(), p95=np.quantile(ap, .95), over5=(ap > 5).mean(), over10=(ap > 10).mean(), diverged_seeds=int(((ap > 30).mean(0) > .1).sum()), xy_rmse_m=np.sqrt((z['xy'].astype(float)**2).mean()), nees_head=np.mean(np.radians(h)**2/z['Ppsi']), ratio_head=np.mean(np.radians(h)**2)/z['Ppsi'].astype(float).mean(), nees3=z['nees3'].astype(float).mean(), cover95=np.mean(np.radians(ap) <= 1.96*np.sqrt(z['Ppsi'])))
            if 'u_nis' in z.files: q = z['u_nis']; row |= dict(nis_s=np.nanmean(q), rej_s=np.nanmean(q > GATE))
            R.append(row); SQ[m, r, row['arm']] = (t-t[0], e2.mean(1))
R = pd.DataFrame(R); R.to_csv(O/'run_metrics.csv', index=False); A = list(dict.fromkeys(R.arm))
rng = np.random.default_rng(SEED)
def blk(m, r, a, w): t, e = SQ[m, r, a]; b = (t//w).astype(int); return np.bincount(b, e), np.bincount(b)
def boot(m, a, c, runs, w):
    """dRMSE(a-c): run별 값과 run->블록 2단계 재표집 구간. 두 구성은 같은 블록을 쓴다."""
    q = [(blk(m, r, a, w)[0], *blk(m, r, c, w)) for r in runs]; f = lambda i, j: np.sqrt(q[i][0][j].sum(-1)/q[i][2][j].sum(-1))-np.sqrt(q[i][1][j].sum(-1)/q[i][2][j].sum(-1)); pt = [f(i, np.arange(len(q[i][2]))) for i in range(len(q))]
    B = np.array([f(i, rng.integers(0, len(q[i][2]), (NB, len(q[i][2])))) for i in range(len(q))])
    ix = rng.integers(0, len(q), (NB, len(q))); g = np.zeros(NB)
    for s in range(len(q)):   # 같은 run이 두 번 뽑히면 블록은 따로 뽑는다
        B2 = np.array([f(i, rng.integers(0, len(q[i][2]), (NB, len(q[i][2])))) for i in range(len(q))]) if len(q) > 1 else B; g += B2[ix[:, s], np.arange(NB)]
    return pt, np.quantile(B, [.025, .975], 1).T, np.mean(pt), np.quantile(g/len(q), [.025, .975])
PAIRS = [(a, 'B1') for a in A if a not in ('B0', 'B1') and not a.endswith('s')]+[(a, 'B0') for a in A if a != 'B0']+[('P1w', 'UNB'), ('P1', 'UNB1'), ('P1ws', 'UNBs'), ('P1', 'SHUF'), ('P1w', 'SHUFw'), ('P1w', 'P1'), ('P1w', 'SEP'), ('P1', 'SEP'), ('P1ws', 'P1s'), ('P1s', 'SEPs'), ('UNB1', 'UNB'), ('JTAP', 'P1'), ('JTAPw', 'P1w')]+[(a, 'P1') for a in ('P2', 'P3', 'P4', 'P4c', 'P5', 'ORA_R', 'ORA_G')]
dr, dg = [], []
for m in MM:
    for a, c in PAIRS:
        pt, ci, _, _ = boot(m, a, c, RUNS, 30); dr += [dict(m=m, run=r, arm=a, ref=c, d_rmse=p, lo=l, hi=h) for r, p, (l, h) in zip(RUNS, pt, ci)]
        for g, rs in GROUPS.items():
            for w in ((30, 60) if m == 2.3 and g == 'all8' else (30,)): p, _, mean, (l, h) = boot(m, a, c, rs, w); dg.append(dict(m=m, group=g, block_s=w, arm=a, ref=c, mean_d_rmse=mean, lo=l, hi=h, median_d_rmse=np.median(p), n_gain=int(np.sum(np.array(p) < -1)), n_flat=int(np.sum(np.abs(p) <= 1)), n_loss=int(np.sum(np.array(p) > 1)), n_run=len(rs)))
pd.DataFrame(dr).to_csv(O/'delta_by_run.csv', index=False); DG = pd.DataFrame(dg); DG.to_csv(O/'delta_group.csv', index=False)

# 갱신 단위
def upd(r, a, m=2.3):
    z = get(m, r, a); n = min(len(z['es']), len(z['u_e0'])); q = {k[2:]: z[k][:n].astype(float) for k in z.files if k.startswith('u_')}; ok = np.isfinite(q['e0'][:, 0]); g = z['gt_s'][:n][ok]; S_ = q['e0'].shape[1]; rep = lambda v: np.repeat(np.asarray(v)[:, None], S_, 1).ravel(); t = z['ts'][:n][ok]
    x = pd.DataFrame({k: v[ok].ravel() for k, v in q.items()}); x['run'] = r; x['arm'] = a; x['blk'] = rep(((t-t[0])//30).astype(int)); x['es'] = rep((z['es'][:n] if a not in ('UNB', 'UNB1', 'UNBs') else unb_e(r))[ok]); x['r'] = rep(np.hypot(g[:, 0]-ANCHOR[0], g[:, 1]-ANCHOR[1])); x['seed'] = np.tile(np.arange(S_), ok.sum()); x['dE'] = np.degrees(x.e1)**2-np.degrees(x.e0)**2; x['acc'] = x.nis <= GATE; return x
def unb_e(r): z = get(2.3, r, 'P1'); X = load(r, 2.3)[1]; n = np.random.default_rng([SEED, RUNS.index(r)]).normal(0, SW, len(X)); return n[np.isfinite(X.s.to_numpy(float))]
UA = ('P1', 'P1w', 'UNB', 'UNB1', 'SEP', 'P5', 'P1s', 'P1ws', 'UNBs'); U = {a: pd.concat([upd(r, a) for r in RUNS], ignore_index=True) for a in UA}
def mean_ci(x, f):
    g = [f(z) for _, z in x.groupby(['run', 'blk'])]; g = np.array(g, float); i = rng.integers(0, len(g), (NB//2, len(g))); v = g[i].sum(1); v = v[:, 0]/v[:, 1]; return g.sum(0)[0]/g.sum(0)[1], *np.quantile(v, [.025, .975]), len(g)
BINS = {'abs_a': ('|a|', [0, .5, 1, 1.5, 9]), 'r': ('r', [0, .8, 2, 9]), 'sig': ('prior', [0, 1, 2, 5, 360]), 'abs_es': ('|e_s|', [0, .09, .2, .4, 9])}; cu = []
for a, x in U.items():
    x['abs_a'] = x.a.abs(); x['sig'] = np.degrees(np.sqrt(x.P0)); x['abs_es'] = x.es.abs()
    sel = {(k, f'{b[i]:g}~{b[i+1]:g}'): (x[k] >= b[i]) & (x[k] < b[i+1]) for k, (_, b) in BINS.items() for i in range(len(b)-1)} | {('all', 'all'): x.acc | True} | {('run', r): x.run == r for r in RUNS}
    sel |= {('a_x_es', f'a{"high" if hi else "low"}_es{"big" if big else "small"}'): ((x.abs_a >= 1) == hi) & ((x.abs_es >= .2) == big) for hi in (True, False) for big in (True, False)}
    for (k, b), s in sel.items():
        y = x[s]
        if len(y) < 200: continue
        v = mean_ci(y, lambda z: (z.dE.sum(), len(z))); w = mean_ci(y, lambda z: ((z.dE > 0).sum(), len(z))); cu.append(dict(arm=a, by=k, bin=b, n=len(y), n_block=v[3], n_run=y.run.nunique(), mean_dE_deg2=v[0], lo=v[1], hi=v[2], median_dE=y.dE.median(), frac_worse=w[0], fw_lo=w[1], fw_hi=w[2], sum_dE=y.dE.sum(), nis=y.nis.mean(), rej=1-y.acc.mean(), rms_e0_deg=np.degrees(np.sqrt((y.e0**2).mean())), rms_es=np.sqrt((y.es**2).mean()), mean_abs_K_deg_per_s=np.degrees(y.K.abs().mean())))
pd.DataFrame(cu).to_csv(O/'update_conditional.csv', index=False)

# P7 예측 판정
pv, cells, nb = [], [], []
for a, x in U.items():
    y = x[x.acc & (x.a.abs() > 1e-3)].copy(); ks = y.a*y.P0/(y.a**2*y.P0+y.R); y['Ks'] = ks; pr = np.abs(y.e0+ks*(y.es-y.a*y.e0)) > np.abs(y.e0); ob = y.dE > 0
    K1 = ks*y.a; q1 = y.es/y.a/y.e0; assert (FM.worse_point(q1, K1) == pr)[np.abs(K1) > 1e-6].mean() > .999
    y['aP'] = y.a**2*y.P0; y['e2'] = y.es**2; y['lim'] = FM.bias_limit(y.a, y.P0, 0., y.R)**2; y['pred_dE'] = np.degrees(1)**2*(ks**2*(y.aP+y.e2)-2*ks*y.a*y.P0); y['pred_dE_true'] = np.degrees(1)**2*(ks**2*(y.a**2*y.e0**2+y.e2)-2*ks*y.a*y.e0**2)
    y['i'] = pd.qcut(y.aP, 8, labels=False, duplicates='drop'); y['j'] = pd.qcut(y.e2, 8, labels=False, duplicates='drop'); g = y.groupby(['i', 'j']).agg(n=('dE', 'size'), nblk=('blk', 'nunique'), aP=('aP', 'mean'), e2=('e2', 'mean'), R=('R', 'mean'), dE=('dE', 'mean'), pred=('pred_dE', 'mean'), pred_true=('pred_dE_true', 'mean'), fw=('dE', lambda v: (v > 0).mean())).reset_index(); g['arm'] = a; g = g[g.n >= 100]; cells.append(g)
    pv.append(dict(arm=a, n=len(y), p71_agree=(pr == ob).mean(), p71_pred_worse=pr.mean(), obs_worse=ob.mean(), p78_cells=len(g), p78_sign_agree=(np.sign(g.pred) == np.sign(g.dE)).mean(), p78_true_prior_sign_agree=(np.sign(g.pred_true) == np.sign(g.dE)).mean(), p78_pred_worse_cells=(g.pred > 0).mean(), obs_worse_cells=(g.dE > 0).mean(), p77_pred=np.mean(FM.p_worse(np.clip(K1, 1e-9, 1), y.P0, np.maximum(y.R/y.a**2, 1e-12))), prior_true_over_believed=np.mean(y.e0**2)/y.P0.mean()))
    b = x.groupby(['run', 'blk']).agg(nis=('nis', 'mean'), dE=('dE', 'mean')); nb.append(dict(arm=a, blocks=len(b), nis_gt2=(b.nis > 2).mean(), worse=(b.dE > 0).mean(), sens=((b.nis > 2) & (b.dE > 0)).sum()/max((b.dE > 0).sum(), 1), spec=((b.nis <= 2) & (b.dE <= 0)).sum()/max((b.dE <= 0).sum(), 1), worse_given_nis_le2=(b.dE[b.nis <= 2] > 0).mean()))
pd.DataFrame(pv).to_csv(O/'p7_updates.csv', index=False); pd.concat(cells).to_csv(O/'p7_cells.csv', index=False); pd.DataFrame(nb).to_csv(O/'p7_nis_blocks.csv', index=False)
oc = []
for a in ('P1', 'P1w', 'SEP', 'P5', 'UNB', 'UNB1', 'P1s', 'P1ws', 'UNBs'):
    for r, x in U[a].groupby('run'):
        z = get(2.3, r, a); s = x[x.seed == 0]; e = s.es.to_numpy(); c = e-e.mean(); rho = (c[1:]*c[:-1]).sum()/(c**2).sum(); K = float(np.mean(x.a**2*x.P0/(x.a**2*x.P0+x.R))); oc.append(dict(arm=a, run=r, rho=rho, K_mean=K, pred=FM.ar1_steady_ratio(max(rho, 0), K), marg_var_ratio=np.mean(e**2)/x.R.mean(), obs=np.mean(np.radians(z['head'].astype(float))**2)/z['Ppsi'].astype(float).mean()))
oc = pd.DataFrame(oc); oc['obs_over_pred'] = oc.obs/oc.pred; oc['pred_scaled'] = oc.pred*oc.marg_var_ratio; oc['obs_over_pred_scaled'] = oc.obs/oc.pred_scaled; oc.to_csv(O/'p7_overconfidence.csv', index=False)
print(R[R.m == 2.3].pivot(index='arm', columns='run', values='rmse')[list(RUNS)].loc[A].round(2).to_string()); print(DG[(DG.m == 2.3) & (DG.block_s == 30) & DG.group.isin(['all8', 'test6'])].round(2).to_string()); print(pd.DataFrame(pv).round(3).to_string()); print(oc.groupby('arm')[['rho', 'K_mean', 'pred', 'marg_var_ratio', 'obs', 'obs_over_pred', 'obs_over_pred_scaled']].median().round(2)); print(pd.DataFrame(nb).round(2).to_string())
