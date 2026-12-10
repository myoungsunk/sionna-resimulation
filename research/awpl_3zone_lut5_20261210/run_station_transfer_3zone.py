"""Compare three-zone station-level FFD transfer with a five-sweep LUT."""
from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import scipy
from scipy.optimize import least_squares

import run_station_transfer as transfer


HEIGHT_M = 1.568
DISTANCE_EDGES_M = (0.8, 2.0)
ZONES = ('Near', 'Mid', 'Far')
TRAIN = {
    'R5/campaign_p012/P001', 'R5/campaign/P008', 'R5/campaign_p013/P004',
    'R5/campaign/P002', 'R5/campaign_p019/P004',
}
VAL = {
    'R5/campaign/P010', 'R5/campaign_p013/P002', 'R5/campaign/P006',
    'R5/campaign_p013/P006', 'R5/campaign/P004', 'R5/campaign_p013/P008',
    'R5/campaign_p019/P002',
}
EXPECTED_SPLIT = {'train': (170, 5, 5), 'val': (246, 7, 6), 'test': (483, 14, 11)}
EXPECTED_TEST_ZONES = {'Near': (107, 3, 2), 'Mid': (144, 4, 4), 'Far': (232, 7, 5)}
KNOT_MODELS = {
    'M3_global': ('global', True),
    'M3_radial_nophase': ('theta_rad', False),
    'M3_radial': ('theta_rad', True),
    'M3_signed': ('dx_m', True),
}
FAMILIES = {'M3_attenuation': 'kappa', 'M3_logit': 'beta'}
MODELS = ['Ideal', 'M0', *KNOT_MODELS, 'LUT5']
REF = 'LUT26_in_sample'
BOOTSTRAP_SEED, BOOTSTRAP_DRAWS = 20261209, 10_000


def load_inputs(args):
    root = Path(__file__).resolve().parent
    replay = root/'forward_replay_inputs'
    manifest_path = replay/'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf8'))
    expected = json.loads((root/'PACKAGE_SHA256.json').read_text(encoding='utf8'))['file_sha256']
    protected = ['run_station_transfer.py', 'run_forward_replay.py', 'forward_replay_inputs/manifest.json']
    protected += [f'forward_replay_inputs/{name}' for name in manifest['replay_sha256']]
    snapshot = {name: transfer.sha256(root/name) for name in protected}
    if any(digest != expected[name] for name, digest in snapshot.items()):
        raise ValueError('Frozen replay code or input differs from the package')
    if any(snapshot[f'forward_replay_inputs/{name}'] != digest for name, digest in manifest['replay_sha256'].items()):
        raise ValueError('Replay input hash mismatch')
    if Path(transfer.__file__).resolve() != root/'run_station_transfer.py':
        raise ValueError('Unexpected source of transfer functions')
    frozen = json.loads((root/'forward_model_run_info.json').read_text(encoding='utf8'))
    if frozen['source_sha256'] != snapshot['run_station_transfer.py']:
        raise ValueError('Original run source hash mismatch')
    replay_poses = pd.read_csv(replay/'poses.csv', float_precision='round_trip')
    replay_support = pd.read_csv(replay/'los_yaw_support.csv', float_precision='round_trip')
    archives = (args.measurement_rt_zip, args.ffd_zip)
    archive_hashes = dict(zip(manifest['source_archive_sha256'], map(transfer.sha256, archives))) if all(archives) else {}
    if archive_hashes:
        if archive_hashes != manifest['source_archive_sha256']:
            raise ValueError('Original archive hashes do not match the replay')
        poses, support, _ = transfer.load_data(*archives)
        for loaded, bundled in ((poses, replay_poses), (support, replay_support)):
            pd.testing.assert_frame_equal(loaded[bundled.columns].reset_index(drop=True), bundled, rtol=0, atol=1e-12)
    else:
        poses, support = replay_poses, replay_support
    if len(poses) != manifest['pose_rows'] or len(support) != manifest['support_rows'] or (len(poses), len(support)) != (899, 960):
        raise ValueError('Unexpected replay counts')
    if not poses.pose_id.is_unique or poses.station.nunique() != 26 or poses.physical_block.nunique() != 22:
        raise ValueError('Unexpected pose IDs, sweep IDs or physical blocks')
    return poses, support, snapshot, archive_hashes, frozen['provisional_mapping']


def count_groups(data, group):
    return data.groupby(group).agg(poses=('pose_id', 'size'), sweeps=('station', 'nunique'), blocks=('physical_block', 'nunique'))


