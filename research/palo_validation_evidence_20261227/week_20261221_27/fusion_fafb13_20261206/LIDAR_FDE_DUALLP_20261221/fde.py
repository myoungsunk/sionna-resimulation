"""dual-LP (s, range) innovation / NIS check of LiDAR poses. Offline, PC records only, inputs are read-only.
usage: python -IB -X utf8 fde.py <temp dir holding the extracted run_t03020 capture/> <out dir>
Measurement model = the C6 paper baseline, imported unchanged from its release code (ekf.Model, ekf.vt, coefficients.json).
Nothing is fitted here. Pose is treated as known, so innovation variance = R (R_rr, R_ss incl. kappa); dynamic range-bias state b_r = 0."""
import sys, json, gzip, glob
import numpy as np, pandas as pd
from scipy.stats import chi2
sys.dont_write_bytecode = True
F = 'D:/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206'
P = 'C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work'
C6 = P + '/awpl_c6_release_20261217/research/awpl_c6_range_error_20261217'
RECAL = P + '/publish/research/awpl_rxlevel_recal_mw_20261213'
sys.path[:0] = [C6 + '/code', RECAL]
import ekf as c6                                  # paper baseline model + config
from recal import rfb5_results                    # raw tag frame reader
from drive_recal import probe_ports, mw_s         # per-transaction s with the PRIMARY power correction
T03, OUT = sys.argv[1], sys.argv[2]
COV = c6.CONFIG['covariance']
M = c6.Model(pd.read_csv(C6 + '/calibration/stations_22.csv', float_precision='round_trip'))
RSS, RRR = COV['kappa_s'] * np.array(COV['V_s']), COV['kappa_r'] * np.array(COV['V_r_m2'])
MAP_ANCHOR = c6.CONFIG['geometry']['map_anchor_m']
NS, CH, BINS = (1, 5, 10, 20, 50), ('joint', 's', 'r'), (('0-1.5', 0, 1.5), ('1.5-2.5', 1.5, 2.5), ('>=2.5', 2.5, 99))
wrap = c6.wrap


def nis(u, dy, psi, s, r):
    """u, dy = position relative to the anchor floor point (m), psi rad. Returns innovations, NIS per channel, horizontal distance."""
    x, y = u + c6.AXd, dy + c6.AYd
    r = np.where((r > .5) & (r < 15), r, np.nan)        # same range gate as the filter
    vs, vr = s - M.hs(x, psi)[0], r - M.hr(x, y)[0]
    return vs, vr, vs ** 2 / c6.vt(x, y, RSS), vr ** 2 / c6.vt(x, y, RRR), np.hypot(u, dy)


def windows(ns, nr):
    """{(channel, N): (sum of NIS over the last N packets, summed dof)}; first N-1 packets are nan."""
    out = {}
    for ch, parts in (('joint', (ns, nr)), ('s', (ns,)), ('r', (nr,))):
        v = np.cumsum(np.r_[0, sum(np.nan_to_num(p) for p in parts)]); d = np.cumsum(np.r_[0, sum(np.isfinite(p) for p in parts)])
        for N in NS:
            T, D = np.full(len(ns), np.nan), np.zeros(len(ns))
            T[N - 1:], D[N - 1:] = v[N:] - v[:-N], d[N:] - d[:-N]
            T[D == 0] = np.nan
            out[ch, N] = (T, D)
    return out


def alarms(W, emp):
    """{(channel, N, thr): bool}; chi2 = chi-square 99% at the window dof, emp = 99% quantile of clean T/dof."""
    out = {}
    for (ch, N), (T, D) in W.items():
        out[ch, N, 'chi2'] = T > chi2.ppf(.99, np.maximum(D, 1))
        out[ch, N, 'emp'] = T / np.maximum(D, 1) > emp[ch, N]
    return out


def quant(W): return {k: np.nanquantile(T / np.maximum(D, 1), .99) for k, (T, D) in W.items()}


