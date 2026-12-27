"""① 재현 검사. python -B repro.py  -> out/repro.csv, A/out/f0.csv. 실패가 있으면 종료 코드 1."""
import os; os.environ.setdefault('PALO_COND', 'A')
import bank
import p0, rtpost
from rtpost import rz, segments, channel, fp_obs, V, REPO
import obs as O
import numpy as np, pandas as pd, json, sys, functools
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(V/'stage3/scripts')); RUN = bank.RUN; L = []
def rec(n, v, crit, ok): L.append(dict(check=n, value=v, criterion=crit, result='PASS' if ok else 'FAIL')); print(n, '|', v, '|', crit, '|', L[-1]['result'], flush=True)
def h1(j):
    r = p0.check(j); f = p0.original_fp(); return (*r, r[2]-f(p0.REF[j[2]][j[4]][None])[0], r[3]-f(p0.REF[j[3]][j[4]][None])[0])
GA = [0, 22.5, -20, 45]
def init(k): bank.use(k); rtpost.init(257)
def sym(j):
    """포트 교환과 회전 합성. 태그 포트만 바꾸고 송신은 LP+45."""
    f, y = j; g = rtpost.G; s = segments(f, g['bins']); R = [rz(y+d)@rz(a) for a in GA for d in (0, -.5, .5)]; S = [rz(y+d+a) for a in GA for d in (0, -.5, .5)]
    h = channel(s, g['banks'], R, 257)[:, 3, :, :, 0]; w = channel(s, g['banks'][::-1], R, 257, (1,))[:, 3, :, :, 0]; u = channel(s, g['banks'], S, 257)[:, 3, :, :, 0]; o = []
    P, W, U = (np.stack(fp_obs(q)[:2]) for q in (h, w, u)); v = lambda p: ((p[1]-p[0])/(p[0]+p[1])).reshape(len(GA), 3); a, b, c = v(P), v(W), v(U); q = lambda s: (s[:, 2]-s[:, 1])/(2*np.deg2rad(.5))
    return np.abs(a+b).max(), np.abs(q(a)+q(b)).max(), np.abs(q(a)**2-q(b)**2).max(), np.abs(P/U-1).max(), np.abs(a-c).max()
