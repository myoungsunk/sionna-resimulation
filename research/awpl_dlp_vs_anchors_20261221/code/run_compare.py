"""DR / DR+1R / DR+1R+Dual-LP / DR+2R / DR+3R / DR+4R under controlled conditions (Paper 1 C6 filter, PRIMARY, M4).

What is measured and what is synthetic
  measured   DR input (wheel ds, gyro wz), LiDAR-ICP reference, the real ceiling anchor's range (A1) and the
             dual-LP s (PRIMARY recal) of the two Paper 1 drives (C6 inputs Loop = R30 b_loop3, Zigzag = R13 C2).
  synthetic  ranges of anchors 2..4 (and, in environments E1/E2, also of A1):  z_j = h_r(reference x, y; anchor j) + n_j
             with the C6 range model h_r (b0, b1 fitted on the real anchor) and a noise n_j chosen by the environment.

Environments (range noise n_j; s noise)
  E0 meas   n_j = the real A1 range residual r(t) = z_A1 - h_r(reference) circularly time-shifted per anchor
            (bias, spread, autocorrelation and dropouts of the real anchor are kept). A1 itself = real range.  s = real.
  E1 gauss  zero-mean AR(1) Gaussian, sigma_j = sqrt(V_r(d_j)) from the C6 static-sweep calibration, lag-1 = the
            drive's real residual lag-1. Applied to A1 too.  s = real.
  E2 harsh  n_j = mean(r) + 2 (r_shift - mean(r)) + NLOS bursts (two-state Markov, 20 % of time, mean dwell 10 s,
            +0.3..1.0 m per burst). Applied to A1 too (shift 0).  s = real s + AR(1) Gaussian with sqrt(3) x std of the
            real s residual (total s noise ~2x), lag-1 of the real s residual.

Schedules (RF epoch = one row of the C6 RF table, 0.3 s spacing; ranging epochs = rows that carry a real range, 0.6 s)
  rate    every anchor is ranged at every ranging epoch (per-anchor 1.67 Hz as measured). Air time grows with K.
  budget  one ranging transaction per ranging epoch, anchors round-robin (each anchor 1.67/K Hz). Air time fixed.
Dual-LP variants: s_all = s on every RF epoch as measured (2 transactions per ranging epoch);
                  s_rng = s only on ranging epochs (same transactions as DR+1R).

Layouts (ceiling, same height difference as A1, drive frame): line, stagger, rnd0..rnd7 (nested: K=3 adds one anchor to K=2).
Filter: frozen C6 kernel generalised to K anchors (code/kernel_multi.py), one bias state per anchor, same seeds
10..29 (initial xy sigma 0.1 m, heading sigma 3 deg), same box start, same evaluation epochs for every run.

Usage: python -B code/run_compare.py [--workers 4]
"""
from pathlib import Path
import sys, json, hashlib, argparse, itertools, time
from multiprocessing import Pool
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / 'code')); sys.path.insert(0, str(HERE / 'c6_snapshot' / 'code'))
import kernel_multi as km  # noqa: E402

DRIVES = {'Loop': 0, 'Zigzag': 1}
TABLE_I = {('Loop', 'H0'): 12.67, ('Loop', 'H1'): 40.35, ('Loop', 'H2'): 5.36,
           ('Zigzag', 'H0'): 6.51, ('Zigzag', 'H1'): 5.33, ('Zigzag', 'H2'): 2.03}
A1 = (km.AX1, km.AY1)
CEIL_X = (0.0, 7.0); CEIL_Y = (-0.9, 0.9); MIN_SEP = 1.0; N_RND = 8
LAYOUTS = {'line': [A1, (0.811, 0.0), (5.811, 0.0), (8.311, 0.0)],          # corridor centre line, 2.5 m spacing
           'stagger': [A1, (1.311, 0.9), (5.311, -0.9), (1.311, -0.9)]}   # near the walls (corridor y ~ +/-1.0 m)
NLOS = dict(frac=0.2, dwell_s=10.0, bias=(0.3, 1.0))
OUT = HERE / 'results'