# ---------- drive data: RF packets as the paper filter saw them + map-referenced LiDAR pose ----------
def load(route):
    z = np.load(C6 + f'/inputs/{route}.npz'); X, Tr, (t0, t1) = z['X'], z['Tr'], z['win']
    X = X[(X[:, 0] >= t0) & (X[:, 0] <= t1)]; t = X[:, 0]
    pu, pdy, pps = np.interp(t, Tr[:, 0], Tr[:, 1]) - c6.AXd, np.interp(t, Tr[:, 0], Tr[:, 2]) - c6.AYd, np.interp(t, Tr[:, 0], Tr[:, 3])
    if route == 'Loop':   # mapref rescoring track (12-03 map frame) instead of the paper's own map ICP
        tr = json.load(gzip.open(F + '/MAP_REFERENCE_R30_20261214/results/tracks/track_b_loop3.json.gz'))['track']
        tt = np.array([q['t_mono'] for q in tr]); mp = np.array([q['map'] for q in tr])
        u, dy, psi = np.interp(t, tt, mp[:, 0]) - MAP_ANCHOR[0], np.interp(t, tt, mp[:, 1]) - MAP_ANCHOR[1], np.interp(t, tt, np.unwrap(mp[:, 2]))
        print(f'Loop mapref vs paper reference at RF times: du med {np.median(u - pu):+.4f} rms {np.sqrt(np.mean((u - pu) ** 2)):.4f} m, '
              f'ddy med {np.median(dy - pdy):+.4f} rms {np.sqrt(np.mean((dy - pdy) ** 2)):.4f} m, dyaw rms {np.degrees(np.sqrt(np.mean(wrap(psi - pps) ** 2))):.3f} deg')
    else:                 # no mapref rescoring exists for C2; the paper's mapicp.py track (Zigzag.npz Tr) is used
        u, dy, psi = pu, pdy, pps
    return dict(t=t, s=X[:, 1], r=X[:, 2], u=u, dy=dy, psi=psi, paper=(pu, pdy, pps))


def baseline(route, d, rows):
    for ref, (u, dy, psi) in (('used', (d['u'], d['dy'], d['psi'])), ('paper_Tr', d['paper'])):
        vs, vr, ns, nr, dist = nis(u, dy, psi, d['s'], d['r'])
        sel = [('all', np.ones(len(u), bool))] + [('d ' + n, (dist >= a) & (dist < b)) for n, a, b in BINS] + \
              [('|u| ' + n, c6.zidx(u) == i) for i, n in enumerate(('near<0.8', 'mid0.8-2', 'far>=2'))]
        for name, m in sel:
            a, b = vs[m & np.isfinite(vs)], vr[m & np.isfinite(vr)]
            lag = lambda v: float(np.corrcoef(v[:-1], v[1:])[0, 1]) if len(v) > 3 else np.nan
            rows.append(dict(route=route, reference=ref, subset=name, n_s=len(a), s_innov_mean=a.mean() if len(a) else np.nan, s_innov_rms=np.sqrt((a ** 2).mean()) if len(a) else np.nan,
                             s_lag1=lag(a), NIS_s_mean=np.nanmean(ns[m]) if len(a) else np.nan, n_r=len(b), r_innov_mean_m=b.mean() if len(b) else np.nan,
                             r_innov_rms_m=np.sqrt((b ** 2).mean()) if len(b) else np.nan, r_lag1=lag(b), NIS_r_mean=np.nanmean(nr[m]) if len(b) else np.nan))


# ---------- test 2: injection ----------
CONDS = [('x_step', v, 'm') for v in (.2, .5, 1.)] + [('heading_step', v, 'deg') for v in (2, 5, 10, 15)] + [('x_drift', v, 'cm/s') for v in (1, 5)]
HORIZON = 60.


