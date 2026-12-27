"""P0: 0도 재현. 인자 rt1 | meastraj. H(4채널, 전 자세)와 첫 경로 s 를 저장본과 대조한다."""
from rtpost import *
import ast, json
C = POST/'cache'; PKG = REPO/'artifacts/F6_RF_PACKAGE_MEASTRAJ_20261212'; ROT = V/'stage0/src/repo/research/awpl_rotation_info_20261221'
REF = {}

def original_fp():
    """rt_drive.py 의 fp_obs 원문을 그대로 실행 (모듈 전체는 원격 경로를 읽어 import 할 수 없다)."""
    t = ast.parse((ROT/'code/rt_drive.py').read_text(encoding='utf-8')); ns = dict(np=np, NP=1028, win=np.hanning(257))
    exec(compile(ast.Module([n for n in t.body if isinstance(n, ast.FunctionDef) and n.name == 'fp_obs'], []), 'rt_drive.py', 'exec'), ns); return ns['fp_obs']

def check(job):
    path, yaw, full, los, row = job
    for p in (full, los):
        if p not in REF: a = np.load(p, mmap_mode='r'); REF[p] = a[0] if a.ndim == 5 else a     # rt_cache 의 첫 축은 앵커 회전 alpha = 0, 45, 90 deg
    H = channel(segments(path, G['bins']), G['banks'], [rz(yaw)@rz(0)], 257, (0, 1))[0]; rel = lambda a, b: np.linalg.norm(a-b)/np.linalg.norm(b)
    a, b, i = fp_obs(H[..., 0]); f = original_fp(); s = (b-a)/(a+b)
    return rel(H[1], REF[full][row]), rel(H[0], REF[los][row]), s[1], s[0], abs(s[1]-f(H[None, 1])[0]), abs(s[0]-f(H[None, 0])[0])

if __name__ == '__main__':
    src = sys.argv[1]; rows = []
    if src == 'rt1':
        T = REPO/'research/pol_heading_causal_20261221/P4/server_trace'; d = pd.read_csv(T/'DYNAMIC_8RUNS_POSES.csv'); d['f'] = [f'position_{i:05d}.npz' for i in range(len(d))]; tr = T/'rt1/trace'
        for r in ('B', 'C2'):
            h = C/f'rt1_h/dynamic_{r}'; k = d[d.run == r]; p = pd.read_csv(h/'POSES.csv'); assert len(p) == len(k); print(r, 'pose columns', list(p.columns)[:12])
            yc = [c for c in p if 'yaw' in c and 'deg' in c][0]; print('yaw diff', abs(p[yc].values-k.yaw_deg.values).max())
            rows += [(tr/f, y, h/'H_full.npy', h/'H_LoS.npy', j) for j, (f, y) in enumerate(zip(k.f, k.yaw_deg))]
        run = np.repeat(['B', 'C2'], [(d.run == r).sum() for r in ('B', 'C2')]); t = pd.concat([d[d.run == r] for r in ('B', 'C2')]).t_mono_s.values
    else:
        tr = C/'meastraj/results/trace'; seen = {}; run, t = [], []
        for r in ('B', 'C2'):
            p = pd.read_csv(PKG/r/'POSES.csv'); m = pd.read_csv(PKG/r/'RF_MEASUREMENTS.csv').set_index('pose_id').loc[p.pose_id]; run += [r]*len(p); t += list(m.t_mono_s)
            for q in p.itertuples(): rows.append((tr/f'position_{seen.setdefault((q.x_m, q.y_m), len(seen)):03d}.npz', q.yaw_deg, PKG/r/'H_full.npy', PKG/r/'H_LoS.npy', q.pose_id))
        run, t = np.array(run), np.array(t)
    with ProcessPoolExecutor(6, initializer=init, initargs=(257,)) as ex: X = np.array(list(ex.map(check, rows, chunksize=10)))
    o = pd.DataFrame(X, columns=['relH_full', 'relH_LoS', 's_full', 's_LoS', 'fp_vs_orig_full', 'fp_vs_orig_LoS']); o.insert(0, 't_mono_s', t); o.insert(0, 'run', run)
    E = pd.read_csv(ROT/'results/rt_drive_epochs.csv.gz'); WIN = {'B': 23847.392755777, 'C2': 26003.986794037002}; o['s_full_saved'] = o['s_LoS_saved'] = np.nan
    for r, n in (('B', 'B'), ('C2', 'Zigzag')):
        k = np.flatnonzero(o.run == r); e = E[E.route == n]; dt = abs((o.t_mono_s.values[k]-WIN[r])[:, None]-e.t.values); j = dt.argmin(1); ok = dt[np.arange(len(k)), j] < 1e-3
        o.loc[k[ok], ['s_full_saved', 's_LoS_saved']] = e[['s_fp_full', 's_fp_LoS']].values[j[ok]]
    o.to_csv(POST/f'out/p0_{src}.csv.gz', index=False, float_format='%.10g'); rms = lambda v: float(np.sqrt(np.nanmean(v**2)))
    res = {r: dict(n=len(g), relH_full_max=g.relH_full.max(), relH_LoS_max=g.relH_LoS.max(), fp_vs_orig_max=float(g[['fp_vs_orig_full', 'fp_vs_orig_LoS']].max().max()), n_vs_epochs=int(g.s_full_saved.notna().sum()),
                   s_full_rms=rms(g.s_full-g.s_full_saved), s_LoS_rms=rms(g.s_LoS-g.s_LoS_saved), s_full_maxabs=float((g.s_full-g.s_full_saved).abs().max())) for r, g in o.groupby('run')}
    print(json.dumps(res, indent=1)); (POST/f'out/p0_{src}.json').write_text(json.dumps(res, indent=1))
    sys.exit(0 if all(v['relH_full_max'] <= 1e-10 and v['relH_LoS_max'] <= 1e-10 for v in res.values()) else 1)
