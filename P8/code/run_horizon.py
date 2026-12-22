"""P8 갱신 한 건의 지평 영향. 저장소 루트에서: python -B run_horizon.py [workers]. 가지 0 = 그대로, 나머지 가지 = 갱신 하나만 뺀 뒤 이어 돌림(같은 사전 상태, 같은 이후 관측).
출력 results/horizon.csv.gz: dE = (넣음 오차^2) - (뺌 오차^2) [deg^2], 양수면 그 갱신이 해로움."""
import run_main as M
from common import *
import multiprocessing as mp
H = (0., 1., 3., 5., 10.)
def job(a):
    run, arm, seed, kind = a; fw = M.W['fw']; d = load(run, 2.3); ok, h, e, unb, sh = M.series(d, 2.3, run); X = d[1]; tk = X.t.to_numpy()[ok]; n = len(tk); L = 20; w = np.full(3, SW**2)
    if kind == 'end': pick = np.unique(np.linspace(0, n-1, L+1).astype(int)[1:-1]); plan = {int(k): [j+1] for j, k in enumerate(pick)}
    else:
        free = np.zeros(L); plan = {}
        for k in range(n):
            j = next((j for j in range(1, L) if free[j] <= tk[k]), None)
            if j: plan[k] = [j]; free[j] = tk[k]+H[-1]+1.
    kw = {'P1': {}, 'P1w': dict(rss=w), 'UNB': dict(s=unb, rss=w)}[arm]; seeds = (seed,)+tuple(q for q in SEEDS if q != seed)
    tr, rec = replay(fw, d, 'H2', seeds=seeds, mode='lanes', plan=plan, **kw); T = tr['t']; er = np.degrees(wrap(tr['state'][:, :, 2]-gt(d[2], T)[:, 2:3])); row = []
    for k, (j,) in plan.items():
        if k >= n or tk[k] > T[-1]: continue
        r = dict(run=run, arm=arm, seed=seed, k=k, t=tk[k], a=rec['a'][k, 0], P0=rec['P0'][k, 0], es=e[ok][k], e0=np.degrees(rec['e0'][k, 0]), K=rec['K'][k, 0], nis=rec['nis'][k, 0])
        if kind == 'end': r['dE_end'] = er[-1, 0]**2-er[-1, j]**2; r['left_s'] = T[-1]-tk[k]
        else:
            for q in H:
                i = np.searchsorted(T, tk[k]+q-1e-6)
                if i < len(T) and T[i] <= tk[k]+q+1.: r[f'dE_{q:g}'] = er[i, 0]**2-er[i, j]**2
            assert abs(r['dE_0']-np.degrees(rec['e1'][k, 0])**2+r['e0']**2) < 1e-2*max(1, r['e0']**2) or X.t[ok].duplicated().any()
        row.append(r)
    return a, kind, row
if __name__ == '__main__':
    C = D/'P8/runs/horizon_parts'; C.mkdir(exist_ok=True); part = lambda a: C/('__'.join(map(str, a))+'.pkl')
    J = [(r, a, s, k) for r in RUNS for a in ('P1', 'P1w', 'UNB') for s in (10, 15, 20) for k in ('short', 'end')]; T = [a for a in J if not part(a).exists()]
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 12, M.init) as p:
        for i, (a, k, r) in enumerate(p.imap_unordered(job, T), 1): pd.DataFrame(r).to_pickle(part(a)); print(i, len(T), a, len(r), flush=True)
    o = {k: [pd.read_pickle(part(a)) for a in J if a[3] == k] for k in ('short', 'end')}; o = {k: [r for v in o[k] for r in v.to_dict('records')] for k in o}
    for k, f in (('short', 'horizon'), ('end', 'horizon_end')): pd.DataFrame(o[k]).sort_values(['arm', 'run', 'seed', 'k']).to_csv(D/f'P8/results/{f}.csv.gz', index=False)