def inject(route, d, emp, rng, trials):
    t = d['t']; clean = alarms(windows(*nis(d['u'], d['dy'], d['psi'], d['s'], d['r'])[2:4]), emp)
    dist = np.hypot(d['u'], d['dy']); ok = t <= t[-1] - HORIZON
    onsets = [('all', k) for k in rng.choice(np.flatnonzero(ok), 100, replace=False)]
    for n, a, b in BINS:
        c = np.flatnonzero(ok & (dist >= a) & (dist < b))
        if len(c) >= 15: onsets += [(n, k) for k in rng.choice(c, min(40, len(c)), replace=False)]   # Zigzag >=2.5 m has only 19 usable onsets
    for kind, val, unit in CONDS:
        for b, k0 in onsets:
            sg = rng.choice((-1., 1.)); on = np.arange(len(t)) >= k0; el = np.where(on, t - t[k0], 0.)
            du = sg * val * on if kind == 'x_step' else sg * val / 100 * el if kind == 'x_drift' else 0.
            dp = sg * np.radians(val) * on if kind == 'heading_step' else 0.
            A = alarms(windows(*nis(d['u'] + du, d['dy'], d['psi'] + dp, d['s'], d['r'])[2:4]), emp)
            for key, a in A.items():
                new = np.flatnonzero(a & ~clean[key] & on & (el <= HORIZON))   # alarms the clean run does not have
                delay = el[new[0]] if len(new) else np.nan
                trials.append((route, kind, val, unit, b, *key, delay, abs(val) / 100 * delay if kind == 'x_drift' else np.nan))


def far(route, d, emp_self, emp_other, rows):
    vs, vr, ns, nr, dist = nis(d['u'], d['dy'], d['psi'], d['s'], d['r']); W = windows(ns, nr)
    sets = {'chi2': alarms(W, emp_self), 'emp_self': alarms(W, emp_self), 'emp_other_route': alarms(W, emp_other)}
    for label, A in sets.items():
        for (ch, N, thr), a in A.items():
            if (thr == 'chi2') != (label == 'chi2'): continue
            v = np.isfinite(W[ch, N][0])
            for n, m in [('all', v)] + [(n, v & (dist >= lo) & (dist < hi)) for n, lo, hi in BINS]:
                rows.append(dict(route=route, dist_bin=n, channel=ch, N=N, threshold=label, n_windows=int(m.sum()), false_alarm_rate=a[m].mean() if m.any() else np.nan))


