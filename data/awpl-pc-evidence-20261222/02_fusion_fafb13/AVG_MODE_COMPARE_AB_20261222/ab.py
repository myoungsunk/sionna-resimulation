"""Comparison A/B for the repeated-probe averaging rule (reviewer section 5). Offline, inputs read-only.
  paper : station sweep = dBm mean (geometric), drive = mW mean (arithmetic)   [C6 release as published]
  A     : station = mW mean,  drive = mW mean
  B     : station = dBm mean, drive = dBm mean
Everything else is the C6 release: same calibrate.py procedure, same ekf.py, same seeds/initialization/window.
usage: python -B -X utf8 ab.py prepare | python -B -X utf8 ab.py run <paper|A|B>
"""
import sys, json, glob, math, shutil, hashlib, csv
from pathlib import Path
import numpy as np, pandas as pd
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
F = HERE.parent
P = Path('C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work')
C6 = P / 'awpl_c6_release_20261217/research/awpl_c6_range_error_20261217'
RECAL = P / 'publish/research/awpl_rxlevel_recal_mw_20261213'
LN = math.log(10) / 20


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def corrected(group):
    from recal import fp_recal
    fp = np.array([rx['fp_dbm_uncorrected'] for rx in group], float)
    lv = np.array([rx['rx_dbm_uncorrected'] for rx in group], float)
    return fp_recal(fp, lv, 'PRIMARY')


def s_dbm(hi, lo, digits=4):   # station rule: per-reception dBm rounded, dBm mean, tanh == (P_hi-P_lo)/(P_hi+P_lo) of geometric means
    m = [np.mean([round(float(v), digits) for v in corrected(g)]) for g in (hi, lo)]
    return math.tanh((m[0] - m[1]) * LN)


def s_mw(hi, lo):              # drive rule: mW mean per port, normalized difference
    a, b = (np.mean(10 ** (corrected(g) / 10)) for g in (hi, lo))
    return (a - b) / (a + b)