def random_layouts():
    rng = np.random.default_rng(20261221)
    out = {}
    for i in range(N_RND):
        pts = [A1]
        while len(pts) < 4:
            p = (rng.uniform(*CEIL_X), rng.uniform(*CEIL_Y))
            if min(np.hypot(p[0] - q[0], p[1] - q[1]) for q in pts) >= MIN_SEP:
                pts.append(p)
        out[f'rnd{i}'] = pts
    return out


LAYOUTS.update(random_layouts())


def load(drive):
    with np.load(HERE / 'c6_snapshot' / 'inputs' / f'{drive}.npz', allow_pickle=False) as f:
        U, X, Tr, (t0, t1) = f['U'], f['X'], f['Tr'], f['win']
    X = X[(X[:, 0] >= t0) & (X[:, 0] <= t1)]
    t = X[:, 0]
    xr = np.interp(t, Tr[:, 0], Tr[:, 1]); yr = np.interp(t, Tr[:, 0], Tr[:, 2]); pr = np.interp(t, Tr[:, 0], Tr[:, 3])
    rng_ep = np.flatnonzero(np.isfinite(X[:, 2]))                      # ranging epochs (0.6 s)
    h1 = km.hr_anchor(xr, yr, *A1)[0]
    res = X[rng_ep, 2] - h1[rng_ep]                                    # real A1 residual (incl. dropouts)
    ok = (X[rng_ep, 2] > 0.5) & (X[rng_ep, 2] < 15)
    sm = np.isfinite(X[:, 1]); s_res = (X[:, 1] - MODEL.hs(xr, pr)[0])[sm]
    lag1 = lambda v: float(((v[1:] - v.mean()) * (v[:-1] - v.mean())).sum() / ((v - v.mean()) ** 2).sum())
    return dict(U=U, X=X, Tr=Tr, t0=t0, t1=t1, xr=xr, yr=yr, rng_ep=rng_ep, res=res, ok=ok,
                res_mean=float(res[ok].mean()), res_std=float(res[ok].std()), res_lag1=lag1(res[ok]),
                s_std=float(s_res.std()), s_mean=float(s_res.mean()), s_lag1=lag1(s_res),
                dt_rng=float(np.median(np.diff(t[rng_ep]))), dur=float(t1 - t0))


def ar1(n, rho, rng):
    e = np.empty(n); w = rng.standard_normal(n); e[0] = w[0]
    for i in range(1, n):
        e[i] = rho * e[i - 1] + np.sqrt(1 - rho * rho) * w[i]
    return e


def nlos(n, dt, rng):
    p_on = dt / (NLOS['dwell_s'] * (1 - NLOS['frac']) / NLOS['frac']); p_off = dt / NLOS['dwell_s']
    b = np.zeros(n); on = False; val = 0.0
    for i in range(n):
        if on and rng.random() < p_off: on = False
        elif not on and rng.random() < p_on: on = True; val = rng.uniform(*NLOS['bias'])
        b[i] = val if on else 0.0
    return b