# ---------- test 1: 12-20 03-020 teach ----------
def t03020(emp, baseline_only=False):
    cap = T03 + '/run_t03020/F6_execute_E1/collection/capture'
    start = json.load(open(T03 + '/run_t03020/route_request.json'))['plan']['site']['pose']      # run start pose in the 12-03 map
    assert start[2] == 0.0
    L = json.load(open(cap + '/rf_location_labels.json'))['rows']
    ev = {}
    for f in sorted(glob.glob(cap + '/rf_stream/route_001/route_*/point_0001/attempt_01/tag_raw.rfb5')):
        ev.update({e['txn']: e for e in rfb5_results(open(f, 'rb').read())})
    rows = []
    for q in L:
        e = ev.get(int(q['identity']['txn']), {}); ports = probe_ports(e) if e.get('ok') is True else None
        full = ports and all(np.isfinite(x.get('rx_dbm_uncorrected') or np.nan) for v in ports.values() for x in v)
        li = q.get('lidar') or {}; xy = li.get('projected_xy_m') or [np.nan, np.nan]; od = q['odom']['corrected_odom']
        rows.append(dict(txn=int(q['identity']['txn']), t_mono=int(q['identity']['t_begin_mono_ns']) / 1e9, status=q['status'], lidar_rank=li.get('observed_rank', -1),
                         leg=q['identity']['pair_leg'], s=mw_s(ports, 'PRIMARY') if full else np.nan,
                         range_m=e.get('range_direct_m') if (e.get('ok') is True and e.get('pair_leg') == 'A' and e.get('range_direct_m') is not None) else np.nan,
                         lidar_x=xy[0], lidar_y=xy[1], lidar_yaw=li.get('heading_rad', np.nan), odom_x=od[0], odom_y=od[1], odom_yaw=od[2]))
    D = pd.DataFrame(rows); D['t_s'] = D.t_mono - D.t_mono.iloc[0]
    D['gap_xy_m'] = np.hypot(D.lidar_x - D.odom_x, D.lidar_y - D.odom_y)
    for src in ('lidar', 'odom'):
        u, dy = D[src + '_x'] + start[0] - MAP_ANCHOR[0], D[src + '_y'] + start[1] - MAP_ANCHOR[1]
        vs, vr, ns, nr, dist = nis(u.values, dy.values, D[src + '_yaw'].values, D.s.values, D.range_m.values)
        ns, nr = np.where(np.isfinite(u), ns, np.nan), np.where(np.isfinite(u), nr, np.nan)
        D[src + '_u'], D[src + '_dy'], D[src + '_dist'] = u, dy, dist
        D[src + '_innov_s'], D[src + '_innov_r'], D[src + '_NIS_s'], D[src + '_NIS_r'] = vs, vr, ns, nr
        D[src + '_in_station_grid'] = (u > M.dx[0]) & (u < M.dx[-1])
        W = windows(ns, nr); A = alarms(W, emp)
        for N in NS:
            T, Dof = W['joint', N]
            D[f'{src}_T{N}'], D[f'{src}_dof{N}'] = T, Dof
            D[f'{src}_alarm{N}_chi2'], D[f'{src}_alarm{N}_emp'] = A['joint', N, 'chi2'], A['joint', N, 'emp']
    D.to_csv(OUT + '/t03020_packets.csv', index=False, float_format='%.6g')
    r1 = D.lidar_rank == 1   # label x is the projection onto the observed direction, i.e. about 0 in the run frame, not a position
    seg = {'rank2 (LiDAR x,y 관측)': D.lidar_rank == 2, 'rank1 전체 (LiDAR x 미관측, 라벨 x는 0 근처)': r1,
           'rank1, odom 기준 anchor x >= 2 m (라벨 위치가 anchor 반대편 거의 같은 거리)': r1 & (D.odom_x + start[0] - MAP_ANCHOR[0] >= 2),
           'rank1, odom 기준 anchor x < 2 m': r1 & (D.odom_x + start[0] - MAP_ANCHOR[0] < 2), 'ODOM_ONLY': D.lidar_rank == -1}
    S = []
    for name, m in seg.items():
        for src in ('lidar', 'odom'):
            g = D[m]
            if src == 'lidar' and not np.isfinite(g.lidar_x).any(): continue
            S.append(dict(segment=name, pose=src, rows=len(g), t_first_s=g.t_s.min(), t_last_s=g.t_s.max(), u_min=g[src + '_u'].min(), u_max=g[src + '_u'].max(),
                          rows_in_station_grid=int(g[src + '_in_station_grid'].sum()), dist_min=g[src + '_dist'].min(), dist_max=g[src + '_dist'].max(), gap_xy_median_m=g.gap_xy_m.median(),
                          n_s=int(g[src + '_NIS_s'].notna().sum()), innov_s_mean=g[src + '_innov_s'].mean(), innov_s_rms=np.sqrt((g[src + '_innov_s'] ** 2).mean()), NIS_s_mean=g[src + '_NIS_s'].mean(),
                          n_r=int(g[src + '_NIS_r'].notna().sum()), innov_r_mean_m=g[src + '_innov_r'].mean(), innov_r_rms_m=np.sqrt((g[src + '_innov_r'] ** 2).mean()), NIS_r_mean=g[src + '_NIS_r'].mean(),
                          **{f'alarm_frac_N{N}_{th}': g[f'{src}_alarm{N}_{th}'].mean() for N in NS for th in ('chi2', 'emp')}))
    pd.DataFrame(S).to_csv(OUT + '/t03020_segments.csv', index=False, float_format='%.4g')
    plot(D, emp)
    return D


