"""P8 주 무대 실행. 저장소 루트에서: python -B run_main.py dev|main [workers]. 결과 runs/main/<m>/<run>__<구성>.npz (이미 있으면 건너뜀)."""
import os
for q in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[q] = '1'
from common import *
import json, multiprocessing as mp, qs_model
OUT = D/'P8/runs/main'; TAUS = (.5, .7, 1., 1.5)
RHO = float(pd.read_csv(D/'P6/results/run_metrics.csv').query("residual=='e63' and subset=='all' and run in ['B','C2']").lag1.mean())
W = {}
def init(): W['fw'] = forward(); W['J'] = tap_jac(); W['q'] = {}
def series(d, m, run):
    """GT에서 본 L3 예측과 실측 잔차, 합성 관측."""
    X, T = d[1], d[2]; s = X.s.to_numpy(float); ok = np.isfinite(s); h = np.full(len(s), np.nan); h[ok] = W['fw'].bank.q_map(to_map(gt(T, X.t.to_numpy()[ok])), V4_ANCHOR); e = s-h
    rng = np.random.default_rng([SEED, RUNS.index(run)]); unb = h+rng.normal(0, SW, len(s)); sh = s.copy(); sh[ok] = h[ok]+rng.permutation(e[ok]); return ok, h, e, unb, sh
def job(a):
    m, run, arm = a; f = OUT/f'{m}'/f'{run}__{arm}.npz'
    if f.exists(): return a, 'skip'
    fw = W['fw']; d = load(run, m); ok, h, e, unb, sh = series(d, m, run); r1 = rss_p1(fw); sep = SW**2+(r1-E.SIG_SP**2)*(1+RHO)/(1-RHO); w = np.full(3, SW**2)
    C = {'B0': ('H0', {}), 'B1': ('H1', {}), 'P1': ('H2', {}), 'P1w': ('H2', dict(rss=w)), 'P3': ('H2', dict(mode='huber')), 'P5': ('H2', dict(policy='A_Bartlett')), 'SEP': ('H2', dict(rss=sep)), 'UNB': ('H2', dict(s=unb, rss=w)), 'UNB1': ('H2', dict(s=unb)), 'SHUF': ('H2', dict(s=sh)), 'SHUFw': ('H2', dict(s=sh, rss=w)),
         'JTAP': ('H2', dict(jac=W['J'])), 'JTAPw': ('H2', dict(jac=W['J'], rss=w)), 'ORA_R': ('H2', dict(mode='series', series=SW**2+e[ok]**2)), 'ORA_G': ('H2', dict(mode='oracle_good')),
         'P1s': ('H2s', {}), 'P1ws': ('H2s', dict(rss=w)), 'SEPs': ('H2s', dict(rss=sep)), 'UNBs': ('H2s', dict(s=unb, rss=w)), 'ORA_Rs': ('H2s', dict(mode='series', series=SW**2+e[ok]**2))}
    if arm.startswith('P2_'): c = ('H2', dict(mode='soft', tau=float(arm[3:])))
    elif arm in ('P4', 'P4c'):
        if m not in W['q']: W['q'][m] = qs_model.fit(fw, m)
        s4, v4 = qs_model.drive(W['q'][m][0], d[1]); v4 = v4*(W['q'][m][1]['trainval']['nis'] if arm == 'P4c' else 1); c = ('H2', dict(s=s4, mode='series', series=v4))
    else: c = C[arm]
    tr, rec = replay(fw, d, c[0], **c[1]); g = gt(d[2], tr['t']); st = tr['state']; f.parent.mkdir(parents=True, exist_ok=True); tmp = f.with_suffix('.tmp.npz')
    Pp = tr['P'][:, :, :3, :3]; er = st[:, :, :3]-g[:, None]; er[:, :, 2] = wrap(er[:, :, 2]); nees = np.einsum('tsi,tsi->ts', er, np.linalg.solve(Pp, er[..., None])[..., 0])
    np.savez_compressed(tmp, t=tr['t'], head=np.degrees(er[:, :, 2]).astype('f4'), xy=np.hypot(er[:, :, 0], er[:, :, 1]).astype('f4'), Ppsi=Pp[:, :, 2, 2].astype('f4'), nees3=nees.astype('f4'), nis_r=tr['nis_r'].astype('f4'), rej_r=tr['rejected_r'], rej_s=tr['rejected_s'], ts=d[1].t.to_numpy()[ok], es=e[ok], hs=h[ok], gt_s=gt(d[2], d[1].t.to_numpy()[ok]), rb=st[:, :, 4].astype('f4'), **({f'u_{k}': v for k, v in rec.items()} if c[0] in ('H2', 'H2s') else {}))
    os.replace(tmp, f); return a, 'ok'
ARMS = ('B0', 'B1', 'P1', 'P1w', 'P3', 'P4', 'P4c', 'P5', 'SEP', 'UNB', 'UNB1', 'SHUF', 'SHUFw', 'JTAP', 'JTAPw', 'ORA_R', 'ORA_G', 'P1s', 'P1ws', 'SEPs', 'UNBs', 'ORA_Rs')
if __name__ == '__main__':
    st, nw = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 12; tj = OUT/'tau.json'
    if st == 'dev': J = [(2.3, r, f'P2_{t}') for r in DEV for t in TAUS]
    else: tau = json.loads(tj.read_text())['tau']; J = [(m, r, a) for m in (2.3, 1.8, 0.) for r in RUNS for a in (*ARMS, f'P2_{tau}')]
    n = {r: len(load(r)[1]) for r in RUNS}; J.sort(key=lambda a: (a[0] != 2.3, -n[a[1]])); OUT.mkdir(parents=True, exist_ok=True)
    with mp.Pool(nw, init) as p:
        for i, (a, z) in enumerate(p.imap_unordered(job, J), 1): print(i, len(J), a, z, flush=True)
    if st == 'dev':
        q = {t: float(np.mean([np.sqrt(np.mean(np.load(OUT/'2.3'/f'{r}__P2_{t}.npz')['head'].astype(float)**2)) for r in DEV])) for t in TAUS}; tj.write_text(json.dumps(dict(tau=min(q, key=q.get), dev_rmse=q, rho_sep=RHO)), encoding='utf8'); print(q)
