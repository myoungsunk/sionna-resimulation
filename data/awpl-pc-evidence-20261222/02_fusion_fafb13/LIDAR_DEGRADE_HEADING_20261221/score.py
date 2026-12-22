# Heading error of the degraded-LiDAR tracks against the 12-03 map reference, and against the dual-LP H2 error series.
# usage: python -B score.py   (reads tracks/, writes the CSVs, the table and the figure next to this file)
import glob, gzip, json, os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from run import F, PAPER_WORK, STAGE, CONDS, SINGLE

HERE = os.path.dirname(os.path.abspath(__file__))
PAPER = PAPER_WORK + r'\awpl_c6_release_20261217\research\awpl_c6_range_error_20261217'
wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi
wq = lambda mask, w: float((w * mask).sum() / w.sum())


def reference(route):
    """H2 epoch times, reference yaw there, H2 |heading error| (deg, epochs x seeds), yaw offset of the raw track."""
    s = np.load(PAPER + rf'\results\series\kr716_{route}_H2.npz')
    Tr = np.load(PAPER + rf'\inputs\{route}.npz')['Tr']
    t, tr_yaw = s['t'], np.interp(s['t'], Tr[:, 0], Tr[:, 3])
    assert abs(np.median(np.sqrt((s['h'] ** 2).mean(0))) - dict(Loop=5.361, Zigzag=2.0315)[route]) < 1e-3   # Table I
    if route == 'Loop':      # reference = the mapref rescoring track; the paper scored H2 against a slightly different map ICP
        tr = json.load(gzip.open(os.path.join(F, 'MAP_REFERENCE_R30_20261214', 'results', 'tracks', 'track_b_loop3.json.gz')))['track']
        ref = np.interp(t, [r['t_mono'] for r in tr], np.unwrap([r['ref'][2] for r in tr]))
        h2 = np.degrees(wrap(np.radians(s['h']) + (tr_yaw - ref)[:, None]))
        return t, ref, h2, 0., s['h']
    D = pd.read_pickle(STAGE + r'\work\mapicp_C2.pkl')        # reference = mapicp yaw minus the paper's constant frame offset
    d = wrap(np.interp(Tr[:, 0], D.t, np.unwrap(D.myaw.values)) - Tr[:, 3])
    assert np.ptp(d) < 1e-9
    return t, tr_yaw, s['h'], float(np.median(d)), s['h']


def main():
    rows, series = [], {}
    for route in ('Loop', 'Zigzag'):
        t, ref, h2, off, h2_paper = reference(route)
        w, a2 = np.gradient(t), np.abs(h2)
        h2med = np.median(a2, 1)
        rows.append(dict(route=route, cond='dualLP_H2', mode='-', seed=-1, rms=float(np.median(np.sqrt((h2 ** 2).mean(0)))),
                         med_abs=float(np.median(a2)), p95_abs=float(np.percentile(a2, 95)), max_abs=float(a2.max()),
                         rms_vs_paper_ref=float(np.median(np.sqrt((h2_paper ** 2).mean(0))))))
        ser = {'t_mono_s': t, 'H2_abs_err_seed_median_deg': h2med}
        for p in sorted(glob.glob(os.path.join(HERE, 'tracks', route + '__*.npz'))):
            _, cond, mode, seed = os.path.basename(p)[:-4].split('__')
            z = np.load(p)
            e = np.degrees(wrap(np.interp(t, z['t'], np.unwrap(z['yaw'])) - off - ref))
            a = np.abs(e)
            inwin = (z['t'] >= t[0]) & (z['t'] <= t[-1])
            rows.append(dict(route=route, cond=cond, mode=mode, seed=int(seed[1:]), rms=float(np.sqrt((e ** 2).mean())),
                             med_abs=float(np.median(a)), p95_abs=float(np.percentile(a, 95)), max_abs=float(a.max()),
                             frac_time_gt_H2=wq(a > h2med, w), frac_time_gt_H2_perseed=float(np.mean([wq(a > a2[:, k], w) for k in range(a2.shape[1])])),
                             frac_time_gt_5deg=wq(a > 5, w), fit_frac=float(z['fit'][inwin].mean()), scans=int(inwin.sum())))
            if seed == 's0':
                ser[f'{cond}__{mode}_err_deg'] = e
        series[route] = pd.DataFrame(ser)
        series[route].to_csv(os.path.join(HERE, f'heading_error_timeseries_{route}.csv.gz'), index=False, float_format='%.4f')
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(HERE, 'per_run.csv'), index=False, float_format='%.5f')
    base = R[R.cond == 'base'].set_index('route')
    assert base.rms['Zigzag'] < .02 and base.rms['Loop'] < .05, base.rms      # the undegraded rerun reproduces the reference
    m = ['rms', 'med_abs', 'p95_abs', 'max_abs', 'frac_time_gt_H2', 'frac_time_gt_H2_perseed', 'frac_time_gt_5deg', 'fit_frac']
    g = R.groupby(['route', 'cond', 'mode'], sort=False)
    T = g[m].median().join(g.rms.max().rename('rms_worst_seed')).join(g.size().rename('n_seeds')).reset_index()
    order = {k: i for i, k in enumerate(['dualLP_H2', *CONDS])}
    T = T.sort_values(['route', 'cond', 'mode'], key=lambda c: c.map(order) if c.name == 'cond' else c, kind='stable')
    T.to_csv(os.path.join(HERE, 'table_conditions.csv'), index=False, float_format='%.4f')
    with open(os.path.join(HERE, 'table_conditions_KO.md'), 'w', encoding='utf8') as f:
        f.write('| 주행 | 조건 | 방식 | seed 수 | RMS ° | 중앙값 ° | p95 ° | 최대 ° | H2보다 큰 시간 비율 | 5° 넘는 시간 비율 | 정합 성공 비율 |\n|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|\n')
        for r in T.itertuples():
            pc = lambda v: '-' if np.isnan(v) else f'{100 * v:.1f}%'
            f.write(f'| {r.route} | {r.cond} | {r.mode} | {r.n_seeds} | {r.rms:.2f} | {r.med_abs:.2f} | {r.p95_abs:.2f} | {r.max_abs:.1f} | '
                    f'{pc(r.frac_time_gt_H2)} | {pc(r.frac_time_gt_5deg)} | {pc(r.fit_frac)} |\n')
    figure(T)
    print(T.to_string(index=False, float_format=lambda v: f'{v:.3f}'))


