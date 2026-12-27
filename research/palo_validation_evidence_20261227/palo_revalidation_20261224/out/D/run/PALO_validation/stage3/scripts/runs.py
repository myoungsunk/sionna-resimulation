"""F2/F4/F5 와 잡음 민감도 실행. 사용: python -B runs.py f2|f4|f5|nseed [workers]. 결과 out/seeds_<lane>.csv (seed 별), 실패는 버리지 않고 error 열에 남긴다."""
from common import *
import time, traceback
from concurrent.futures import ProcessPoolExecutor
ZETA = [-2, -1, -.5, .5, 1, 2]; ROT = [5, -5, 15, -15, 30, -30, 180]; G = {}
def init():
    G['ma'] = ma(); G['d'] = __import__('fast').Fast(); G['o'] = {}
def recover(r, o):
    t, e = o['t'], np.abs(o['h']); el = t-inputs(r)['win'][0]; out = []
    for k in range(e.shape[1]):
        ok = e[:, k] <= 5; tr = np.nan
        for i in np.flatnonzero(ok & (el <= 50)):
            if ok[(el >= el[i]) & (el <= el[i]+10)].all(): tr = el[i]; break
        out.append((np.isfinite(tr), tr, np.sum(np.diff(t, append=t[-1])*(e[:, k] > 5)), e[:, k][el <= 60][-1]))
    return dict(zip(('recovered', 't_rec_s', 'fail_total_s', 'abs_err_60s'), map(np.array, zip(*out))))
def one(j):
    r, arm, model, kind, tag, rot, zeta, ns_ = (j[k] for k in ('route', 'arm', 'model', 'noise', 'tag', 'rot', 'zeta', 'nseed')); t0 = time.time()
    try:
        s = f = None
        if arm == 'H2':
            if r not in G['o']: G['o'][r] = observations(r)[0]
            S = G['o'][r]; k = TAGS.index(tag); sg = S[:, k]
            if zeta:
                if ('z', r) not in G: G['z', r] = np.load(CACHE/f'f5_{r}.npz')['s']
                sg = G['z', r][:, k, ZETA.index(zeta)]
            s = stream(r, sg, S[:, 0], kind, ns_); f = station(M4, tag) if model == 'M0' else station(G['ma'], tag) if model == 'Ma' else G['d'].model(tag, free=model == 'Mb_free')
        o = run(r, arm, s, f, rot); m = metrics(r, o)
        if rot: m = m.assign(**recover(r, o))
        if j['save']: np.savez_compressed(CACHE/f"e_{r}_{arm}_{model}_{kind}_{tag:g}.npz", t=o['t'], h=o['h'].astype('f4'), sig=np.rad2deg(np.sqrt(o['P'])).astype('f4'), St=o['St'].astype('f4'))
        m['error'] = ''
    except Exception: m = pd.DataFrame(dict(seed=ekf.SEEDS)); m['error'] = traceback.format_exc()[-300:]
    for i, k in enumerate(('route', 'arm', 'model', 'noise', 'tag', 'rot', 'zeta', 'nseed')): m.insert(i, k, j[k])
    return m.assign(run_s=time.time()-t0)
def J(r, arm, model='-', noise='-', tag=0, rot=0, zeta=0, nseed=SEED, save=False): return dict(route=r, arm=arm, model=model, noise=noise, tag=tag, rot=rot, zeta=zeta, nseed=nseed, save=save)
def jobs(l):
    M, N = ('Ma', 'Mb'), ('N1', 'N2')
    if l == 'f2': return [J(r, a, save=True) for r in ROUTES for a in ('H0', 'H1')]+[J(r, 'H2', 'M0', n, save=True) for r in ROUTES for n in N]+[J(r, 'H2', m, n, g, save=True) for r in ROUTES for m in M for n in N for g in TAGS]
    if l == 'f4': return [J(r, a, rot=d) for r in ROUTES for a in ('H0', 'H1') for d in ROT]+[J(r, 'H2', m, n, g, d) for r in ROUTES for m in M for n in N for g in TAGS for d in ROT]
    if l == 'f5': return [J(r, 'H2', m, n, g, 0, z) for r in ROUTES for m in M for n in N for g in TAGS for z in ZETA]
    if l == 'nseed': return [J(r, 'H2', m, 'N1', g, nseed=SEED+i) for i in range(1, 11) for r in ROUTES for m in M for g in TAGS]
    if l == 'mbfree': return [J(r, 'H2', 'Mb_free', n, g) for r in ROUTES for n in N for g in TAGS]
if __name__ == '__main__':
    l = sys.argv[1]; js = sorted(jobs(l), key=lambda j: -dict(Loop=4, B=2, Zigzag=1)[j['route']]*(3 if j['model'][:2] == 'Mb' else 1)); t0 = time.time(); D = []
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 14, initializer=init) as ex:
        for i, d in enumerate(ex.map(one, js)):
            D.append(d)
            if i % 50 == 0: print(i, len(js), round(time.time()-t0), flush=True)
    D = pd.concat(D, ignore_index=True); D.to_csv(OUT/f'seeds_{l}.csv', index=False, float_format='%.10g'); e = D[D.error != '']
    print(l, '실행', len(js), '행', len(D), '오류 행', len(e), 'NaN/Inf 시점', int(D.get('nonfinite', pd.Series([0])).sum()), f'{time.time()-t0:.0f}s'); print(e.error.head(2).to_list()); sys.exit(len(e) > 0)