def split_poses(poses):
    if TRAIN & VAL or not (TRAIN | VAL) <= set(poses.station) or poses.physical_block.isna().any():
        raise ValueError('Invalid station assignment or missing physical block')
    poses['split'] = np.select([poses.station.isin(TRAIN), poses.station.isin(VAL)], ['train', 'val'], default='test')
    distance = poses.dx_m.abs()
    poses['theta_rad'] = np.arctan(distance/HEIGHT_M)
    poses['zone'] = np.select([distance < DISTANCE_EDGES_M[0], distance < DISTANCE_EDGES_M[1]], ZONES[:2], default=ZONES[2])
    counts = count_groups(poses, 'split')
    zones = count_groups(poses[poses.split == 'test'], 'zone')
    if dict(zip(counts.index, counts.itertuples(index=False, name=None))) != EXPECTED_SPLIT or dict(zip(zones.index, zones.itertuples(index=False, name=None))) != EXPECTED_TEST_ZONES:
        raise ValueError('Frozen 5/7/14 split or test zone counts do not match')
    if (poses.groupby('physical_block')[['split', 'zone']].nunique() != 1).any().any():
        raise ValueError('Physical block crosses split or zone')
    return counts, zones


def shifted_vec(data, curves, delta_vec):
    q = np.empty(len(data))
    yaw = data.yaw_rad.to_numpy()
    for name, idx in data.groupby('station').indices.items():
        q[idx] = curves[name]((yaw[idx]-delta_vec[idx]) % (2*np.pi))
    return q


def predict_knot_model(data, curves, axis, knots, params, family):
    x = np.zeros(len(data)) if axis == 'global' else data[axis].to_numpy()
    delta, g, shape = [np.interp(x, knots, values) for values in params.T]
    return transfer.transfer(shifted_vec(data, curves, delta), g, family, shape)


def knot_groups(train, axis):
    if axis == 'global':
        return [(0.0, train)]
    if axis == 'theta_rad':
        # Use the two stations' mean incidence for their shared calibration knot.
        return [(float(g.groupby('station').theta_rad.median().mean()), g) for zone in ZONES for g in [train[train.zone == zone]]]
    return sorted(((float(g.dx_m.median()), g) for _, g in train.groupby('station')), key=lambda item: item[0])


def fit_knot_params(group, curves, family, shape_name, use_phase, ridge):
    names = ('delta_rad', 'g', shape_name) if use_phase else ('g', shape_name)
    lo, hi = map(np.array, zip(*(transfer.BOUNDS[name] for name in names)))
    scale = np.maximum(abs(lo), abs(hi))
    measured = group.s_meas.to_numpy()

    def residual(params):
        values = params if use_phase else np.r_[0., params]
        error = (transfer.predict(group, curves, family, values)-measured)/np.sqrt(len(group))
        return np.r_[error, np.sqrt(ridge)*params/scale]

    fits = []
    for start in ((-40, -20, 0, 20, 40) if use_phase else (0,)):
        init = np.zeros(len(names))
        if use_phase:
            init[0] = np.deg2rad(start)
        result = least_squares(residual, init, bounds=(lo, hi), x_scale=scale, max_nfev=500)
        if result.success:
            fits.append(result)
    if not fits:
        raise ArithmeticError(f'No fit converged: {family}, {";".join(group.station.unique())}, ridge={ridge}')
    params = min(fits, key=lambda fit: fit.cost).x
    hits = np.isclose(params, lo, atol=1e-5) | np.isclose(params, hi, atol=1e-5)
    return (params if use_phase else np.r_[0., params]), ','.join(n for n, hit in zip(names, hits) if hit)


def tune_3zone(train, val, curves):
    selected, trials = {}, []
    for model, (axis, use_phase) in KNOT_MODELS.items():
        groups = knot_groups(train, axis)
        knots = np.array([x for x, _ in groups])
        if any(g.empty for _, g in groups) or np.any(np.diff(knots) <= 0):
            raise ValueError(f'Invalid train knots for {model}')
        for family, shape_name in FAMILIES.items():
            for ridge in transfer.RIDGES:
                fits = [fit_knot_params(g, curves, family, shape_name, use_phase, ridge) for _, g in groups]
                params = np.stack([p for p, _ in fits])
                predicted = predict_knot_model(val, curves, axis, knots, params, family)
                trial = dict(model=model, family=family, ridge=ridge, val_block_rmse=transfer.block_rmse(val, predicted))
                trials.append(trial)
                if model not in selected or trial['val_block_rmse'] < selected[model][0]['val_block_rmse']:
                    selected[model] = (trial, knots, params, groups, [h for _, h in fits])
    for trial in trials:
        trial['selected'] = trial is selected[trial['model']][0]
    return selected, trials


