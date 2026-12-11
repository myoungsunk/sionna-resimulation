"""Extend the checksummed Track A packet grid with frozen-recipe DR draws."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import platform
from shutil import copyfile
import sys

import numpy as np
import scipy
import yaml

from research.RA_SWFG_20261211.preflight import TRACK_A_CONFIG, git, load_runtime
from prepare_bundle import binding, bb_comparison, quadratic, read_json, read_npz
from run_track_a import audit_alignment, json_write, manifest_check, sha


KEYS = ('case', 'channel', 'bias', 'seed')
MOTION = ('ds', 'gy', 'dt', 'x0')
CONTROL = ('ds_odom', 'dtheta_gyro', 'dt_s', 'initial_pose')
TRACE = ('X', 'P', 'range_used', 'pol_used', 'pol_nis', 'pol_residual')
ASSETS = ('data', 'a0', 'source_audit')
STATE = {}


def init_worker(reflect, s4, repo):
    sys.path.insert(0, str(s4))
    from transfer_s4_dr import replay_direct, recursive

    sys.path.insert(0, str(repo / 'research/EKF4_RANGE_S_STAGED_20261014'))
    legacy = load_runtime(reflect)
    import r2_bias_replay as r2

    historical = read_json(repo / 'research/EKF3_INDEPENDENT_20261013/P0_INPUT_MANIFEST.json')
    STATE.update(legacy=legacy, observer=legacy.C.base_model(), r2=r2, lut=r2.FrozenLut(root=repo),
                 recursive=recursive, replay_direct=replay_direct,
                 geometry={row['id']: row for row in historical['cases']})


def max_difference(a, b):
    if a.shape != b.shape or not np.array_equal(np.isnan(a), np.isnan(b)):
        raise ValueError('comparison arrays differ in shape or NaN mask')
    finite = ~np.isnan(a)
    if not (np.isfinite(a[finite]).all() and np.isfinite(b[finite]).all()):
        raise ValueError('nonfinite value outside explicit NaN mask')
    return float(np.max(np.abs(a[finite] - b[finite]), initial=0.))


def motion(data, bias, seed):
    legacy, r2 = STATE['legacy'], STATE['r2']
    truth = data['gt'][:, :3]
    values = legacy.PB.build_controls(data['t'], truth, bias, seed)
    other, initial = r2.build_positive_bias_controls(data['t'], truth, bias, seed)
    if not np.array_equal(other['t_s'], data['t']):
        raise ValueError('motion recipe changed packet clock')
    cross = {name: max_difference(actual, expected) for name, actual, expected in
             zip(MOTION, values, (*(other[name] for name in CONTROL[:3]), initial), strict=True)}
    if max(cross.values()) > 1e-13:
        raise ValueError(f'motion recipes disagree for {bias}/{seed}: {cross}')
    ds, gy, dt, x0 = values
    return dict(ds=ds, gy=gy, dt=dt, x0=np.r_[x0, 0.]), cross


def bb_recipe(data, case, bias, spec):
    # The legacy archive selector keys on case+bias and cannot select by seed.
    legacy, observer = STATE['legacy'], STATE['observer']
    mu = data['mu_bb']
    D = dict(data, case=case, bias=bias, anchor=spec['anchor'][:2], spec=spec,
             mu={'BB': mu, 'MB': data['mu_mb']})
    D['acc'] = legacy.PB.gated_mask(D['z'], mu, D['R'], D['ds'], D['gy'], D['dt'],
                                    D['x0'], D['P0'], D['spec'], observer)
    X, P, _, _ = legacy.PB.run(D, mu, {'mode': 'orig'}, observer)
    pre_x, pre_P = np.empty_like(X), np.empty_like(P)
    pre_x[0], pre_P[0] = D['x0'], D['P0']
    for k in range(1, len(X)):
        pre_x[k], pre_P[k] = legacy.C.predict_one(X[k - 1], P[k - 1], D['ds'][k], D['gy'][k], D['dt'][k])
    h, H = zip(*(observer.batch(pre_x[k:k + 64], spec) for k in range(0, len(X), 64)))
    nu = D['z'] - np.concatenate(h) - mu
    trace = (X, P, D['acc'], quadratic(nu, np.concatenate(H), pre_P, D['R']), nu[:, 1])
    return (trace[0], trace[1], trace[2], *trace[2:]), bb_comparison(D, trace, legacy, observer)


def baseline(data, case, channel, bias):
    spec = dict(id=case, route=case.split('_')[0], anchor=data['anchor_xyz'].tolist(),
                robot_z_m=float(data['robot_z_m']), mount_deg=float(case.rsplit('_m', 1)[1]))
    frozen = STATE['geometry'].get(case, spec)
    if not (np.max(np.abs(np.asarray(frozen['anchor']) - spec['anchor'])) < 1e-12 and
            frozen['robot_z_m'] == spec['robot_z_m'] and frozen['mount_deg'] == spec['mount_deg']):
        raise ValueError(f'archived geometry mismatch: {case}')
    controls = dict(zip(CONTROL, (data['ds'], data['gy'], data['dt'], data['x0'][:3]), strict=True))
    methods = {'S4': 'S4', 'DR': 'DR4'}
    if channel == 'Native LoS':
        methods['R0'] = 'J4'
    traces = {}
    for arm, method in methods.items():
        args = (STATE['r2'], STATE['lut'], frozen)
        if arm == 'R0':
            X, P, status, nis, residual = STATE['replay_direct'](*args, controls, data['z'])
        else:
            X, P, status, nis, residual = STATE['recursive'](*args, method, controls, data['z'])
        if arm == 'DR':
            valid = np.all(status == 'DR_ONLY') and np.isnan(nis).all()
        else:
            valid = np.isin(status, ('APPLIED', 'REJECT')).all() and np.isfinite(nis).all()
        if not valid:
            raise ValueError(f'invalid control output {case} {channel} {bias} {arm}')
        pol = status == 'APPLIED'
        traces[arm] = (X, P, pol if arm == 'R0' else np.zeros_like(pol), pol, nis, residual)
    independent_bb = None
    if channel == 'Full':
        traces['BB_ORIG'], independent_bb = bb_recipe(data, case, bias, spec)
    return traces, independent_bb


def compare_seed0(root, row):
    key = tuple(row[name] for name in KEYS)
    data = read_npz(root / row['data']['path'])
    generated, cross = motion(data, key[2], 0)
    motion_delta = {name: max_difference(data[name], value) for name, value in generated.items()}
    if max(motion_delta.values()) > 1e-13:
        raise ValueError(f'frozen seed-0 motion mismatch {key}: {motion_delta}')
    traces, bb = baseline(data, *key[:3])
    archive = read_npz(root / row['a0']['path'])
    parity = {}
    for arm, values in traces.items():
        refs = [archive[f'{arm}_{field}'] for field in TRACE]
        X, P, used_range, used_pol, nis, residual = values
        dx, dp = max_difference(X, refs[0]), max_difference(P, refs[1])
        dm = int(np.count_nonzero(used_range != refs[2]) + np.count_nonzero(used_pol != refs[3]))
        dn, dr = max_difference(nis, refs[4]), max_difference(residual, refs[5])
        bounds = (1e-10, 1e-10, 1e-10, 1e-10) if arm == 'BB_ORIG' else (1e-7, 1e-8, 1e-7, 1e-7)
        if any(value >= limit for value, limit in zip((dx, dp, dn, dr), bounds, strict=True)) or dm:
            raise ValueError(f'frozen seed-0 control mismatch {key}/{arm}: {dx, dp, dn, dr, dm}')
        parity[arm] = dict(state_max_abs=dx, covariance_max_abs=dp, nis_max_abs=dn,
                           residual_max_abs=dr, mask_mismatches=dm)
    return dict(condition=key, motion_max_abs=motion_delta, motion_cross_recipe_max_abs=cross,
                control_parity=parity, independent_bb_recipe_parity=bb)


def build_seed(root, out, row, seed, seed0, recipes, meta):
    case, channel, bias, _ = (row[name] for name in KEYS)
    key = (case, channel, bias, seed)
    original = read_npz(root / row['data']['path'])
    generated, cross = motion(original, bias, seed)
    if np.array_equal(generated['x0'], original['x0']):
        raise ValueError(f'new seed did not change the frozen initial-pose draw {key}')
    data = {**original, **generated}
    aligned = audit_alignment(data['t'], data['pose_id'], data['rf_t'], data['rf_pose_id'], data['dt'])
    for ticks, ids in ((np.roll(data['rf_t'], 1), data['rf_pose_id']),
                       (data['rf_t'], np.roll(data['rf_pose_id'], 1))):
        try:
            audit_alignment(data['t'], data['pose_id'], ticks, ids, data['dt'])
        except ValueError:
            continue
        raise ValueError(f'injected RF offset accepted for {key}')
    traces, bb = baseline(data, case, channel, bias)
    stem = Path(row['data']['path']).stem.removesuffix('seed0') + f'seed{seed}'
    data_path, a0_path, audit_path = [out / (stem + suffix) for suffix in ('.npz', '_a0.npz', '_audit.json')]
    np.savez_compressed(data_path, **data)
    arrays = {f'{arm}_{field}': value for arm, values in traces.items()
              for field, value in zip(TRACE, values, strict=True)}
    np.savez_compressed(a0_path, t=data['t'], pose_id=data['pose_id'], **arrays)
    d, a0 = binding(out, data_path), binding(out, a0_path)
    proof = read_json(root / row['source_audit']['path'])
    controls = {}
    for arm in traces:
        controls[arm] = dict(status='PASS', source_sha=proof['control_parity'][arm]['source_sha'],
                             verified_baseline_recipe_sha256=recipes[arm],
                             reference_scope='recipe checked on frozen seed 0; generated input variant',
                             **(bb if arm == 'BB_ORIG' else seed0['control_parity'][arm]))
    origin = proof['alignment']
    alignment = dict(**aligned, status='PASS', observation_rows_verified_against_rf=True,
                     control_rows_verified_against_dr=True, one_step_shift_detected=True,
                     rf_original_sha256=origin['rf_original_sha256'],
                     dr_original_sha256=origin['dr_original_sha256'],
                     template_source_audit_sha256=row['source_audit']['sha256'],
                     template_paired_data_sha256=row['data']['sha256'],
                     shared_rf_gt_and_donor_fields=sorted(set(original) - set(MOTION)),
                     motion_generator_recipe_sha256=recipes['BB_ORIG'],
                     motion_cross_recipe_max_abs=cross, injected_offsets_rejected=2)
    json_write(audit_path, dict(condition=key, data_sha256=d['sha256'], a0_sha256=a0['sha256'], alignment=alignment,
                                control_parity=controls, donor_training_routes=proof['donor_training_routes']), meta)
    return dict(zip(KEYS, key), data=d, a0=a0, source_audit=binding(out, audit_path))


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ('inputs', 'reflect', 's4', 'out'):
        parser.add_argument('--' + name, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('--workers must be positive')
    started = datetime.now(timezone.utc).isoformat()
    track_b_cfg = Path(__file__).with_name('track_b.yaml')
    config = yaml.safe_load(track_b_cfg.read_bytes())
    origin_sha = sha(args.inputs)
    if origin_sha != config['paired_input_manifest_sha256'] or sha(TRACK_A_CONFIG) != config['track_a_config_yaml_sha256']:
        raise ValueError('seed-0 inputs or Track A settings do not match their frozen pin')
    track_a = yaml.safe_load(TRACK_A_CONFIG.read_bytes())
    _, admission = manifest_check(args.inputs, track_a)
    if admission['status'] != 'PASS':
        raise ValueError(f'seed-0 input preflight failed: {admission}')
    sys.path.insert(0, str(args.s4))
    from transfer_s4_dr import verify_archive
    _, repo, source, s4_manifest_sha, _ = verify_archive()
    init_worker(args.reflect, args.s4, repo)
    script = Path(__file__).resolve()
    meta = dict(git_sha=git(['rev-parse', 'HEAD']), config_yaml_sha256=sha(track_b_cfg),
                seeds=config['final_seeds'], generator_sha256=sha(script),
                generator_committed=not bool(git(['status', '--porcelain', '--', str(script)])))
    legacy = STATE['legacy']
    recipes = dict.fromkeys(('DR', 'S4', 'R0'), sha(args.s4 / 'transfer_s4_dr.py'))
    recipes['BB_ORIG'] = sha(Path(legacy.PB.__file__))
    original = read_json(args.inputs)
    rows = original['conditions']
    args.out.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker,
                             initargs=(args.reflect, args.s4, repo)) as pool:
        parity = [task.result() for task in (list(pool.submit(compare_seed0, args.inputs.parent, row) for row in rows))]
        print(f'Seed-0 recipe parity passed for {len(parity)} conditions.', flush=True)
        json_write(args.out / 'seed0_recipe_parity.json', dict(status='PASS', condition_count=len(parity),
                                                              conditions=parity), meta)
        for row in rows:
            for asset in ASSETS:
                relative = row[asset]['path']
                copyfile(args.inputs.parent / relative, args.out / relative)
        tasks = [pool.submit(build_seed, args.inputs.parent, args.out, row, seed, proof, recipes, meta)
                 for row, proof in zip(rows, parity, strict=True) for seed in meta['seeds'] if seed != 0]
        generated = []
        for task in tasks:
            generated.append(task.result())
            if len(generated) % 32 == 0:
                print(f'Generated {len(generated)}/{len(tasks)} conditions.', flush=True)
    manifest = args.out / 'paired_inputs.json'
    receipt = args.out / 'reproduction_receipt.json'
    json_write(receipt, dict(status='PASS', exit_code=0, started_utc=started,
                             finished_utc=datetime.now(timezone.utc).isoformat(), command=sys.argv,
                             runtime=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
                             original_input_manifest_sha256=origin_sha, expected_conditions=len(rows) * len(meta['seeds']),
                             original_conditions=len(rows), generated_conditions=len(generated),
                             seed0_recipe_parity_sha256=sha(args.out / 'seed0_recipe_parity.json'),
                             recipes_sha256=recipes, s4_archive_manifest_sha256=s4_manifest_sha,
                             s4_archive_commit=source['source_commit'],
                             seed_scope='independent sensor RNG draws over fixed RF and ground-truth trajectories',
                             output_sha256={item[asset]['path']: item[asset]['sha256']
                                            for item in (*rows, *generated) for asset in ASSETS}), meta)
    extras = {name: original[name] for name in ('raw_inventory_sha256', 'baseline_transfer_receipt_sha256',
                                               'donor_receipt_sha256')}
    json_write(manifest, dict(**extras, status='PASS', conditions=sorted((*rows, *generated),
                             key=lambda row: tuple(row[name] for name in KEYS)),
                             original_input_manifest_sha256=origin_sha, generation_receipt_sha256=sha(receipt)), meta)
    _, final = manifest_check(manifest, {**track_a, 'seeds': meta['seeds']})
    json_write(args.out / 'preflight.json', final, meta)
    if final['status'] != 'PASS':
        raise ValueError(f'extended grid preflight failed: {final}')
    print(f'PASS {final["supplied_conditions"]} conditions. {manifest}', flush=True)


if __name__ == '__main__':
    main()
