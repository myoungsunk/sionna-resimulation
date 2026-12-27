"""G1-G4, G6 지표. metrics(route, o): o 는 생성 표이거나 None(실측)."""
from gen import *
SPLIT = [('Loop', ('B', 'Zigzag')), ('Zigzag', ('Loop', 'B')), ('B', ('Loop', 'Zigzag'))]; NSET = 20
def rlen(bad):
    d = np.diff(np.r_[0, bad.astype(int), 0]); s = np.flatnonzero(d == 1); return np.nan if not len(s) else (np.flatnonzero(d == -1)-s).mean()
def resid(route, o=None):
    q = slots(route); a, b, _, _ = power(route, 0); m = 10**((a-b)/10); s0 = (m-1)/(m+1); s = q.s.values if o is None else o.s.values; r = q.rng.values if o is None else o.range_m.values; ev = (q.txn % 2 == 0).values
    return s-s0, np.where((r > .5) & (r < 15), r-q.L.values, np.nan)[ev], ~np.isfinite(s), ~np.isfinite(r[ev])
def stats(route, o=None):
    es, er, ms, mr = resid(route, o); return dict(s_mean=np.nanmean(es), s_sd=np.nanstd(es), s_tau=efold(es, .3), miss=ms.mean(), run=rlen(ms), rmiss=mr.mean(), r_mean=np.nanmean(er), r_sd=np.nanstd(er), r_tau=efold(er, .6))
def ks(a, b):
    a, b = np.sort(a[np.isfinite(a)]), np.sort(b[np.isfinite(b)]); v = np.r_[a, b]; return np.abs(np.searchsorted(a, v, 'right')/len(a)-np.searchsorted(b, v, 'right')/len(b)).max()
def judge(route, S):
    """S: 벌별 생성 표 목록."""
    R = stats(route); T = pd.DataFrame([stats(route, o) for o in S]); e0 = resid(route)[0]; E = [resid(route, o)[0] for o in S]; med = lambda k: (T[k]/R[k]).median()
    d = dict(G1_sd_ratio=med('s_sd'), G1_ks=ks(np.concatenate(E), e0), G2_tau_ratio=med('s_tau'), G3_miss_diff=T.miss.mean()-R['miss'], G3_run_ratio=med('run'), G4_mean_diff=T.r_mean.mean()-R['r_mean'], G4_sd_ratio=med('r_sd'), G4_tau_ratio=med('r_tau'))
    T['ks'] = [ks(e, e0) for e in E]; return d, T, R
LIM = dict(G1_sd_ratio=(.8, 1.25), G1_ks=(0, .10), G2_tau_ratio=(.5, 2), G3_miss_diff=(-.02, .02), G3_run_ratio=(.5, 2), G4_mean_diff=(-.05, .05), G4_sd_ratio=(.8, 1.25), G4_tau_ratio=(.5, 2))
ok = lambda k, v: bool(LIM[k][0] <= v <= LIM[k][1])
def excess(k, v):
    """기준 초과량: 0 이하면 통과. 비율은 로그로, 나머지는 기준 폭으로 나눈다."""
    if not np.isfinite(v): return 9.
    return abs(np.log(v))/np.log(LIM[k][1])-1 if 'ratio' in k else abs(v)/LIM[k][1]-1