def plot(D, emp):
    import matplotlib, matplotlib.ticker; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'Malgun Gothic', 'axes.unicode_minus': False, 'font.size': 9})
    cl, co = '#257de0', '#f47230'
    fig, ax = plt.subplots(4, 1, figsize=(12, 12), sharex=True)
    for a in ax:
        for v in D.t_s[D.lidar_rank == 1]: a.axvspan(v - .15, v + .15, color='#e4e4e4', lw=0, zorder=0)
        a.grid(color='#efefef')
    ax[0].plot(D.t_s, D.lidar_u, '.', ms=3, color=cl, label='라벨의 LiDAR 위치 (projected_xy_m)'); ax[0].plot(D.t_s, D.odom_u, '.', ms=3, color=co, label='corrected odom')
    for v in (M.dx[0], M.dx[-1]): ax[0].axhline(v, color='#888', ls=':', lw=1)
    ax[0].set_ylabel('anchor 기준 x [m]'); ax[0].legend(loc='upper left', ncol=2, frameon=False)
    ax[0].set_title('12-20 03-020 teach (run_t03020): 위치 두 가지를 넣었을 때의 dual-LP NIS. 회색 = LiDAR가 x를 관측하지 못한 행(rank 1). 점선 = station 표 범위', loc='left')
    for src, c, lab in (('lidar', cl, 'LiDAR 위치'), ('odom', co, 'corrected odom')):
        ax[1].plot(D.t_s, D[src + '_innov_r'], '.', ms=3, color=c, label=lab)
        ax[2].plot(D.t_s, D[src + '_innov_s'], '.', ms=3, color=c, label=lab)
        ax[3].plot(D.t_s, D[src + '_T10'] / D[src + '_dof10'].clip(lower=1), '-', lw=1.2, color=c, label=lab + ' (10패킷 창, NIS 합 / 자유도)')
    ax[1].set_ylabel('range innovation [m]'); ax[2].set_ylabel('s innovation'); ax[1].axhline(0, color='#888', lw=.8); ax[2].axhline(0, color='#888', lw=.8)
    ax[3].plot(D.t_s, chi2.ppf(.99, D.odom_dof10.clip(lower=1)) / D.odom_dof10.clip(lower=1), color='#191919', lw=1, ls='--', label='chi-square 99% 문턱')
    ax[3].axhline(emp['joint', 10], color='#191919', lw=1, ls='-.', label='정상 구간(Loop+Zigzag) 99% 분위수 문턱')
    ax[3].set_yscale('log'); ax[3].yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:g}')); ax[3].set_ylabel('NIS / 자유도 (N=10)'); ax[3].set_xlabel('첫 RF 행부터의 시간 [s]'); ax[3].legend(loc='upper left', ncol=2, frameon=False)
    ax[1].legend(loc='upper left', ncol=2, frameon=False)
    fig.tight_layout(); fig.savefig(OUT + '/t03020_nis_vs_time.png', dpi=140, facecolor='white')


def check_s_pipeline(d):
    """Self-check: the raw -> s(PRIMARY) path used for 03-020 reproduces the paper's Loop input from the b_loop3 raw frames."""
    rs = F + '/R30_RAW_UPLOAD_20261214/stage/b_loop3_rf/collection/capture/rf_stream'
    ev = {}
    for f in [glob.glob(rs + '/route_001/route_*/point_0001/attempt_01/tag_raw.rfb5')[0]] + sorted(glob.glob(rs + '/route_001.piece_*/tag_raw.rfb5')):
        ev.update({e['txn']: e for e in rfb5_results(open(f, 'rb').read())})
    z = np.load(C6 + '/inputs/Loop.npz'); ds, dr, n = [], [], 0
    for txn, (_, s, r) in zip(z['txn'], z['X']):
        e = ev[int(txn)]; ports = probe_ports(e)
        if np.isfinite(s): ds.append(abs(mw_s(ports, 'PRIMARY') - s)); n += 1
        if np.isfinite(r): dr.append(abs(e['range_direct_m'] - r))
    assert max(ds) < 1e-6 and max(dr) < 1e-9, (max(ds), max(dr))
    print(f'raw->s/range self-check on b_loop3: {n} s values max diff {max(ds):.1e}, {len(dr)} ranges max diff {max(dr):.1e}')