def fitted_knot_rows(selected):
    rows = []
    for model, (choice, knots, params, groups, bounds) in selected.items():
        axis, use_phase = KNOT_MODELS[model]
        shape_name = FAMILIES[choice['family']]
        for x, (delta, g, shape), (_, samples), active in zip(knots, params, groups, bounds):
            rows.append(dict(model=model, family=choice['family'], ridge=choice['ridge'], knot_axis=axis, knot_x=x,
                             knot_theta_deg=np.rad2deg(x) if axis == 'theta_rad' else np.nan,
                             delta_deg=np.rad2deg(delta), delta_fixed_zero=not use_phase, g=g,
                             kappa=shape if shape_name == 'kappa' else np.nan,
                             beta=shape if shape_name == 'beta' else np.nan, active_bounds=active,
                             train_poses=len(samples), train_stations=';'.join(sorted(samples.station.unique()))))
    return rows


def evaluate(poses, gaps):
    metrics = transfer.summary(poses, MODELS)
    reference = poses.assign(split='in_sample_all', **{REF: transfer.lut(poses, poses)})
    poses[REF] = reference[REF]
    metrics = pd.concat([metrics, transfer.summary(reference, [REF])], ignore_index=True)
    sweeps = []
    for name, g in poses.groupby('station'):
        _, mc, ms = transfer.fit_harmonics(g, 's_meas')
        _, qc, qs = transfer.fit_harmonics(g, 'M0')
        phase = np.rad2deg(np.arctan2(ms, mc)-np.arctan2(qs, qc))/2
        sweeps.append(dict(station=name, physical_block=g.physical_block.iloc[0], split=g.split.iloc[0],
                           zone=g.zone.iloc[0], dx_m=g.dx_m.median(), theta_deg=np.rad2deg(g.theta_rad.median()),
                           poses=len(g), max_yaw_gap_deg=gaps[name], measured_eta=np.hypot(mc, ms), M0_eta=np.hypot(qc, qs),
                           phase_difference_deg=(phase+90)%180-90,
                           **{f'{m}_rmse': np.sqrt(np.mean((g[m]-g.s_meas)**2)) for m in [*MODELS, REF]}))
    return metrics, pd.DataFrame(sweeps).sort_values('dx_m')