if __name__ == '__main__':
    for k in ('old', 'new'): bank.verify(k)
    rec('뱅크 sha256 (기존, 새)', '일치', '매니페스트·sources.json', True)
    # H, s: RT1 저장본
    d = pd.read_csv(O.R1/'DYNAMIC_8RUNS_POSES.csv'); d['f'] = [f'position_{i:05d}.npz' for i in range(len(d))]; J = []; run = []
    for r in ('B', 'C2'): q = d[d.run == r]; h = p0.C/f'rt1_h/dynamic_{r}'; J += [(O.R1/'rt1/trace'/f, y, h/'H_full.npy', h/'H_LoS.npy', i) for i, (f, y) in enumerate(zip(q.f, q.yaw_deg))]; run += [r]*len(q)
    with ProcessPoolExecutor(12, initializer=init, initargs=('old',)) as ex: X = np.array(list(ex.map(h1, J, chunksize=10)))
    rec('RT1 H 상대오차 최대 (전체, 직접파)', f'{X[:, 0].max():.2e}, {X[:, 1].max():.2e}', '<=1e-10', X[:, :2].max() <= 1e-10); v = np.sqrt((X[:, 6:]**2).mean(0)); rec('RT1 s RMS 차 (저장 H 의 fp_obs)', f'{v[0]:.2e}, {v[1]:.2e}', '<=1e-4', v.max() <= 1e-4); rec('RT1 B·Zigzag 자세 수', len(X), '4105', len(X) == 4105)
    # MEASTRAJ: 기존 P0 의 s 대조만. 본 분석에는 쓰지 않는다
    J, run, tt, seen = [], [], [], {}
    for r in ('B', 'C2'):
        q = pd.read_csv(p0.PKG/r/'POSES.csv'); m = pd.read_csv(p0.PKG/r/'RF_MEASUREMENTS.csv').set_index('pose_id').loc[q.pose_id]; run += [r]*len(q); tt += list(m.t_mono_s)
        for w in q.itertuples(): J.append((p0.C/'meastraj/results/trace'/f'position_{seen.setdefault((w.x_m, w.y_m), len(seen)):03d}.npz', w.yaw_deg, p0.PKG/r/'H_full.npy', p0.PKG/r/'H_LoS.npy', w.pose_id))
    with ProcessPoolExecutor(12, initializer=init, initargs=('old',)) as ex: X = np.array(list(ex.map(p0.check, J, chunksize=10)))
    E = pd.read_csv(p0.ROT/'results/rt_drive_epochs.csv.gz'); run, tt = np.array(run), np.array(tt); e2 = []
    for r, nme, w0 in (('B', 'B', 23847.392755777), ('C2', 'Zigzag', 26003.986794037002)): k = run == r; e = E[E.route == nme]; dt = np.abs((tt[k]-w0)[:, None]-e.t.values); j = dt.argmin(1); g = dt.min(1) < 1e-3; e2.append(X[k][g, 2:4]-e[['s_fp_full', 's_fp_LoS']].values[j[g]])
    e2 = np.concatenate(e2); v = np.sqrt((e2**2).mean(0)); rec('MEASTRAJ H 상대오차, 저장 주행표와 s RMS 차', f'{X[:, :2].max():.2e}, {v.max():.2e} (n={len(e2)})', '<=1e-10, <=1e-4', X[:, :2].max() <= 1e-10 and v.max() <= 1e-4)
    # 관측표
    n = {}
    for k, s in (('loop', 'loop'), ('bz', 'bz')):
        a = np.load(bank.CACHE['old']/f'obs_{k}.npz'); b = np.load(V/f'stage2/post/out/{s}/obs.npz'); assert (a['trace_file'] == b['trace_file']).all(); n[k] = len(a['t']); same = np.array_equal(a['tap'], b['tap'][:, :1]) and np.array_equal(a['fail'], b['fail'][:, :1])
        m = max(np.nanmax(np.abs(a[c]/b[c][:, :1]-1)) for c in ('PA', 'PB', 'Pdir_tot')); e = max(np.nanmax(np.abs(a[c]-b[c][:, :1])) for c in ('s', 's_m', 's_p', 's_mod', 'q_mod', 'h_mod')); rec(f'{k} 관측표: 탭·실패 표시, 전력 상대차, s·미분 차', f'{same}, {m:.1e}, {e:.1e}', '같음, <=1e-10', same and m <= 1e-10 and e <= 1e-10)
    rec('Loop 자세 수', n['loop'], '4724', n['loop'] == 4724)
    from common import *
    import f0, gen
    E = pd.read_csv(B/'results/meas_drive_epochs.csv.gz'); rec('직접파 자세 수', len(E), '8474', len(E) == 8474); s = 0
    for r in ROUTES:
        _, _, c = observations(r); u = c[c.in_window & c.s_meas_finite]; s += int(u.rt.sum()); m = u[~u.rt]
        if r == 'B': f = run(r, 'H2'); rec('B 미대응', f"{len(m)}건, 필터 처리 시점 안 {int(np.isin(m.t, f['t']).sum())}건", '1건, 0건', len(m) == 1 and not np.isin(m.t, f['t']).any())
        else: assert not len(m)
    g7 = pd.read_csv(V/'stage4/gen/out/signed_predictions.csv', usecols=lambda c: c in ('route', 't', 't_mono_s', 'txn', 'pose_id', 'gamma_deg', 'model_id', 'operation')); print(list(g7.columns)); key = [c for c in ('route', 'pose_id', 'txn', 't', 't_mono_s') if c in g7]; m = len(g7.drop_duplicates(key)); rec('G7 자세 수 (시각 대응 합, 기존 표)', f'{s}, {m}', '8473', s == 8473 and m == 8473)
    # 새 power 껍데기 = 원본 power
    import importlib.util; sp = importlib.util.spec_from_file_location('gen_orig', V/'stage4/gen/scripts/gen.py'); go = importlib.util.module_from_spec(sp); sp.loader.exec_module(go)
    m = max(np.abs(np.asarray(a, float)-np.asarray(b, float)).max() for r in ROUTES for a, b in zip(gen.power(r, 0), go.power(r, 0))); rec('껍데기 power(A) = 원본 power, 최대차 dB', f'{m:.1e}', '<=1e-9', m <= 1e-9)
    # 대칭
    P = [(t/f, y) for t, q in (O.poses('loop'), O.poses('bz')) for _, z in q.groupby('run') for f, y in list(zip(z.trace_file, z.yaw_deg))[::max(1, len(z)//100)][:100]]
    for k in ('old', 'new'):
        with ProcessPoolExecutor(12, initializer=init, initargs=(k,)) as ex: S = np.array(list(ex.map(sym, P, chunksize=5))).max(0)
        rec(f'{k} 포트 교환 {len(P)}자세: s 부호, ds 부호, 정보량(ds^2) 최대차', f'{S[0]:.1e}, {S[1]:.1e}, {S[2]:.1e}', '<=1e-10 (차분 증폭 포함)', S[:3].max() <= 1e-10); rec(f'{k} γ 회전 = ψ+γ: 전력 상대차, s 차', f'{S[3]:.1e}, {S[4]:.1e}', '<=1e-12', S[3:].max() <= 1e-12)
    # 필터
    ref = json.loads((f0.A/'results/receipt.json').read_text())['runs']; T = ['route,arm,median_rmse_deg,guide,diff_vs_original,gates_equal,ok']; H = {}
    with ProcessPoolExecutor(9) as ex:
        for r, a, p, tr, c in ex.map(f0.one, [(r, a) for r in f0.GUIDE for a in ('H0', 'H1', 'H2')]):
            m = p.head_rmse.median(); R = ref[f'{r}_{a}']; H[r, a] = p.head_rmse.values; g = f0.GUIDE[r][int(a[1])]; ok = abs(m-R['median_heading_rmse_deg']) < 1e-9 and c['gates'] == R['gates_sha256'] and round(m, 2) == g; rec(f'원본 필터 {r} {a} 중앙값, 게이트 해시', f"{m:.6f}, {c['gates'] == R['gates_sha256']}", f"{R['median_heading_rmse_deg']:.6f}, 같음", ok); T.append(f"{r},{a},{m:.12f},{g},{m-R['median_heading_rmse_deg']:.1e},{c['gates'] == R['gates_sha256']},{ok}")
    (RUN/'out/f0.csv').write_text('\n'.join(T))
    for k in ('old', 'new'):
        for r in ROUTES:
            _, _, c = observations(r); z = np.load(bank.CACHE[k]/f"obs_{'loop' if r == 'Loop' else 'bz'}.npz"); i = {f: q for q, f in enumerate(z['trace_file'])}; s0 = np.array([z['s'][i[f], 0, FP] if f else np.nan for f in c.trace_file]); m = inputs(r)['X'][:, 1]; x = s0+(m-s0); w = np.abs(run(r, 'H2', x, station(M4, 0))['rmse']-H[r, 'H2']).max(); rec(f'{k} {r} RT s + 실측 잔차, M0 필터 대 원본 H2 (seed 별 최대차 deg)', f'{w:.1e}', '<=1e-9', w <= 1e-9)
    pd.DataFrame(L).to_csv(RUN/'out/repro.csv', index=False); bad = sum(q['result'] == 'FAIL' for q in L); print('실패', bad); sys.exit(bad > 0)
