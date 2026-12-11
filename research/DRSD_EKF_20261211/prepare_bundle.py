"""Join verified RF packets, route-excluded MB inputs, and frozen baseline replays."""
import argparse
import json
from pathlib import Path

import numpy as np
import yaml

from metrics import audit_alignment
from run_track_a import CONFIG, json_write, load_runtime, manifest_check, provenance, sha


def read_json(path):
    return json.loads(path.read_bytes())


def read_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return dict(archive)


def checked(root, record):
    path = root / record['path']
    if sha(path) != record['sha256']:
        raise ValueError(f'input checksum mismatch for {path}')
    return path


def binding(root, path):
    return dict(path=path.relative_to(root).as_posix(), sha256=sha(path))


def quadratic(nu, H, P, R):
    S = H @ P @ H.swapaxes(1, 2) + R
    S = 0.5 * (S + S.swapaxes(1, 2))
    return np.einsum('ni,ni->n', nu, np.linalg.solve(S, nu[..., None])[..., 0])


def baseline_bb(D, case, bias, model, legacy):
    """Use saved BB_ORIG where available, otherwise replay the pinned exp_pb baseline."""
    archived = legacy.C.ROOT / 'traces' / f'{case}_{bias}_CONTROL.npz'
    if archived.is_file():
        ref = legacy.C.load_control(case, bias)
        j = ref['jb']
        H, PP, R, nu = (ref[k][:, j] for k in ('H', 'Pprior', 'R', 'nu'))
        nis = quadratic(nu, H, PP, R)
        trace = (ref['x'][:, j], ref['P'][:, j], ref['acc'][:, j], nis, nu[:, 1])
        source = dict(original_trace_sha256=sha(archived), reference_scope='archived CONTROL')
    else:
        mu = D['mu']['BB']
        D['acc'] = legacy.PB.gated_mask(D['z'], mu, D['R'], D['ds'], D['gy'], D['dt'],
                                        D['x0'], D['P0'], D['spec'], model)
        X, P, _, _ = legacy.PB.run(D, mu, dict(mode='orig'), model)
        pre_x, pre_P = np.empty_like(X), np.empty_like(P)
        pre_x[0], pre_P[0] = D['x0'], D['P0']
        for k in range(1, len(X)):
            pre_x[k], pre_P[k] = legacy.C.predict_one(X[k - 1], P[k - 1], D['ds'][k], D['gy'][k], D['dt'][k])
        h, H = zip(*(model.batch(pre_x[k:k + 64], D['spec']) for k in range(0, len(X), 64)))
        nu = D['z'] - np.concatenate(h) - mu
        nis = quadratic(nu, np.concatenate(H), pre_P, D['R'])
        trace = (X, P, D['acc'], nis, nu[:, 1])
        source = dict(verified_baseline_recipe_sha256=sha(Path(legacy.PB.__file__)),
                      reference_scope='pinned exp_pb independently evaluated on recovered inputs')
    return trace, source


def bb_comparison(D, trace, legacy, model):
    X, P, L = legacy.run(D, 'BB', 'orig', 'self', model=model)
    ref_x, ref_P, ref_used, ref_nis, _ = trace
    dx = float(np.max(np.abs(X - ref_x)))
    dp = float(np.max(np.abs(P - ref_P)))
    dn = float(np.max(np.abs(L['nis'] - ref_nis)))
    mismatch = int(np.count_nonzero(L['used'] != ref_used))
    if max(dx, dp, dn) >= 1e-10 or mismatch or not np.isfinite([dx, dp, dn]).all():
        raise ValueError(f"BB_ORIG parity {D['case']} {D['bias']}: {dx=}, {dp=}, {dn=}, {mismatch=}")
    return dict(state_max_abs=dx, covariance_max_abs=dp, nis_max_abs=dn, mask_mismatches=mismatch)


def transfer_parity(comparisons, method, channel):
    selected = [p for p in comparisons if p['method'] == method and p['channel'] == channel]
    if len(selected) != 4 or not all(p['passed'] for p in selected):
        raise ValueError(f'missing archived transfer validation for {method} {channel}')
    return dict(state_max_abs=max(p['max_state_diff'] for p in selected),
                covariance_max_abs=max(p['max_covariance_diff'] for p in selected),
                nis_max_abs=max((p['max_nis_diff'] or 0.) for p in selected),
                mask_mismatches=sum(p['status_mismatch'] for p in selected))