def prepare():
    sys.path[:0] = [str(RECAL)]
    from recal import rfb5_results
    from drive_recal import probe_ports, mw_s, RAW
    used = lambda e: [rx for rx in e['rx'] if rx.get('received') and rx['type'] != 'POLL' and rx.get('ctrl') in (0, 1)]
    inputs, report = [], {}
    for v in ('A', 'B'):
        for d in ('code', 'calibration', 'inputs'):
            shutil.copytree(C6 / d, HERE / v / d)
        shutil.copy(C6 / 'coefficients.json', HERE / v)

    # ---- station sweeps: per-transaction s, dBm rule (must reproduce the release) and mW rule
    pts = pd.read_csv(RECAL / 'out/station_sweep_points_recal.csv')
    pts = pts[pts.eligible_recal].reset_index(drop=True)
    poses = pd.read_csv(C6 / 'inputs/poses.csv', float_precision='round_trip')
    pol = pd.read_csv(C6 / 'inputs/polarization.csv', float_precision='round_trip')
    assert len(pts) == len(poses) == 895 and (pts.station == poses.station).all()
    new_s, typemap, dmax = [], {}, 0.0
    for i, row in pts.iterrows():
        raw = Path(row.raw_file).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row.raw_sha256, row.raw_file
        inputs.append((row.raw_file, row.raw_sha256))
        old, new = [], []
        for e in rfb5_results(raw):
            if e.get('ok') is not True: continue
            u = used(e)
            g = {c: [rx for rx in u if rx['ctrl'] == c and rx.get('fp_dbm_uncorrected') is not None] for c in (0, 1)}
            if not (g[0] and g[1]) or any(rx.get(k) is None for rx in u for k in ('fp_dbm_uncorrected', 'rx_dbm_uncorrected')):
                continue
            for rx in u: typemap[(rx['type'][:1], rx['ctrl'])] = typemap.get((rx['type'][:1], rx['ctrl']), 0) + 1
            old.append(s_dbm(g[1], g[0])); new.append(s_mw(g[1], g[0]))
        ref = pol.s[pol.pose_row == poses.pose_row[i]].to_numpy()
        assert len(ref) == len(old), (i, len(ref), len(old))
        dmax = max(dmax, np.abs(ref - old).max(), abs(np.mean(old) - poses.s_PRIMARY[i]))
        new_s += new
    assert dmax < 1e-9, dmax
    d = np.abs(np.array(new_s) - pol.s.to_numpy())
    report['station'] = dict(poses=895, transactions=len(new_s), reproduce_release_max_abs=dmax,
                             type_ctrl_counts={f'{k[0]}/ctrl{k[1]}': n for k, n in sorted(typemap.items())},
                             abs_ds=dict(median=float(np.median(d)), p95=float(np.percentile(d, 95)), rms=float(np.sqrt(np.mean(d**2))),
                                         max=float(d.max()), n_gt_0p1=int((d > .1).sum())))
    polA = pol.assign(s=new_s)
    polA.to_csv(HERE / 'A/inputs/polarization.csv', index=False)
    poses.assign(s_PRIMARY=poses.pose_row.map(polA.groupby("pose_row").s.mean())).to_csv(HERE / 'A/inputs/poses.csv', index=False)

    # ---- drives: per-transaction s, mW rule (must reproduce the release) and dBm rule
    rs = F / 'R30_RAW_UPLOAD_20261214/stage/b_loop3_rf/collection/capture/rf_stream'
    files = {'Loop': [glob.glob(str(rs / 'route_001/route_*/point_0001/attempt_01/tag_raw.rfb5'))[0]]
                     + sorted(glob.glob(str(rs / 'route_001.piece_*/tag_raw.rfb5'))),
             'Zigzag': [str(RAW['C2'][0] / n) for n in RAW['C2'][1]]}
    for route, fs in files.items():
        ev = {}
        for f in fs:
            inputs.append((f, sha(f)))
            ev.update({e['txn']: e for e in rfb5_results(Path(f).read_bytes())})
        z = dict(np.load(C6 / f'inputs/{route}.npz', allow_pickle=False))
        X = z['X'].copy(); dif, dm, tm = [], 0.0, {}
        for k, txn in enumerate(z['txn']):
            if not np.isfinite(X[k, 1]): continue
            ports = probe_ports(ev[int(txn)])
            dm = max(dm, abs(mw_s(ports, 'PRIMARY') - X[k, 1]))
            for name, g in ports.items():
                for rx in g: tm[(name, rx.get('ctrl'))] = tm.get((name, rx.get('ctrl')), 0) + 1
            new = round(s_dbm(ports['A'], ports['B']), 5)
            dif.append((int(txn), abs(new - X[k, 1]))); X[k, 1] = new
        assert dm < 1e-6, dm
        z['X'] = X; np.savez(HERE / f'B/inputs/{route}.npz', **z)
        d = np.array([x[1] for x in dif])
        report[route] = dict(s_values=len(d), reproduce_release_max_abs=dm,
                             type_ctrl_counts={f'{k[0]}/ctrl{k[1]}': n for k, n in sorted(tm.items(), key=str)},
                             abs_ds=dict(median=float(np.median(d)), p95=float(np.percentile(d, 95)), rms=float(np.sqrt(np.mean(d**2))),
                                         max=float(d.max()), n_gt_0p1=int((d > .1).sum()), worst_txn=dif[int(d.argmax())][0]))
    for name in ('coefficients.json', 'inputs/poses.csv', 'inputs/polarization.csv', 'inputs/Loop.npz', 'inputs/Zigzag.npz',
                 'calibration/stations_22.csv', 'code/ekf.py', 'code/calibrate.py'):
        inputs.append((str(C6 / name), sha(C6 / name)))
    inputs.append((str(RECAL / 'recal.py'), sha(RECAL / 'recal.py')))
    with open(HERE / 'inputs_sha256.csv', 'x', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows([('path', 'sha256'), *inputs])
    (HERE / 'prepare_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


def run(variant):
    root = C6 if variant == 'paper' else HERE / variant
    sys.path[:0] = [str(root / 'code')]
    cal = None
    if variant == 'A':   # same calibrate.py procedure on the mW-averaged station values; its frozen-value checks become captures
        import calibrate
        seen = []
        calibrate.check = lambda x, y: seen.append(x)
        cal = calibrate.calibrate()
        rec, merged = [x for x in seen if isinstance(x, pd.DataFrame) and x.shape[1] == 6][:2]
        assert len(rec) == 26 and len(merged) == 22
        cfg = json.loads((root / 'coefficients.json').read_bytes()); cov = cfg['covariance']
        assert abs(cal['b1_fitted_m'] - cfg['range_model']['b1_m_fitted']) < 1e-12 and cal['kappa_r'] == cov['kappa_r']   # range side untouched
        old = pd.read_csv(root / 'calibration/stations_22.csv', float_precision='round_trip')
        (root / 'calibration/stations_22_paper.csv').write_bytes((root / 'calibration/stations_22.csv').read_bytes())
        merged.reset_index(drop=True).assign(station=old.station)[old.columns].to_csv(root / 'calibration/stations_22.csv', index=False)
        cov.update(V_s=cal['V_s'], kappa_s=cal['kappa_s'], R_ss=[cal['kappa_s'] * v for v in cal['V_s']],
                   sigma_packet_s=cal['sigma_packet_s'], polarization_correlation=cal['polarization'])
        (root / 'coefficients.json').write_text(json.dumps(cfg, indent=2), encoding='utf-8')
    import ekf
    rows = []
    for route in ('Loop', 'Zigzag'):
        for arm in ('H0', 'H1', 'H2'):
            per, tr, chk = ekf.run(route, arm)
            rows.append(dict(variant=variant, route=route, arm=arm, heading_rmse_deg=float(per.head_rmse.median()),
                             position_rmse_cm=float(100 * per.xy_rmse.median()), heading_p95_deg=float(per.head_p95.median()),
                             heading_rmse_min=float(per.head_rmse.min()), heading_rmse_max=float(per.head_rmse.max()),
                             mirror_seeds=int(per.mirror.sum()), rejected_s=chk['rejected']['s'], updates_s=chk['updates']['s']))
            per.assign(variant=variant, route=route, arm=arm).to_csv(HERE / f'seeds_{variant}_{route}_{arm}.csv', index=False)
            print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(HERE / f'result_{variant}.csv', index=False)
    if cal:
        (HERE / 'calibration_A.json').write_text(json.dumps(cal, indent=2), encoding='utf-8')


if __name__ == '__main__':
    prepare() if sys.argv[1] == 'prepare' else run(sys.argv[2])