def figure(T):
    plt.rcParams['font.family'] = 'Malgun Gothic'
    plt.rcParams['axes.unicode_minus'] = False
    panels = [('빔 수 (1/k)', ['base', 'beam2', 'beam4', 'beam8', 'beam16'], ['1', '1/2', '1/4', '1/8', '1/16']),
              ('시야각', ['base', 'fovL', 'fovR', 'fovF60'], ['전체', '좌 가림', '우 가림', '전방±60°']),
              ('거리 잡음 σ (cm)', ['base', 'sig02', 'sig05', 'sig10'], ['0', '2', '5', '10']),
              ('스캔 간격 (배)', ['base', 'skip2', 'skip4', 'skip8'], ['1', '2', '4', '8']),
              ('조합', [k for k in CONDS if k not in SINGLE], ['c1', 'c2', 'c3', 'c4', 'c5', 'c6'])]
    fig, ax = plt.subplots(2, 5, figsize=(19, 7.5), sharey=True)
    for i, route in enumerate(('Loop', 'Zigzag')):
        Q = T[T.route == route].set_index(['cond', 'mode'])
        h2 = Q.rms['dualLP_H2', '-']
        for j, (title, keys, labels) in enumerate(panels):
            a = ax[i, j]
            for mode, col in (('strict', 'tab:red'), ('adapted', 'tab:blue')):
                get = lambda k, v: Q[v].get((k, mode), Q[v].get((k, 'strict'), np.nan))
                a.plot(labels, [max(get(k, 'rms'), 1e-3) for k in keys], 'o-', color=col, label=f'RMS ({"기존 문턱" if mode == "strict" else "문턱 조정"})')
                a.plot(labels, [max(get(k, 'p95_abs'), 1e-3) for k in keys], 's--', color=col, alpha=.6, label='p95')
            a.axhline(5, color='k', lw=1, label='5°')
            a.axhline(h2, color='tab:green', lw=1.2, ls='-.', label=f'dual-LP H2 RMS {h2:.2f}°')
            a.set_yscale('log')
            a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:g}'))
            a.grid(alpha=.3, which='both')
            a.set_title(f'{route} · {title}')
            if j == 0:
                a.set_ylabel('LiDAR heading 오차 (°)')
            if j == 4:
                a.legend(fontsize=7, loc='lower right')
    fig.suptitle('약화한 LiDAR의 heading 오차 (기준: 12-03 지도에 맞춘 원래 LiDAR 궤적). 0.001° 아래는 0.001°로 그림', fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, 'heading_error_vs_degradation.png'), dpi=130)


if __name__ == '__main__':
    main()
