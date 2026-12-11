"""Check the fixed input bundle, mounted observer and Schur algebra."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import yaml

from research.RA_SWFG_20261211.factors import dr_factor, range_factor
from research.RA_SWFG_20261211.marginal import covariance_block, marginalize


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'DRSD_EKF_20261211'))
from run_track_a import CONFIG as TRACK_A_CONFIG
from run_track_a import bind_condition, git, json_write, load_runtime, manifest_check, sha, source_range_offset


def audit_observer(model, truth, spec, eps, threshold, offset):
    states = np.column_stack([truth[:, :3], np.zeros(len(truth))])
    change = np.array([0., 0., eps, 0.])
    errors = np.empty(len(states))
    switched, nonfinite = 0, 0
    range_error = 0.
    for start in range(0, len(states), 64):
        block = states[start:start + 64]
        nominal, jac, diag = model.batch(block, spec, return_diagnostics=True)
        plus, _, dp = model.batch(block + change, spec, gradient=False, return_diagnostics=True)
        minus, _, dm = model.batch(block - change, spec, gradient=False, return_diagnostics=True)
        error = np.abs(jac[:, 1, 2] - (plus[:, 1] - minus[:, 1]) / (2 * eps))
        errors[start:start + len(block)] = error
        nonfinite += np.count_nonzero(~np.isfinite(error))
        changed = np.zeros(len(block), dtype=bool)
        for key in ('tap', 'strong_port'):
            changed |= (diag[key] != dp[key]) | (diag[key] != dm[key])
        switched += np.count_nonzero(changed)
        height = spec['anchor'][2] - spec['robot_z_m']
        for pose, prediction, derivative in zip(block, nominal[:, 0], jac[:, 0, :3]):
            residual, jacobian = range_factor(pose, prediction, spec['anchor'][:2], height, offset)
            range_error = max(range_error, abs(residual), float(np.max(np.abs(jacobian + derivative))))
    return dict(samples=len(states), max_abs_heading_jacobian_error=float(np.max(errors)),
                errors_at_or_above_threshold=np.count_nonzero(errors >= threshold), nonfinite=nonfinite,
                tap_or_strong_port_changes=switched, excluded_samples=0, max_range_model_error=range_error)


def audit_motion(data, transition, eps):
    i = int(np.flatnonzero(data['dt'] > 0)[len(data['dt']) // 2 - 1])
    state = np.r_[data['gt'][i - 1, :3], data['gt'][i, :3], np.radians(.2)]
    args = data['ds'][i], data['gy'][i], data['dt'][i], transition

    def residual(x):
        return dr_factor(x[:3], x[3:6], x[6], *args)

    _, left, right, bias = residual(state)
    numeric = [(residual(state + step)[0] - residual(state - step)[0]) / (2 * eps)
               for step in eps * np.eye(len(state))]
    return float(np.max(np.abs(np.column_stack(numeric) - np.hstack([left, right, bias]))))


def audit_schur():
    J = np.random.default_rng(0).normal(size=(15, 7))
    H = J.T @ J
    prior = marginalize(H, np.zeros(7), np.zeros(7), [0, 1, 2], heading_indices=[2, 5])
    covariance = covariance_block(H, prior.retained_indices)
    inverse = np.linalg.solve(H, np.eye(len(H)))
    expected = inverse[np.ix_(prior.retained_indices, prior.retained_indices)]
    return dict(scope='synthetic seven-coordinate fixture', min_information_eigenvalue=prior.minimum_eigenvalue,
                positive_definite=prior.is_positive_definite,
                asymmetry_max_abs=np.max(np.abs(prior.information - prior.information.T)),
                nonfinite=np.count_nonzero(~np.isfinite(prior.information)) + np.count_nonzero(~np.isfinite(covariance)),
                covariance_block_max_abs_error=np.max(np.abs(covariance - expected)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('inputs', 'reflect', 'out'):
        parser.add_argument(f'--{option}', required=True, type=Path)
    parser.add_argument('--source-lock', type=Path)
    args = parser.parse_args()
    config_path = HERE / 'track_b.yaml'
    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    from research.RA_SWFG_20261211.run import provenance

    git_sha, lock_hash = provenance(args.source_lock)
    started = datetime.now(timezone.utc).isoformat()
    if args.source_lock is None:
        for pin in ('track_a_execution_git_sha', 'track_a_reporting_git_sha'):
            subprocess.run(['git', '-C', HERE, 'merge-base', '--is-ancestor', config[pin], git_sha], check=True)
    manifest_hash = sha(args.inputs)
    if manifest_hash != config['paired_input_manifest_sha256'] or sha(TRACK_A_CONFIG) != config['track_a_config_yaml_sha256']:
        raise ValueError('input or Track A configuration differs from the pinned SHA-256')
    track_a_config = yaml.safe_load(TRACK_A_CONFIG.read_text(encoding='utf-8'))
    entries, input_check = manifest_check(args.inputs, track_a_config)
    if input_check['status'] != 'PASS':
        raise ValueError(json.dumps(input_check))
    seeds = sorted({key[3] for key in entries})
    if seeds != config['preflight_seeds']:
        raise ValueError('preflight seed matrix differs from the frozen input bundle')
    observer = load_runtime(args.reflect).C.base_model()
    from core import transition

    eps = config['jacobian']['step_rad']
    threshold = config['jacobian']['max_abs_error']
    rows = []
    for key, entry in sorted(entries.items()):
        case, channel, bias, seed = key
        if channel == 'Native LoS' and bias == 'B0':
            data, _, _ = bind_condition(args.inputs, key, entry)
            row = audit_observer(observer, data['gt'], data['spec'], eps, threshold, source_range_offset())
            rows.append(dict(case=case, mount_deg=data['spec']['mount_deg'], seed=seed, **row,
                             dr_factor_jacobian_max_abs_error=audit_motion(data, transition, eps)))
    marginal = audit_schur()
    passed = (len(rows) == 12 and all(
        row['max_abs_heading_jacobian_error'] < threshold and
        row['dr_factor_jacobian_max_abs_error'] < threshold and row['max_range_model_error'] < 1e-12 and
        row['nonfinite'] == row['tap_or_strong_port_changes'] == 0 for row in rows
    ) and marginal['positive_definite'] and marginal['asymmetry_max_abs'] == marginal['nonfinite'] == 0
        and marginal['covariance_block_max_abs_error'] < 1e-12)

    args.out.mkdir(parents=True, exist_ok=False)
    meta = dict(git_sha=git_sha, config_yaml_sha256=sha(config_path), seeds=seeds,
                paired_input_manifest_sha256=manifest_hash)
    result = args.out / 'jacobian_and_marg_audit.json'
    json_write(result, dict(
        status='PASS_CORE_PREFLIGHT' if passed else 'FAIL_CORE_PREFLIGHT',
        question=config['question'], role='IMPLEMENTER_SELF_CHECK', governance=config['governance'],
        track_a_execution_git_sha=config['track_a_execution_git_sha'],
        track_a_reporting_git_sha=config['track_a_reporting_git_sha'],
        exit_code=0 if passed else 1, started_utc=started, finished_utc=datetime.now(timezone.utc).isoformat(),
        command=sys.argv, input_conditions=len(entries), jacobian_channel='Native LoS', jacobian_bias='B0',
        source_lock_sha256=lock_hash,
        step_rad=eps, error_threshold=threshold, conditions=rows, synthetic_marginalization=marginal,
        missing_final_seeds=sorted(set(config['final_seeds']) - set(seeds))), meta)
    print(f'{result}  passed={passed}  conditions={len(rows)}')
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
