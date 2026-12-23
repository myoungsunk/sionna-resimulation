"""python run.py sweep|final|smoke 일꾼수. 결과: ../out/{sweep,final}_seeds.csv.gz, final_cells.csv.gz, final_grid.csv.gz"""
import itertools, sys, time, traceback
from est import *
SUB = [c for n in range(1, 5) for c in itertools.combinations(range(8), n)]; assert len(SUB) == 162
nm = lambda c: '+'.join(AN[a] for a in c); MC = [(m, c) for m in METH for c in (('-',) if m[0] == 'H' else ('i', 'ii'))]; KEY = ['meth', 'cond', 'pl', 'oracle', 'route', 'set']
def one(j):
    m, c, pl, orc, r, st, seeds, det = j; tag = dict(zip(KEY, (m, c, nm(pl), orc, r, st))); t0 = time.time()
    try:
        o = solve(r, st, m, c, pl, seeds, orc); q = score(r, o, seeds, det); cel = gr = None
        if det:
            q, dp, dh, age = q; T, *_, cx, cy, hq = grid(r); ok = (age <= 1) & (dp <= .3) & (dh <= 5); cel = pd.DataFrame(dict(cx=cx, cy=cy, hq=hq, n=ok.shape[1], ok=ok.sum(1))).groupby(['cx', 'cy', 'hq'], as_index=False).sum().assign(**tag)
            if st == 0: gr = pd.DataFrame(dict(i=np.arange(len(T)), dp=dp[:, 0], dh=dh[:, 0], age=age[:, 0])).assign(**tag)
        return q.assign(error='', run_s=time.time()-t0, **tag), cel, gr
    except Exception: return pd.DataFrame([dict(error=traceback.format_exc()[-500:], **tag)]), None, None
def finals():
    """방식 x 조건 x N 마다 확정 기준 실패율이 낮은 3개."""
    d = pd.read_csv(S5/'out/sweep_seeds.csv.gz'); assert d.error.isna().all(); q = d.groupby(['meth', 'cond', 'pl', 'route'])['f_0.3_5'].mean().groupby(['meth', 'cond', 'pl']).mean().reset_index(name='f'); q['N'] = q.pl.str.count(r'\+')+1; q = q.sort_values(['meth', 'cond', 'N', 'f', 'pl']).groupby(['meth', 'cond', 'N']).head(3); q.to_csv(S5/'out/finalists.csv', index=False); return q
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    w, n = sys.argv[1], int(sys.argv[2]); s5, s20 = ekf.SEEDS[:5], ekf.SEEDS; k = lambda m: METH[m][0]
    if w == 'sweep': J = [(m, c, p, False, r, s, s5, False) for p in SUB for r in ROUTES for s in range(3) for m, c in MC if len(p) >= k(m)]
    elif w == 'smoke': J = [(m, c, p, o, 'Zigzag', 0, s5, True) for p in ((0, 3, 4, 6), (0, 6)) for m, c in MC for o in (False, True) if len(p) >= k(m) and not (o and (m[0] == 'T' or c == 'i' or len(p) == k(m)))]
    else: F = [(q.meth, q.cond, tuple(AN.index(a) for a in q.pl.split('+'))) for q in finals().itertuples()]; J = [(m, c, p, o, r, s, s20, True) for m, c, p in F for o in (False, True) if not (o and (m[0] == 'T' or c == 'i' or len(p) == k(m))) for r in ROUTES for s in range(10)]
    J.sort(key=lambda j: -(dict(Loop=4, B=2, Zigzag=1)[j[4]]*(1+8*METH[j[0]][1]*(len(j[2]) if j[3] else 1)))); t0 = time.time(); A = []
    with ProcessPoolExecutor(n, initializer=X.init) as ex:
        for i, d in enumerate(ex.map(one, J, chunksize=1)):
            A.append(d)
            if i % 2000 == 0: print(i, len(J), round(time.time()-t0), flush=True)
    D, Ce, Gr = (pd.concat([v for v in x if v is not None], ignore_index=True) if any(v is not None for v in x) else None for x in zip(*A)); bad = D[D.error != '']; print(w, '작업', len(J), '행', len(D), '오류', len(bad), f'{time.time()-t0:.0f}s', bad.error.head(2).to_list(), flush=True); D.to_csv(S5/f'out/{w}_seeds.csv.gz', index=False, float_format='%.7g')
    if Ce is not None: Ce.groupby(KEY[:5]+['cx', 'cy', 'hq'], as_index=False)[['n', 'ok']].sum().to_csv(S5/f'out/{w}_cells.csv.gz', index=False)
    if Gr is not None: Gr.to_csv(S5/f'out/{w}_grid.csv.gz', index=False, float_format='%.5g')
    if w == 'smoke': print(D.groupby(['pl', 'meth', 'cond', 'oracle'])[['run_s', 'n_grid', 'fail_age', 'switches', 'no_out']].mean().round(2).to_string())
    sys.exit(len(bad) > 0)