def baseline_transfer(transfer, keys, config):
    case, channel, bias, seed = keys
    short = 'full' if channel == 'Full' else 'los'
    filename = f'{case}_{short}_{bias}_seed{seed}.npz'
    parent, with_record, wrapper_sha = transfer['traces'][filename]
    path = checked(parent, with_record)
    ref = read_npz(path)
    arms = [('DR', 'DR4'), ('S4', 'S4')]
    if channel == 'Native LoS':
        arms.append(('R0', 'J4_NATIVE_LOS'))
    fields, checks = {}, {}
    for arm, method in arms:
        prefix = method.lower()
        used = ref[f'{prefix}_status'] == 'APPLIED'
        fields.update({f'{arm}_{key}': data for key, data in zip(
            ('X', 'P', 'range_used', 'pol_used', 'pol_nis', 'pol_residual'),
            (ref[f'{prefix}_X'], ref[f'{prefix}_P'], used if arm == 'R0' else np.zeros_like(used),
             used, ref[f'{prefix}_nis'], ref[f'{prefix}_polarization_residual']))})
        checks[arm] = dict(status='PASS', source_sha=config['r0_source_sha'] if arm == 'R0' else config['s4_source_sha'],
                           verified_baseline_recipe_sha256=wrapper_sha,
                           reference_scope='archive-validated original four-state algorithm transfer',
                           transfer_output_sha256=with_record['sha256'],
                           **transfer_parity(transfer['original_checks'], method, channel))
    return (ref['t_s'], ref['pose_id']), fields, checks