def test_tables(test):
    sq = test[MODELS].sub(test.s_meas, axis=0).pow(2)
    mse_all = sq.groupby(test.physical_block).mean()
    blocks = count_groups(test, 'physical_block').join(test.groupby('physical_block').agg(zone=('zone', 'first'), dx_m_mean=('dx_m', 'mean')))
    blocks = blocks.join(np.sqrt(mse_all).add_suffix('_rmse'))
    for m in MODELS:
        blocks[f'{m}_minus_M0'] = blocks[f'{m}_rmse']-blocks.M0_rmse
        blocks[f'{m}_minus_LUT5'] = blocks[f'{m}_rmse']-blocks.LUT5_rmse
    zone_metrics, intervals = [], []
    for zone in (*ZONES, 'All'):
        group = test if zone == 'All' else test[test.zone == zone]
        mse = mse_all.loc[sorted(group.physical_block.unique())]
        zone_metrics.append(transfer.summary(group, MODELS).assign(zone=zone, poses=len(group),
                                                                  sweeps=group.station.nunique(), physical_blocks=len(mse)))
        rng = np.random.default_rng(BOOTSTRAP_SEED)
        draws = rng.integers(len(mse), size=(BOOTSTRAP_DRAWS, len(mse)))
        boot, observed = np.sqrt(mse.to_numpy()[draws].mean(axis=1)), np.sqrt(mse.mean()).to_numpy()
        row = dict(zone=zone, model=MODELS, physical_blocks=len(mse))
        for baseline in ('M0', 'LUT5'):
            i = MODELS.index(baseline)
            bounds = np.quantile(boot-boot[:, [i]], [.025, .975], axis=0)
            suffix = '' if baseline == 'M0' else '_vs_LUT5'
            row.update({f'delta_block_rmse_vs_{baseline}': observed-observed[i],
                        f'ci95_lo{suffix}': bounds[0], f'ci95_hi{suffix}': bounds[1]})
        intervals.append(pd.DataFrame(row))
    return pd.concat(zone_metrics, ignore_index=True), pd.concat(intervals, ignore_index=True), blocks.sort_values('dx_m_mean').reset_index()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--measurement-rt-zip', type=Path)
    parser.add_argument('--ffd-zip', type=Path)
    args = parser.parse_args()
    if (args.measurement_rt_zip is None) != (args.ffd_zip is None):
        parser.error('Provide both original ZIP paths or neither')

    poses, support, snapshot, archives, mapping = load_inputs(args)
    counts, test_counts = split_poses(poses)
    curves, gaps = transfer.periodic_sweeps(support)
    for axis in ('global', 'theta_rad', 'dx_m'):
        knots = np.array([0.]) if axis == 'global' else np.array([poses[axis].min(), poses[axis].max()])
        for family in FAMILIES:
            pred = predict_knot_model(poses, curves, axis, knots, np.zeros((len(knots), 3)), family)
            np.testing.assert_allclose(pred, poses.q, rtol=0, atol=transfer.EPS+1e-14)

    train, val = poses[poses.split == 'train'], poses[poses.split == 'val']
    selected, trials = tune_3zone(train, val, curves)
    poses['Ideal'], poses['M0'] = np.cos(2*poses.yaw_rad), poses.q
    for model, (choice, knots, params, _, _) in selected.items():
        poses[model] = predict_knot_model(poses, curves, KNOT_MODELS[model][0], knots, params, choice['family'])
    poses['LUT5'] = transfer.lut(train, poses)
    metrics, sweeps = evaluate(poses, gaps)
    bounded = poses[[*MODELS, REF]].to_numpy()
    if len(trials) != 32 or not np.all(np.isfinite(bounded) & (abs(bounded) <= 1+1e-12)):
        raise ValueError('Invalid search grid or out-of-range predictions')
    zone_metrics, boot, blocks = test_tables(poses[poses.split == 'test'])
    poses['theta_deg'] = np.rad2deg(poses.theta_rad)
    cols = ['station', 'physical_block', 'rf_dir', 'pose_id', 'split', 'zone', 'dx_m', 'x_m', 'y_m', 'theta_deg',
            'psi_deg', 'yaw_source', 's_meas', 'epoch_n', 'epoch_sd', 'q', *MODELS, REF]
    root = Path(__file__).resolve().parent
    if any(transfer.sha256(root/name) != digest for name, digest in snapshot.items()):
        raise ValueError('A frozen input changed during execution')
    args.out.mkdir(parents=True, exist_ok=False)
    tables = dict(metrics=metrics, sweeps=sweeps, predictions=poses[cols], physical_block_rmse=blocks,
                  validation_trials=pd.DataFrame(trials), zone_metrics=zone_metrics, test_bootstrap=boot,
                  fitted_knots=pd.DataFrame(fitted_knot_rows(selected)))
    for name, table in tables.items():
        table.to_csv(args.out/f'{name}.csv', index=False)
    record = dict(created_kst=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds'), exit_code=0,
                  command=['python', *sys.argv], versions=dict(numpy=np.__version__, scipy=scipy.__version__, pandas=pd.__version__),
                  source_sha256=transfer.sha256(Path(__file__)), frozen_files_sha256=snapshot, original_archive_sha256=archives,
                  output_sha256={p.name:transfer.sha256(p) for p in sorted(args.out.glob('*.csv'))},
                  split=counts.to_dict('index'), test_zones=test_counts.to_dict('index'), height_m=HEIGHT_M,
                  zone_abs_dx_edges_m=DISTANCE_EDGES_M, train_stations=sorted(TRAIN), validation_stations=sorted(VAL),
                  selected_fits={name:fit[0] for name, fit in selected.items()}, mapping=mapping,
                  bootstrap=dict(unit='paired physical block within each reported zone', seed=BOOTSTRAP_SEED, draws=BOOTSTRAP_DRAWS),
                  audit_notes=[
                      'Train measurements fit each knot; validation alone selects family and ridge. Test is scored afterward.',
                      'Radial groups fit a common representative knot at the mean of train station angles; holdout uses actual angles.',
                      'Each independent knot uses the original group-mean residual scaling and ridge penalty.',
                      'TX0_swapped was selected upstream with data from all 26 sweeps; this is a retrospective in-corridor comparison.',
                      'LUT26 uses all measurements and is an in-sample reference only.',
                  ])
    (args.out/'run_info.json').write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(metrics.loc[metrics.split.isin(['test','in_sample_all'])].round(5).to_string(index=False))
    print(zone_metrics.pivot(index='model', columns='zone', values='block_rmse')[['Near','Mid','Far','All']].round(5).to_string())


if __name__ == '__main__':
    main()
