"""seed 별 CSV -> 표와 판정. 사용: analyze.py f2|f4|f5|nseed|mbfree"""
from common import *
from scipy.stats import binomtest, spearmanr
DEL, NB = .5, 10000; KEY = ['route', 'model', 'noise']
W = np.random.default_rng(SEED).integers(0, 20, (NB, 20))
def pair(a, b):
    """a: H2, b: H3 (같은 seed 순서). 양수면 H3 가 좋다."""
    d = a-b; bs = np.median(d[W], 1); p = int((d > 0).sum()); n = int((d != 0).sum()); return dict(D=np.median(a)-np.median(b), pair_med=np.median(d), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), n_better=p, sign_p=binomtest(p, n).pvalue if n else 1.)
def verdict(x):
    if x.D >= DEL and x.lo > 0: return '개선' if x.pos_ratio <= 1.10 and x.d_out2 <= 5 else '구별 안 됨(보조 악화)'
    return '손실' if x.D <= -DEL and x.hi < 0 else '구별 안 됨'
def overall(v): return '경로 의존' if (v == '손실').any() else '유지 권고' if (v == '개선').any() else '근거 없음'
def summ(D):
    rows = []; AGG = dict(L='median', pos_p95='median', work_p95='median', out2sig='mean', nees='mean', L60='median', fail_longest_s='median', nis_s='mean', rej_s='mean', nis_r='mean', rej_r='mean', mirror='sum', nonfinite='sum')
    for k, g in D.groupby(['route', 'arm', 'model', 'noise', 'tag'], sort=False):
        a = g[list(AGG)].agg(AGG); a['n_rot'], a['n_big'] = g.n_rot.sum(), g.n_big.sum(); a['rot_pct_of_big'] = 100*g.n_rot.sum()/g.n_big.sum() if g.n_big.sum() else np.nan
        for c in g.columns[g.columns.str.startswith('bias_')]: a[c] = g[c].mean()
        rows.append(dict(zip(['route', 'arm', 'model', 'noise', 'tag'], k)) | a.to_dict())
    return pd.DataFrame(rows)
def compare(D, S):
    H = D[D.arm.eq('H2') & D.model.ne('M0')]; rows = []
    for (r, m, n), g in H.groupby(KEY, sort=False):
        P = g.pivot(index='seed', columns='tag', values='L'); q = S[S.route.eq(r) & S.model.eq(m) & S.noise.eq(n)].set_index('tag')
        for t in TAGS[1:]: rows.append(dict(route=r, model=m, noise=n, tag=t, L2=q.L[0], L3=q.L[t], **pair(P[0].values, P[t].values), pos_ratio=q.pos_p95[t]/q.pos_p95[0], d_out2=100*(q.out2sig[t]-q.out2sig[0])))
    C = pd.DataFrame(rows); C['verdict'] = C.apply(verdict, axis=1); return C
def f2():
    D = pd.read_csv(OUT/'seeds_f2.csv'); S = summ(D); S.to_csv(OUT/'summary_f2.csv', index=False, float_format='%.6g'); C = compare(D, S); C.to_csv(OUT/'verdict_by_route.csv', index=False, float_format='%.6g')
    O = C.groupby(['tag', 'model', 'noise'], sort=False).verdict.agg(overall).unstack(['model', 'noise']); O.to_csv(OUT/'verdict_overall.csv'); print('기준선(원본 진단 정의)')
    for r, a in (('Loop', 'H1'), ('Loop', 'H2')):
        q = S[S.route.eq(r) & S.arm.eq(a) & (S.model.eq('M0') & S.noise.eq('N2') if a == 'H2' else True)].iloc[0]; print(r, a, 'L %.4f 회전형 %.2f%% 2σ %.2f%% NEES %.4f' % (q.L, q.rot_pct_of_big, 100*q.out2sig, q.nees))
    print(S[S.arm.ne('H2') | S.model.eq('M0')].iloc[:, :17].round(3).to_string())
    for v in ('L', 'pos_p95', 'work_p95', 'out2sig', 'nees', 'fail_longest_s', 'mirror', 'nis_s', 'rej_s', 'L60'): print('\n##', v); print(S[S.arm.eq('H2') & S.model.ne('M0')].pivot(index='tag', columns=KEY, values=v).loc[TAGS].round(3).to_string())
    C['c'] = C.apply(lambda x: f'{x.D:+.2f} [{x.lo:+.2f},{x.hi:+.2f}] {x.verdict}', axis=1); print(C.pivot(index='tag', columns=['model', 'noise', 'route'], values='c').loc[TAGS[1:]].T.to_string()); print(O.loc[TAGS[1:]].to_string())
    T = pd.concat([pd.read_csv(V/f'stage2/post/out/{p}/metrics.csv') for p in ('loop', 'bz')]); T = T[T.proc.eq('direct')].set_index(['route', 'tag_deg']).Jdir_mean; rows = []
    for (r, m, n), g in S[S.arm.eq('H2') & S.model.ne('M0')].groupby(KEY, sort=False):
        L = g.set_index('tag').L.loc[TAGS]; j = T[r].loc[TAGS]; rho, p = spearmanr(j, L[0]-L); more = (j > j[0]) & (L >= L[0]); rows.append(dict(route=r, model=m, noise=n, spearman_J_D=rho, p=p, info_up_loss_not_down=' '.join(f'{t:+g}' for t in more[more].index)))
    R = pd.DataFrame(rows); R.to_csv(OUT/'info_vs_loss.csv', index=False, float_format='%.4g'); print(R.to_string())
    rows = []; E = pd.read_csv(B/'results/meas_drive_epochs.csv.gz')     # 60초 구간별 직접파 J 와 손실
    for r in ROUTES:
        z = np.load(V/f"stage2/post/out/{'loop' if r == 'Loop' else 'bz'}/obs.npz"); c = observations(r)[2]; e = E[E.route == r]; tw = inputs(r)['win'][0]; idx = {f: i for i, f in enumerate(z['trace_file'])} if r == 'Loop' else None
        ob = pd.read_csv(V/f"stage2/post/out/{'loop' if r == 'Loop' else 'bz'}/observations.csv.gz", usecols=['route', 't', 'R', 'in_analysis', 'tag_deg', 'proc', 'q_model']); ob = ob[ob.route.eq(r) & ob.proc.eq('direct') & ob.in_analysis]; ob['J'] = ob.q_model**2/ob.R; ob['w'] = ob.t//60; J = ob.pivot_table(index='w', columns='tag_deg', values='J'); cnt = ob[ob.tag_deg.eq(0)].groupby('w').size()
        for m in ('Ma', 'Mb'):
            for n in ('N1', 'N2'):
                Lw = {}
                for t in TAGS: o = np.load(CACHE/f'e_{r}_H2_{m}_{n}_{t:g}.npz'); w = (o['t']-tw)//60; Lw[t] = {k: np.median(np.sqrt((o['h'][w == k]**2).mean(0))) for k in np.unique(w)}
                for t in TAGS[1:]:
                    for k in cnt.index[cnt >= 30]: rows.append(dict(route=r, model=m, noise=n, tag=t, win=int(k), n=cnt[k], J0=J.loc[k, 0], J=J.loc[k, t], L2=Lw[0][k], L3=Lw[t][k]))
    X = pd.DataFrame(rows); X['info_up_not_better'] = (X.J > X.J0) & (X.L3 >= X.L2); X.to_csv(OUT/'windows60.csv', index=False, float_format='%.5g'); u = X[X.J > X.J0]; print('정보가 는 60초 구간 중 손실이 줄지 않은 비율 %'); print((100*u.groupby(['tag']+KEY).info_up_not_better.mean()).unstack(['model', 'noise', 'route']).round(0).loc[TAGS[1:]].to_string())