def build(args):
    config = yaml.safe_load(CONFIG.read_bytes())
    meta = provenance(config)
    inventory = args.raw / 'input_inventory_96.json'
    raw = read_json(inventory)
    timing = read_json(args.raw / 'time_alignment_audit.json')
    time_checks = {(x['case'], x['bias']): x for x in timing['alignment']}
    donor = read_json(args.donor / 'recipe_receipt.json')
    if donor['status'] != 'PASS_RECIPE_PARITY_AND_5_NEW_HELD_INFERENCES':
        raise ValueError('LORO donor archive parity is missing')
    donor_cases = {item['case']: item for item in donor['results']}
    j4 = read_json(args.j4_parity)
    if j4['status'] != 'PASS' or j4['archived_run_source_commit'] != config['r0_source_sha']:
        raise ValueError('J4 direct-path archive comparison unavailable')
    transfer_receipt_path = args.controls / 'TRANSFER_RECEIPT.json'
    transfer_receipt = read_json(transfer_receipt_path)
    if transfer_receipt['status'] != 'PASS_TRANSFER_EXACT_CONDITION_GRID' or transfer_receipt['input_inventory_sha256'] != sha(inventory):
        raise ValueError('control transfer must replay the same input inventory')
    traces = {}
    for path, digest in transfer_receipt['route_receipts'].items():
        receipt_path = checked(args.controls, dict(path=path, sha256=digest))
        receipt = read_json(receipt_path)
        for rec in receipt['output_files']:
            if rec['path'] not in traces or receipt_path.is_relative_to(args.controls):
                traces[rec['path']] = (receipt_path.parent, rec, receipt['wrapper_sha256'])
    transfer = dict(traces=traces, original_checks=transfer_receipt['historical_parity_comparisons'])
    canonical = {tuple(o[k] for k in ('case', 'channel', 'bias', 'seed')): o
                 for o in transfer_receipt['canonical_packet_overrides']}
    assert timing['status'] == 'PASS_RAW_RF_AND_MOTION'
    legacy = load_runtime(args.reflect)
    model = legacy.C.base_model()
    P0 = legacy.C.load_control('R2_aB_m0', 'B0')['Pprior'][0, 0]
    lod = np.asarray(j4['R0'])
    args.out.mkdir(parents=True, exist_ok=False)
    results = []
    for record in raw['conditions']:
        key = tuple(record[k] for k in ('case', 'channel', 'bias', 'seed'))
        case, channel, bias, seed = key
        route = case.split('_')[0]
        rf = read_npz(checked(args.raw, record['rf']))
        motion = read_npz(checked(args.raw, record['motion']))
        packet_override = canonical.get(key)
        if packet_override:
            rf = read_npz(checked(args.controls, dict(path=packet_override['rf_path'],
                                                    sha256=packet_override['source_rf_sha256'])))
            motion = read_npz(checked(args.controls, dict(path=packet_override['motion_path'],
                                                        sha256=packet_override['source_motion_sha256'])))
        timing = time_checks[case, bias]
        audit_alignment(motion['t'], motion['pose_id'], rf['rf_t'], rf['rf_pose_id'], motion['dt'])
        raw_packet = dict(motion, **rf)
        raw_packet.pop('fp_tap', None)
        raw_packet['x0'] = np.r_[motion['x0'], 0.]
        raw_packet['P0'] = P0
        z = rf['z']
        base_keys, controls, checks = baseline_transfer(transfer, key, config)
        base_t, base_ids = base_keys
        if not np.array_equal(base_ids, motion['pose_id']) or np.max(np.abs(base_t - motion['t'])) >= 1e-12:
            raise ValueError(f'reference and estimator timelines differ {key}')
        train = []
        if channel == 'Full':
            stat = donor_cases[case]
            if stat['bound_rf_packet']['sha256'] != record['rf']['sha256']:
                raise ValueError(f'LORO donor input hash differs {case}')
            d = read_npz(checked(args.donor, stat))
            if not np.array_equal(d['pose_id'], motion['pose_id']) or np.max(np.abs(d['t'] - motion['t'])) >= 1e-12:
                raise ValueError(f'LORO donor timeline differs {case}')
            train = stat['donor_training_routes']
            if set(train) != set(config['routes']) - {route}:
                raise ValueError(f'LORO donor routes differ {case}')
            raw_packet.update(mu_bb=d['mu_bb'], mu_mb=d['mu_mb'], R=d['R'])
            D = dict(raw_packet, case=case, bias=bias,
                     anchor=rf['anchor_xyz'][:2],
                     spec=dict(anchor=rf['anchor_xyz'], robot_z_m=float(rf['robot_z_m']),
                               mount_deg=float(case.split('_m')[-1])),
                     mu=dict(BB=d['mu_bb'], MB=d['mu_mb']))
            trace, source = baseline_bb(D, case, bias, model, legacy)
            X, P, used, nis, residual = trace
            checks['BB_ORIG'] = dict(status='PASS', source_sha=config['bb_orig_source_sha'],
                                     **source, **bb_comparison(D, trace, legacy, model))
            controls.update(BB_ORIG_X=X, BB_ORIG_P=P, BB_ORIG_range_used=used, BB_ORIG_pol_used=used,
                            BB_ORIG_pol_nis=nis, BB_ORIG_pol_residual=residual)
        else:
            raw_packet.update(mu_bb=np.zeros_like(z), mu_mb=np.zeros_like(z), R=np.broadcast_to(lod, (len(z), 2, 2)))
        name = f"{case}_{'full' if channel == 'Full' else 'los'}_{bias}_seed{seed}"
        data_path, a0_path, audit_path = [args.out / (name + suffix) for suffix in ('.npz', '_a0.npz', '_audit.json')]
        np.savez_compressed(data_path, **raw_packet)
        np.savez_compressed(a0_path, t=motion['t'], pose_id=motion['pose_id'], **controls)
        data, a0 = binding(args.out, data_path), binding(args.out, a0_path)
        align = dict(status='PASS', observation_rows_verified_against_rf=True, control_rows_verified_against_dr=True,
                     rf_original_sha256=record['raw_source']['sha256'], dr_original_sha256=timing['dr_timeline_sha256'],
                     one_step_shift_detected=timing['shifted_pose_ids_detected'],
                     motion_packet_sha256=(packet_override['source_motion_sha256'] if packet_override else record['motion']['sha256']),
                     canonical_archive_override=packet_override, persisted_alignment=timing)
        json_write(audit_path, dict(condition=key, data_sha256=data['sha256'], a0_sha256=a0['sha256'],
                                    alignment=align, control_parity=checks, donor_training_routes=train), meta)
        results.append(dict(case=case, channel=channel, bias=bias, seed=seed, data=data, a0=a0,
                            source_audit=binding(args.out, audit_path)))
        print(f'paired {len(results)}/{len(raw["conditions"])} {name}', flush=True)
    manifest = args.out / 'paired_inputs.json'
    json_write(manifest, dict(conditions=results, raw_inventory_sha256=sha(inventory),
                              baseline_transfer_receipt_sha256=sha(transfer_receipt_path),
                              donor_receipt_sha256=sha(args.donor / 'recipe_receipt.json')), meta)
    _, report = manifest_check(manifest, config)
    json_write(args.out / 'preflight.json', report, meta)
    print(f'{report["status"]}: {report["supplied_conditions"]} conditions', flush=True)
    return 0 if report['status'] == 'PASS' else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('raw', 'donor', 'controls', 'j4-parity', 'reflect', 'out'):
        parser.add_argument('--' + name, type=lambda value: Path(value).resolve(), required=True)
    raise SystemExit(build(parser.parse_args()))