def shift_for(drive, layout, j, n):
    if j == 0: return 0
    if layout in ('line', 'stagger'): return j * n // 4
    rng = np.random.default_rng([DRIVES[drive], 7, int(layout[3:]), j])
    return int(rng.integers(n // 6, 5 * n // 6))


def ranges(D, drive, env, layout, real, K, sched):
    """(n_rows, K) range matrix for anchors 0..K-1 of the layout. real = noise realisation index (E1/E2)."""
    n = len(D['rng_ep']); Z = np.full((len(D['X']), K), np.nan)
    for j in range(K):
        ax, ay = LAYOUTS[layout][j]
        h = km.hr_anchor(D['xr'][D['rng_ep']], D['yr'][D['rng_ep']], ax, ay)[0]
        r = np.roll(D['res'], -shift_for(drive, layout, j, n))
        if env == 'E0':
            rok = np.roll(D['ok'], -shift_for(drive, layout, j, n))
            z = D['X'][D['rng_ep'], 2] if j == 0 else np.where(rok, h + r, np.nan)  # real dropouts stay dropouts
        elif env == 'E1':
            d = np.hypot(D['xr'][D['rng_ep']] - ax, D['yr'][D['rng_ep']] - ay)
            sig = np.sqrt(np.interp(d, km.GRID, km.COV['V_r_m2']))
            z = h + sig * ar1(n, D['res_lag1'], np.random.default_rng([DRIVES[drive], 1, real, j]))
        else:  # E2
            rok = np.roll(D['ok'], -shift_for(drive, layout, j, n))
            r2 = D['res_mean'] + 2 * (r - D['res_mean'])
            z = np.where(rok, h + r2 + nlos(n, D['dt_rng'], np.random.default_rng([DRIVES[drive], 2, real, j])), np.nan)
        act = np.ones(n, bool) if sched == 'rate' else (np.arange(n) % K == j)
        Z[D['rng_ep'][act], j] = z[act]
    return Z


def s_series(D, drive, env, real, mode):
    s = D['X'][:, 1].copy()
    if env == 'E2':
        s = s + np.sqrt(3) * D['s_std'] * ar1(len(s), D['s_lag1'], np.random.default_rng([DRIVES[drive], 3, real]))
    if mode == 's_rng':
        m = np.zeros(len(s), bool); m[D['rng_ep']] = True; s[~m] = np.nan
    return s


def job(spec):
    drive, env, layout, real, K, sched, smode = spec
    D = DATA[drive]
    Z = ranges(D, drive, env, layout, real, K, sched) if K else None
    s = s_series(D, drive, env, real, smode) if smode else D['X'][:, 1]
    o = km.run(D['U'], D['Tr'], D['t0'], D['t1'], D['X'][:, 0], s, Z,
               LAYOUTS[layout][:max(K, 1)], MODEL, use_s=bool(smode))
    n_r_slots = int(np.isfinite(Z).sum()) if K else 0
    n_s_only = int(np.isfinite(s).sum() - len(D['rng_ep'])) if smode == 's_all' else 0
    return dict(spec=spec, head=o['head_rmse'], xy=o['xy_rmse'], hp95=o['head_p95'], xyp95=o['xy_p95'],
                acc_r=o['accept_r'], acc_s=o['accept_s'], slots=(n_r_slots + n_s_only) / D['dur'],
                eh_hash=hashlib.sha256(o['eh'].tobytes()).hexdigest()[:16], n_ep=len(o['t']), t_ep=o['t'])


def specs():
    out = []
    for drive in DRIVES:
        out.append((drive, 'E0', 'line', 0, 0, 'rate', None))                     # DR (environment-free)
        for env in ('E0', 'E1', 'E2'):
            reals = [0] if env == 'E0' else range(N_RND)
            for r in reals:
                out.append((drive, env, 'line', r, 1, 'rate', None))              # DR+1R (A1 only)
                out.append((drive, env, 'line', r, 1, 'rate', 's_all'))           # DR+1R+DLP as measured
                out.append((drive, env, 'line', r, 1, 'rate', 's_rng'))           # DR+1R+DLP on range slots
            for lay in LAYOUTS:
                r = int(lay[3:]) if lay.startswith('rnd') else 0
                for K, sched in itertools.product((2, 3, 4), ('rate', 'budget')):
                    out.append((drive, env, lay, r, K, sched, None))
    return out


MODEL = km.StationModel(pd.read_csv(HERE / 'c6_snapshot/calibration/stations_22.csv', float_precision='round_trip'))
DATA = {d: load(d) for d in DRIVES}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--workers', type=int, default=4); a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    jobs = specs()
    # longest first for load balancing
    jobs.sort(key=lambda s: -(4 if s[0] == 'Loop' else 1) * (1 + s[4] * (s[5] == 'rate') + (s[6] is not None)))
    t = time.time()
    with Pool(a.workers) as p:
        res = []
        for i, r in enumerate(p.imap_unordered(job, jobs)):
            res.append(r)
            if i % 25 == 0: print(f'{i + 1}/{len(jobs)}  {time.time() - t:.0f}s', flush=True)
    rows, per = [], []
    t_ref = {}
    for r in res:
        drive, env, lay, real, K, sched, smode = r['spec']
        t_ref.setdefault(drive, r['t_ep'])
        assert np.array_equal(t_ref[drive], r['t_ep']), 'evaluation epochs differ between runs'
        cfg = 'DR' if K == 0 else ('DR+1R+DLP' if smode else f'DR+{K}R')
        base = dict(drive=drive, env=env if K else 'none', config=cfg, n_anchors=K, layout=lay if K >= 2 else ('A1' if K else '-'),
                    realisation=real, schedule=sched if K >= 2 else '-', s_mode=smode or '-')
        rows.append(dict(base, head_rmse_med=np.median(r['head']), head_rmse_q25=np.percentile(r['head'], 25),
                         head_rmse_q75=np.percentile(r['head'], 75), xy_rmse_med=np.median(r['xy']),
                         xy_rmse_q25=np.percentile(r['xy'], 25), xy_rmse_q75=np.percentile(r['xy'], 75),
                         head_p95_med=np.median(r['hp95']), xy_p95_med=np.median(r['xyp95']),
                         mirror_seeds=int((r['head'] > 30).sum()), accept_r=r['acc_r'], accept_s=r['acc_s'],
                         slots_per_s=r['slots'], n_epochs=r['n_ep'], eh_sha16=r['eh_hash']))
        for sd, h, x in zip(km.SEEDS, r['head'], r['xy']):
            per.append(dict(base, seed=sd, head_rmse=h, xy_rmse=x))
    R = pd.DataFrame(rows).sort_values(['drive', 'env', 'n_anchors', 'config', 'layout', 'schedule', 'realisation', 's_mode'])
    # reproduction of C6 Table I (E0: A1 = real range, s = real)
    for drive in DRIVES:
        e0 = R[(R.drive == drive)]
        got = {'H0': e0[e0.config == 'DR'].head_rmse_med.iloc[0],
               'H1': e0[(e0.config == 'DR+1R') & (e0.env == 'E0')].head_rmse_med.iloc[0],
               'H2': e0[(e0.config == 'DR+1R+DLP') & (e0.env == 'E0') & (e0.s_mode == 's_all')].head_rmse_med.iloc[0]}
        for arm, v in got.items():
            assert round(v, 2) == TABLE_I[(drive, arm)], (drive, arm, v)
    R.to_csv(OUT / 'runs.csv', index=False, float_format='%.6g')
    pd.DataFrame(per).to_csv(OUT / 'runs_per_seed.csv', index=False, float_format='%.6g')
    lay = pd.DataFrame([dict(layout=k, anchor=j + 1, x_m=p[0], y_m=p[1]) for k, v in LAYOUTS.items() for j, p in enumerate(v)])
    lay.to_csv(OUT / 'layouts.csv', index=False, float_format='%.4f')
    noise = pd.DataFrame([dict(drive=d, range_res_mean_m=D['res_mean'], range_res_std_m=D['res_std'],
                               range_res_lag1=D['res_lag1'], range_dropouts=int((~D['ok']).sum()), ranging_epochs=len(D['rng_ep']),
                               ranging_dt_s=D['dt_rng'], s_res_mean=D['s_mean'], s_res_std=D['s_std'], s_res_lag1=D['s_lag1'],
                               duration_s=D['dur']) for d, D in DATA.items()])
    noise.to_csv(OUT / 'noise_stats.csv', index=False, float_format='%.6g')
    inp = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((HERE / 'c6_snapshot').rglob('*')) if p.is_file()}
    json.dump(dict(inputs_sha256=inp, n_runs=len(R), table_I_reproduced=True, nlos=NLOS,
                   ceiling=dict(x=CEIL_X, y=CEIL_Y, min_sep_m=MIN_SEP, n_random=N_RND),
                   numpy=np.__version__, pandas=pd.__version__, runtime_s=round(time.time() - t, 1)),
              open(OUT / 'receipt.json', 'w'), indent=1)
    print('done', len(R), 'runs', f'{time.time() - t:.0f}s')


if __name__ == '__main__':
    main()