def f4():
    D = pd.read_csv(OUT/'seeds_f4.csv'); g = D.groupby(['route', 'arm', 'model', 'noise', 'tag', 'rot'], sort=False); S = g.agg(recovered_pct=('recovered', lambda v: 100*v.mean()), t_rec_med=('t_rec_s', 'median'), fail_total_s=('fail_total_s', 'median'), fail_longest_s=('fail_longest_s', 'median'), err60=('abs_err_60s', 'median'), L=('L', 'median')).reset_index(); S.to_csv(OUT/'summary_f4.csv', index=False, float_format='%.6g')
    S['mag'] = S.rot.abs()
    for v in ('recovered_pct', 't_rec_med', 'fail_total_s', 'err60', 'L'): print('\n##', v, '(± 평균)'); print(S[S.mag < 180].groupby(['arm', 'model', 'noise', 'tag', 'route', 'mag'])[v].mean().unstack(['route', 'mag']).round(1).to_string())
    print('\n## 180도 진단: 60초 뒤 오차 / 전체 RMSE'); print(S[S.mag == 180].pivot_table(index=['arm', 'model', 'noise', 'tag'], columns='route', values=['err60', 'L', 'recovered_pct']).round(1).to_string())
def f5():
    D = pd.read_csv(OUT/'seeds_f5.csv'); Z = pd.read_csv(OUT/'seeds_f2.csv'); Z = Z[Z.arm.eq('H2') & Z.model.ne('M0')]; m = ['route', 'model', 'noise', 'tag']; a = D.groupby(m+['zeta']).L.median(); b = Z.groupby(m).L.median(); X = (a-b).rename('dL').reset_index(); X['L'] = a.values; X.to_csv(OUT/'summary_f5.csv', index=False, float_format='%.6g')
    X['mag'] = X.zeta.abs(); w = X.groupby(m+['mag']).dL.max(); print('손실 증가량, ± 중 나쁜 쪽 (deg)'); print(w.unstack(['route', 'mag']).round(2).to_string())
def nseed():
    D = pd.read_csv(OUT/'seeds_nseed.csv'); rows = []
    for k, g in D.groupby('nseed'): c = compare(g, summ(g)); c['nseed'] = k; rows.append(c)
    X = pd.concat(rows); X.to_csv(OUT/'summary_nseed.csv', index=False, float_format='%.6g'); x = X.groupby(['tag', 'model', 'route']).agg(D_med=('D', 'median'), D_min=('D', 'min'), D_max=('D', 'max'), up=('verdict', lambda v: (v == '개선').sum()), loss=('verdict', lambda v: (v == '손실').sum())); x['c'] = x.apply(lambda q: f'{q.D_med:+.2f} [{q.D_min:+.2f},{q.D_max:+.2f}] 개선{q.up:.0f} 손실{q.loss:.0f}', axis=1); print(x.c.unstack(['model', 'route']).loc[TAGS[1:]].to_string())
    print(X.groupby(['tag', 'model', 'nseed']).verdict.agg(overall).groupby(['tag', 'model']).value_counts().unstack(fill_value=0).to_string())
def mbfree():
    D = pd.read_csv(OUT/'seeds_mbfree.csv'); c = compare(D, summ(D)); c.to_csv(OUT/'summary_mbfree.csv', index=False, float_format='%.6g'); c['c'] = c.apply(lambda x: f'{x.L3:.2f} {x.D:+.2f} {x.verdict}', axis=1); print(c.pivot(index='tag', columns=['noise', 'route'], values='c').loc[TAGS[1:]].to_string())
if __name__ == '__main__': globals()[sys.argv[1]]()