if __name__ == '__main__':
    rng = np.random.default_rng(20261221)
    data = {r: load(r) for r in ('Loop', 'Zigzag')}
    check_s_pipeline(data['Loop'])
    rows = []
    for r, d in data.items(): baseline(r, d, rows)
    pd.DataFrame(rows).to_csv(OUT + '/baseline_innovation_check.csv', index=False, float_format='%.5g')
    W = {r: windows(*nis(d['u'], d['dy'], d['psi'], d['s'], d['r'])[2:4]) for r, d in data.items()}
    emp = {r: quant(w) for r, w in W.items()}
    pooled = {k: np.nanquantile(np.r_[tuple(W[r][k][0] / np.maximum(W[r][k][1], 1) for r in W)], .99) for k in W['Loop']}
    pd.DataFrame([dict(route=r, channel=k[0], N=k[1], emp99_NIS_per_dof=v) for r, e in {**emp, 'pooled': pooled}.items() for k, v in e.items()]
                 ).to_csv(OUT + '/empirical_thresholds.csv', index=False, float_format='%.5g')
    rows = []
    far('Loop', data['Loop'], emp['Loop'], emp['Zigzag'], rows); far('Zigzag', data['Zigzag'], emp['Zigzag'], emp['Loop'], rows)
    pd.DataFrame(rows).to_csv(OUT + '/false_alarm_rates.csv', index=False, float_format='%.5g')
    trials = []
    for r, d in data.items(): inject(r, d, emp[r], rng, trials)
    T = pd.DataFrame(trials, columns='route kind value unit dist_bin channel N threshold delay_s drift_error_at_detect_m'.split())
    T = pd.concat([T, T.assign(route='Both')])
    g = T.groupby('route kind value unit dist_bin channel N threshold'.split(), sort=False)
    R = g.agg(trials=('delay_s', 'size'), detect_rate_60s=('delay_s', lambda v: v.notna().mean()), detect_rate_10s=('delay_s', lambda v: (v <= 10).mean()),
              delay_median_s=('delay_s', 'median'), delay_p90_s=('delay_s', lambda v: v.quantile(.9)), drift_error_at_detect_median_m=('drift_error_at_detect_m', 'median')).reset_index()
    R.to_csv(OUT + '/detection_table.csv', index=False, float_format='%.4g')
    FA = pd.read_csv(OUT + '/false_alarm_rates.csv')
    with open(OUT + '/detection_table_KO.md', 'w', encoding='utf8', newline='\n') as f:
        f.write('# 조건별 감지율 / 감지 지연 (joint = s + range, 두 주행 합침)\n\n칸 = 60 s 안 감지율 % (감지된 경우의 지연 중앙값 s). 시험 수는 detection_table.csv의 trials.\n')
        for th, name in (('chi2', 'chi-square 99% 문턱'), ('emp', '정상 구간 NIS 99% 분위수 문턱 (같은 주행에서 구함)')):
            f.write(f'\n## {name}\n\n| 오류 | anchor 수평 거리 | 시험 수 | ' + ' | '.join(f'N={N}' for N in NS) + ' |\n|---|---|--:|' + '--:|' * len(NS) + '\n')
            q = R[(R.route == 'Both') & (R.channel == 'joint') & (R.threshold == th)]
            for (kind, val, unit, b), g in q.groupby(['kind', 'value', 'unit', 'dist_bin'], sort=False):
                g = g.set_index('N'); cell = lambda N: f"{100 * g.detect_rate_60s[N]:.0f}" + (f" ({g.delay_median_s[N]:.1f})" if g.detect_rate_60s[N] > 0 else '')
                f.write(f"| {kind} {val:g} {unit} | {b} | {g.trials.iloc[0]} | " + ' | '.join(cell(N) for N in NS) + ' |\n')
        f.write('\n# 정상 구간 오경보율 % (주입 없음, joint)\n\n| 주행 | 문턱 | anchor 수평 거리 | ' + ' | '.join(f'N={N}' for N in NS) + ' |\n|---|---|---|' + '--:|' * len(NS) + '\n')
        for (r, th, b), g in FA[FA.channel == 'joint'].groupby(['route', 'threshold', 'dist_bin'], sort=False):
            g = g.set_index('N'); f.write(f'| {r} | {th} | {b} ({g.n_windows[1]}패킷) | ' + ' | '.join(f'{100 * g.false_alarm_rate[N]:.2f}' for N in NS) + ' |\n')
    t03020(pooled)
    print('done')
