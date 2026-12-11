"""Reproduce frozen controls, fit revised A1 in fresh LORO processes, and score held-out routes."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
from importlib.util import cache_from_source
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.dont_write_bytecode = True

import numpy as np
import pandas as pd  # Frozen SourceFFD imports this during bootstrap.
import yaml

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parents[1] / 'DRSD_EKF_20261211'
sys.path.insert(0, str(LEGACY))

import a1_prime
from metrics import POSE_95, accurate_guard, audit_alignment, paired_summary, pose_errors, score
from replay import Replay
from run_track_a import csv_write, expected_keys, manifest_check, sha

CONFIG = HERE / 'a1_prime.yaml'
LOCK = LEGACY / 'legacy_sources.sha256'
INPUT_FIELDS = ('t', 'pose_id', 'rf_t', 'rf_pose_id', 'z', 'ds', 'gy', 'dt', 'gt',
                'x0', 'P0', 'anchor_xyz', 'robot_z_m')
TRACE_FIELDS = ('X', 'P', 'range_used', 'pol_used', 'pol_nis', 'pol_residual')
METRICS = ('heading_rmse_deg', 'xy_rmse_m')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def resolve_file(root, name):
    path = (root / name).resolve()
    require(path.is_relative_to(root.resolve()), f'input escapes bundle: {path}')
    return path


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def json_scalar(value):
    if isinstance(value, (np.bool_, np.integer, np.floating)):
        return value.item()
    raise TypeError(f'Unsupported JSON value: {type(value).__name__}')


def json_write(path, data, meta):
    path.write_text(json.dumps({**meta, **data}, indent=2, allow_nan=False, default=json_scalar) + '\n',
                    encoding='utf-8')


def pinned(path, expected):
    require(sha(path) == expected, f'SHA-256 mismatch: {path}')
    return path


def identity(entry):
    return tuple(entry[k] for k in ('case', 'channel', 'bias', 'seed'))


def comparator(channel):
    return 'BB_ORIG' if channel == 'Full' else 'R0'


def source_files(reflect):
    return [(digest, resolve_file(reflect, rel))
            for digest, rel in (line.split(maxsplit=1) for line in LOCK.read_text(encoding='utf-8').splitlines())
            if not rel.endswith(('diag_mbvar.py', 'exp_pb.py'))]


def runtime(reflect, sources):
    for digest, path in sources:
        pinned(path, digest)
    require((reflect / 'ffd_p0p3/out').is_dir(), 'frozen runtime layout is incomplete')
    os.environ['REFLECT_ROOT'] = str(reflect)
    common = next(path for _, path in sources if path.name == 'common.py')
    sys.path.insert(0, str(common.parent))
    import common as original
    from source_model import B_OLD
    return original.predict_one, original.base_model(), B_OLD


def load_inputs(root, entry, require_hash=True, all_controls=False):
    case, channel, bias, seed = identity(entry)

    def asset(name):
        record = entry[name]
        path = resolve_file(root, record['path'])
        return pinned(path, record['sha256']) if require_hash else path

    with np.load(asset('data'), allow_pickle=False) as book:
        data = {key: book[key] for key in INPUT_FIELDS}
    alignment = audit_alignment(data['t'], data['pose_id'], data['rf_t'], data['rf_pose_id'], data['dt'])
    n = len(data['t'])
    for key, shape in dict(z=(n, 2), ds=(n,), gy=(n,), x0=(4,), P0=(4, 4), anchor_xyz=(3,)).items():
        require(data[key].shape == shape, f'invalid shape {case}/{key}')
    require(data['gt'].shape == (n, 3) and np.isfinite(data['gt']).all(), f'invalid GT {case}')
    data.update(case=case, channel=channel, bias=bias, seed=seed,
                spec=dict(anchor=data['anchor_xyz'], robot_z_m=float(data['robot_z_m']),
                          mount_deg=float(case.rsplit('_m', 1)[1])))
    primary = comparator(channel)
    with np.load(asset('a0'), allow_pickle=False) as book:
        require(all(np.array_equal(data[k], book[k]) for k in ('t', 'pose_id')), f'A0 key mismatch {case}')
        refs = {arm: Replay(*(book[f'{arm}_{field}'] for field in TRACE_FIELDS))
                for arm in ((primary, 'S4', 'DR') if all_controls else (primary,))}
    return data, refs, alignment


def pose_coverage_last245(data, trace, start):
    window = np.flatnonzero(data['t'] >= start - 1e-9)[-245:]
    error = pose_errors(data['gt'][window], trace.X[window])
    P3 = trace.P[window, :3, :3]
    scaled = np.linalg.solve(np.linalg.cholesky(P3), error[..., None])[..., 0]
    return float(np.mean(np.sum(scaled**2, axis=1) <= POSE_95))


def complete_score(data, trace, start):
    result = score(data, trace, start)
    use = (data['t'] >= start - 1e-9) & np.isfinite(data['z'][:, 0])
    result['range_accept_rate'] = float(trace.range_used[use].mean()) if use.any() else None
    result['att_cov95_last245'] = pose_coverage_last245(data, trace, start)
    return result


def rejects_shift(data, field):
    args = [data[k] for k in ('t', 'pose_id', 'rf_t', 'rf_pose_id', 'dt')]
    args[field] = np.roll(args[field], 1)
    try:
        audit_alignment(*args)
    except ValueError:
        return True
    return False


def archived_audit(bundle, entries, archived, windows, tolerance):
    frozen = {}
    with archived.open(encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream):
            if row['stage'] == 'A0':
                key = (row['case'], row['channel'], row['bias'], int(row['seed']), int(row['start_s']), row['arm'])
                require(key not in frozen, f'duplicate archived A0 key {key}')
                frozen[key] = row
    timing, output, consumed = [], [], set()
    worst = {arm: dict(rows=0, max_abs_heading_deg=0., max_abs_xy_m=0.)
             for arm in ('BB_ORIG', 'R0', 'S4', 'DR')}
    for entry in entries:
        data, refs, alignment = load_inputs(bundle, entry, require_hash=False, all_controls=True)
        receipt = read_json(resolve_file(bundle, entry['source_audit']['path']))['alignment']['persisted_alignment']
        key = identity(entry)
        require(receipt['case'] == key[0] and receipt['bias'] == key[2] and receipt['pose_keys_equal']
                and receipt['samples'] == alignment['samples'] and receipt['max_rf_dr_time_error_s'] <= .001
                and receipt['rf_pose_sha256'] and receipt['dr_timeline_sha256'], f'GT source binding failed {key}')
        id_shift, time_shift = (rejects_shift(data, i) for i in (3, 2))
        require(id_shift and time_shift, f'injected offset unexpectedly passed {key}')
        timing.append(dict(condition=key, **alignment, injected_rf_key_shift_rejected=id_shift,
                           injected_rf_time_shift_rejected=time_shift, gt_source=receipt))
        row_key = {k: entry[k] for k in ('case', 'channel', 'bias', 'seed')}
        for arm, trace in refs.items():
            for start in windows:
                metrics = complete_score(data, trace, start)
                archived_key = (*key, start, arm)
                expected = frozen[archived_key]
                consumed.add(archived_key)
                dh, dx = (abs(metrics[k] - float(expected[k])) for k in METRICS)
                require(max(dh, dx) <= tolerance, f'A0 score mismatch {archived_key}: {dh}, {dx}')
                record = worst[arm]
                record['rows'] += 1
                record['max_abs_heading_deg'] = max(dh, record['max_abs_heading_deg'])
                record['max_abs_xy_m'] = max(dx, record['max_abs_xy_m'])
                output.append(dict(**row_key, start_s=start, stage='A0', arm=arm, **metrics))
    require(consumed == frozen.keys(), 'archived A0 metrics have missing or unexpected conditions')
    return output, dict(status='PASS', method='rescore pinned A0 state arrays and source parity receipts',
                        conditions=len(entries), scored_arm_windows=len(output), tolerance=tolerance, arms=worst), dict(
        status='PASS', conditions=len(timing), max_rf_dr_time_error_s=max(r['max_rf_dr_time_error_s'] for r in timing),
        gt_clock='GT is attached to the independently keyed source poses in the frozen packet receipt',
        independent_gt_clock_available=False, gt_source_pose_keys_verified=True, rows=timing)


def fold_protocols(cfg, track0, track0_csv, entries, bundle, reflect):
    for holdout in cfg['routes']:
        dev = [route for route in cfg['routes'] if route != holdout]
        fold = track0[f'holdout_{holdout}']
        require(fold['development_routes'] == dev, f'unexpected Track 0 development routes for {holdout}')
        deciles = fold['decision_basis']['J_min']['pooled_deciles_high_to_low']
        deciles = sorted(deciles, key=lambda d: d['decile'], reverse=True)
        first_cliff = next(d for d in deciles if d['mean_projected_deg'] > 20.0)
        q_los_10 = deciles[-1]['upper_s_per_rad']
        basis = fold['decision_basis']['R_s_nom']
        yield dict(cfg=cfg, holdout=holdout, dev=dev, bundle=str(bundle), reflect=str(reflect),
                   entries=[e for e in entries if e['case'].split('_')[0] in dev],
                   inputs={r: dict(path=str(path), sha256=sha(path)) for r in dev
                           for path in [track0_csv / f't0_4_fold_input_{r}.csv']},
                   stage1=dict(R_s_nom=fold['R_s_nom'], J_min=min(first_cliff['upper_s_per_rad'], q_los_10),
                               J_cliff20=first_cliff['upper_s_per_rad'], q_los_10=q_los_10,
                               first_cliff_decile=first_cliff['decile'], native_los_frames=basis['n']))


def install_audit(job, sources):
    bundle = Path(job['bundle'])
    reflect = Path(job['reflect'])
    dev_packets = {resolve_file(bundle, e[k]['path']) for e in job['entries'] for k in ('data', 'a0')}
    track0 = {Path(i['path']).resolve() for i in job['inputs'].values()}
    physical = {path for _, path in sources}
    source_caches = {Path(cache_from_source(str(p))).resolve() for p in physical if p.suffix == '.py'}
    physical.update(reflect / 'banks' / f'LP_{s}45_bank.npz' for s in ('plus', 'minus'))
    soft = Path(sys.base_prefix).resolve()
    hits, forbidden, cache_probes = Counter(), [], Counter()

    def check(event, args):
        if event not in ('open', 'os.mkdir'):
            return
        name = args[0]
        if isinstance(name, int):  # An already opened descriptor carries no new path.
            return
        p = Path(os.fsdecode(name)).resolve()
        if event == 'os.mkdir' and p == reflect / 'ffd_p0p3/out' and p.is_dir():
            return  # Frozen legacy import calls makedirs(exist_ok=True) on this existing directory.
        if event == 'open' and not args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            if p in dev_packets or p in track0:
                hits[str(p)] += 1
                return
            if p in physical or (p.is_relative_to(soft) and p.suffix.lower() in ('.py', '.pyc', '.pyd', '.dll')):
                return
            if p == LOCK or (p.suffix == '.py' and p.parent in (HERE, LEGACY)):
                return
            if p in source_caches:
                cache_probes[str(p)] += 1
                raise PermissionError(f'use the verified source instead of cached bytecode: {p}')
        forbidden.append(str(p))
        raise PermissionError(f'fold {job["holdout"]} refused {event}: {p}')

    sys.addaudithook(check)
    return hits, forbidden, cache_probes


def candidate_metrics(data, trace, ref):
    metrics = score(data, trace, 30)
    return dict(case=data['case'], channel=data['channel'], bias=data['bias'], seed=data['seed'],
                h_ratio=metrics['heading_rmse_deg'] / ref['heading_rmse_deg'],
                xy_ratio=metrics['xy_rmse_m'] / ref['xy_rmse_m'], pose_coverage95=metrics['pose_coverage95'])


def fit_fold(job):
    reflect, bundle = Path(job['reflect']), Path(job['bundle'])
    sources = source_files(reflect)
    hits, forbidden, cache_probes = install_audit(job, sources)
    predict, model, offset = runtime(reflect, sources)
    cfg, params = job['cfg'], job['stage1']
    start = cfg['windows_s'][0]
    pol_residuals = []
    for route, file in job['inputs'].items():
        with pinned(Path(file['path']), file['sha256']).open(encoding='utf-8', newline='') as stream:
            for row in csv.DictReader(stream):
                require(row['case'].split('_')[0] == route, f'mixed Track 0 partition {route}')
                if float(row['t_sec']) >= start - 1e-9 and row['native_los_residual_s']:
                    val = float(row['native_los_residual_s'])
                    if np.isfinite(val):
                        pol_residuals.append(val)
    require(len(pol_residuals) == params['native_los_frames'], 'Track 0 residual sample count changed')
    computed_s = float(np.var(pol_residuals, ddof=1))
    require(abs(computed_s - params['R_s_nom']) <= 1e-12, 'Track 0 polarization variance changed')
    loaded = [load_inputs(bundle, entry)[:2] for entry in job['entries']]
    range_residuals = []
    range_cases = []
    for data, _ in loaded:
        if data['channel'] == 'Native LoS' and data['bias'] == 'B0':
            xyz = np.column_stack((data['gt'][:, :2], np.full(len(data['t']), data['robot_z_m'])))
            error = data['z'][:, 0] - (np.linalg.norm(xyz - data['anchor_xyz'], axis=1) + offset)
            error = error[(data['t'] >= start - 1e-9) & np.isfinite(error)]
            range_residuals.extend(error)
            range_cases.append(dict(case=data['case'], frames=len(error)))
    params['R_r_nom'] = float(np.var(range_residuals, ddof=1))
    require(np.isfinite(params['R_r_nom']) and params['R_r_nom'] > 0 and len(range_cases) == 8,
            'invalid development range variance or incomplete LoS geometry')
    params.update(R_s_nom_recomputed=computed_s, range_cases=range_cases, range_sample_count=len(range_residuals))

    candidates = []
    for gamma in cfg['gamma_s_grid']:
        measurements = []
        for data, refs in loaded:
            base = score(data, refs[comparator(data['channel'])], start)
            trace = a1_prime.replay(data, predict, model, offset, params['R_r_nom'], params['R_s_nom'],
                                   cfg['gamma_r'], gamma)
            measurements.append(candidate_metrics(data, trace, base))
        los = [r for r in measurements if r['channel'] == 'Native LoS']
        full = [r for r in measurements if r['channel'] == 'Full']
        objective = float(np.median([(r['h_ratio'] + r['xy_ratio']) / 2 for r in full]))
        coverage = float(np.mean([r['pose_coverage95'] for r in measurements]))
        worst = max(los, key=lambda r: r['h_ratio'])
        h_limit = cfg['max_dev_los_heading_ratio']
        candidates.append(dict(gamma_s=gamma, full_objective=objective, mean_pose_coverage95=coverage,
                               native_los_heading=paired_summary([r['h_ratio'] for r in los]),
                               native_los_over_limit=sum(r['h_ratio'] > h_limit for r in los),
                               worst_native_los=worst, los_eligible=worst['h_ratio'] <= h_limit,
                               coverage_eligible=coverage >= cfg['min_dev_mean_pose_coverage'], cases=measurements))
    eligible = [r for r in candidates if r['los_eligible']]
    covered = [r for r in eligible if r['coverage_eligible']]
    fallback = sorted(eligible, key=lambda r: (-r['mean_pose_coverage95'], r['gamma_s']))[:3]
    winner = min(covered or fallback, key=lambda r: (r['full_objective'], r['gamma_s']), default=None)
    params['gamma_s'] = winner['gamma_s'] if winner else None
    holdout = job['holdout']
    return dict(holdout=holdout, development_routes=job['dev'], values=params,
                status='FROZEN' if winner else 'BLOCKED_NO_LOS_ELIGIBLE',
                coverage_fallback=bool(winner and not covered), candidates=candidates,
                audit=dict(status='PASS' if not forbidden else 'FAIL', process_id=os.getpid(),
                           opened_development_assets=dict(sorted(hits.items())), denied_attempts=forbidden,
                           denied_existing_source_bytecode=dict(sorted(cache_probes.items())),
                           development_track0_sha256=job['inputs'], holdout_file_opens=0, donor_file_opens=0))


def worker(job):
    result = subprocess.run([sys.executable, '-B', '-X', 'utf8', __file__, '--fold-worker'],
                            input=json.dumps(job), capture_output=True, text=True, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(f'fit process {job["holdout"]} failed:\n{result.stderr}\n{result.stdout}')
    return json.loads(result.stdout)


def ratios(metrics, base):
    return dict(H_ratio_base=metrics['heading_rmse_deg'] / base['heading_rmse_deg'],
                XY_ratio_base=metrics['xy_rmse_m'] / base['xy_rmse_m'])


def evaluate(bundle, entries, folds, cfg, reflect):
    predict, model, offset = runtime(reflect, source_files(reflect))
    results, guards, compat = [], [], []
    for n, entry in enumerate(entries, 1):
        fold = folds[entry['case'].split('_')[0]]
        if fold['status'] != 'FROZEN':
            continue
        p = fold['values']
        data, refs, _ = load_inputs(bundle, entry, all_controls=True)
        trial = a1_prime.replay(data, predict, model, offset, p['R_r_nom'], p['R_s_nom'], cfg['gamma_r'], p['gamma_s'])
        key = {k: entry[k] for k in ('case', 'channel', 'bias', 'seed')}
        arm = comparator(entry['channel'])
        for start in cfg['windows_s']:
            row = dict(**key, start_s=start, stage='A1', arm='A1_PRIME', comparator=arm)
            metrics = complete_score(data, trial, start)
            base = score(data, refs[arm], start)
            ratio = ratios(metrics, base)
            results.append(dict(**row, **metrics, **ratio, both_improved=max(ratio.values()) < 1,
                                H_rmse_deg=metrics['heading_rmse_deg'], XY_rmse_cm=100 * metrics['xy_rmse_m'],
                                att_nees_mean=metrics['pose_nees'], att_cov95_all=metrics['pose_coverage95'],
                                final_bg_dps=metrics['final_bias_deg_s'], final_bg_std_dps=metrics['final_bias_sigma_deg_s'],
                                bg_zscore=abs(metrics['final_bias_deg_s']) / metrics['final_bias_sigma_deg_s'],
                                pol_skip_Jmin_cnt=0, pol_skip_decim_cnt=0,
                                pol_reject_gate_cnt=metrics['pol_available'] - metrics['pol_used'],
                                pol_resid_lag1_rho=metrics['pol_residual_lag1']))
            guards.append(dict(**row, **accurate_guard(data, refs[arm], trial, start)))
            if start in (40, 140):
                s4 = score(data, refs['S4'], start)
                compat.append(dict(**row, **metrics, s4_heading_rmse_deg=s4['heading_rmse_deg'],
                                   s4_xy_rmse_m=s4['xy_rmse_m'], h_ratio_s4=metrics['heading_rmse_deg']/s4['heading_rmse_deg'],
                                   xy_ratio_s4=metrics['xy_rmse_m']/s4['xy_rmse_m'],
                                   imm_v2b_status='no matched frozen IMM control in paired manifest'))
        if n % 24 == 0:
            print(f'Holdout replay: through condition {n}/{len(entries)}', flush=True)
    return results, guards, compat


def report_summary(rows):
    summary = []
    for channel, mount, start in sorted({(r['channel'], r['case'].split('_m')[-1], r['start_s']) for r in rows}):
        group = [r for r in rows if (r['channel'], r['case'].split('_m')[-1], r['start_s']) == (channel, mount, start)]
        result = dict(stage='A1', channel=channel, mount_deg=int(mount), start_s=start, n=len(group),
                      both_improved=sum(r['both_improved'] for r in group),
                      coverage95_mean=np.mean([r['pose_coverage95'] for r in group]),
                      pose_nees_mean=np.mean([r['pose_nees'] for r in group]),
                      late245_coverage_zero=sum(r['att_cov95_last245'] == 0 for r in group))
        for k in ('H', 'XY'):
            field = f'{k}_ratio_base'
            worst = max(group, key=lambda r: r[field])
            result.update({f'{k}_{v}': x for v, x in paired_summary([r[field] for r in group]).items()})
            result.update({f'{k}_worst_case': worst['case'], f'{k}_worst_bias': worst['bias'],
                           f'{k}_over_1_05': sum(r[field] > 1.05 for r in group),
                           f'{k}_over_1_10': sum(r[field] > 1.10 for r in group)})
        summary.append(result)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--archived', required=True, type=Path)
    parser.add_argument('--reflect', required=True, type=Path)
    parser.add_argument('--track0', required=True, type=Path)
    parser.add_argument('--track0-csv', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    cfg = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    tracked = [CONFIG, HERE / 'a1_prime.py', Path(__file__), LEGACY]
    git = ['git', '-c', f'safe.directory={HERE.parents[2].as_posix()}', '-C', str(HERE)]
    subprocess.run([*git, 'diff', '--quiet', 'HEAD', '--', *map(str, tracked)], check=True)
    subprocess.run([*git, 'ls-files', '--error-unmatch', *map(str, tracked)], capture_output=True, check=True)
    meta = dict(git_sha=subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip(),
                config_yaml_sha256=sha(CONFIG), seeds=cfg['seeds'], paired_input_manifest_sha256=cfg['paired_input_sha256'])
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    for name in ('audits', 'calibration', 'results', 'fold_receipts'):
        (out / name).mkdir()
    started = datetime.now(timezone.utc)
    status, exit_code = 'FAILED', 1
    try:
        frozen_cfg = yaml.safe_load((LEGACY / 'track_a.yaml').read_text(encoding='utf-8'))
        manifest = pinned(args.bundle.resolve(), cfg['paired_input_sha256'])
        frozen = pinned(args.archived.resolve(), cfg['archived_metrics_sha256'])
        track0 = read_json(pinned(args.track0.resolve(), cfg['track0_params_sha256']))
        entries, preflight = manifest_check(manifest, frozen_cfg)
        json_write(out / 'audits/input_preflight.json', preflight, meta)
        require(preflight['status'] == 'PASS' and set(entries) == expected_keys(cfg), 'paired input preflight failed')
        ordered = [entries[key] for key in sorted(entries)]
        controls, repro, time = archived_audit(manifest.parent, ordered, frozen, cfg['windows_s'],
                                              cfg['frozen_metric_absolute_tolerance'])
        json_write(out / 'audits/repro_audit.json', repro, meta)
        json_write(out / 'audits/time_alignment_audit.json', time, meta)
        gate = a1_prime.invariance_test()
        json_write(out / 'audits/gate_invariance_audit.json', gate, meta)
        require(gate['status'] == 'PASS', 'gate invariance failed')
        csv_write(out / 'results/a0_control_replay.csv', controls, meta)
        print(f'A0 PASS: {len(controls)} arm-windows; alignment and gate invariance PASS', flush=True)
        jobs = list(fold_protocols(cfg, track0, args.track0_csv.resolve(), ordered, manifest.parent, args.reflect.resolve()))
        folds = {}
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            for future in as_completed(pool.submit(worker, job) for job in jobs):
                record = future.result()
                route = record['holdout']
                json_write(out / 'fold_receipts' / f'holdout_{route}.json', record, meta)
                print(f'{route} development ready, {record["status"]}, audit {record["audit"]["status"]}', flush=True)
                folds[route] = record
        folds = dict(sorted(folds.items()))
        audits = {name: f.pop('audit') for name, f in folds.items()}
        leakage = all(a['status'] == 'PASS' and not a['denied_attempts'] for a in audits.values())
        json_write(out / 'audits/loro_leakage_audit.json', dict(status='PASS' if leakage else 'FAIL', folds=audits), meta)
        require(leakage, 'LORO file open audit failed')
        json_write(out / 'calibration/tracka_loro_params.json',
                   dict(scope='A1 prime', stage2_active=['gamma_s'], stage2_deferred=['alpha_corr', 'delta_s', 'spatial_decimation'],
                        folds=folds), meta)
        print('Fold eligibility: ' + ', '.join(f'{route}={f["status"]}' for route, f in folds.items()), flush=True)
        candidates, guards, compat = evaluate(manifest.parent, ordered, folds, cfg, args.reflect.resolve())
        if candidates:
            for name, group in (
                ('ablation_full_24_m0.csv', [r for r in candidates if r['channel']=='Full' and r['case'].endswith('_m0')]),
                ('ablation_full_m45.csv', [r for r in candidates if r['channel']=='Full' and r['case'].endswith('_m45')]),
                ('ablation_los.csv', [r for r in candidates if r['channel']=='Native LoS']),
            ):
                keys = {tuple(r[x] for x in ('case', 'channel', 'bias', 'seed', 'start_s')) for r in group}
                csv_write(out / 'results' / name,
                          [r for r in controls if tuple(r[x] for x in ('case', 'channel', 'bias', 'seed', 'start_s')) in keys]
                          + group, meta)
            csv_write(out / 'results/summary_by_stage.csv', report_summary(candidates), meta)
            csv_write(out / 'results/accurate_state_guard.csv', guards, meta)
            csv_write(out / 'results/s4_window_compat.csv', compat, meta)
        status = 'A1_PRIME_EVALUATED' if len(candidates) == len(ordered)*len(cfg['windows_s']) else 'HOLDOUT_BLOCKED_DEV_LOS'
        exit_code = 0
        details = dict(expected_conditions=len(ordered), evaluated_conditions=len(candidates)//len(cfg['windows_s']),
                       blocked_folds=[r for r, f in folds.items() if f['status'] != 'FROZEN'])
    except Exception as exc:
        details = dict(error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        links = {p.relative_to(out).as_posix(): sha(p) for p in sorted(out.glob('*/*')) if p.is_file()}
        json_write(out / 'delivery_manifest.json', dict(track_status=status, exit_code=exit_code, command=sys.argv,
                   started_utc=started.isoformat(), elapsed_s=(datetime.now(timezone.utc)-started).total_seconds(),
                   outputs_sha256=links, **details), meta)


if __name__ == '__main__':
    if sys.argv[1:] == ['--fold-worker']:
        print(json.dumps(fit_fold(json.load(sys.stdin)), default=json_scalar, allow_nan=False))
    else:
        main()
