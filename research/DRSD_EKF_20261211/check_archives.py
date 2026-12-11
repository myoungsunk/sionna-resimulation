"""Bounded verification against available original traces, with no performance tuning."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from metrics import audit_alignment
from replay import gate_invariance, range_observer
from run_track_a import CONFIG, json_write, load_runtime, provenance, sha, source_range_offset
from update import UpdateConfig


RF_SOURCE = '047cce2acb244ec2d7badc563345ccdd1f48613f'


def check_keys(legacy, rf_keys):
    assets = {case['case']: case for case in json.loads((rf_keys / 'CASES.json').read_text())}
    records = []
    for case, meta in sorted(assets.items()):
        t_path = rf_keys / 'INPUTS' / f'timeline_{case[:2]}_Tnone.csv'
        s_path = rf_keys / case / 'SAMPLES.json'
        timeline = pd.read_csv(t_path)
        samples = json.loads(s_path.read_text())
        ref = legacy.C.load_control(case, 'B0')
        ids = timeline['pose_id'].to_numpy()
        if sha(s_path) != meta['samples_sha256'] or len(samples) != meta['poses']:
            raise ValueError(f'RF sample manifest mismatch {case}')
        if not np.array_equal(timeline['idx'], np.arange(len(timeline))):
            raise ValueError(f'timeline rows are missing or duplicated {case}')
        rf_ids = np.asarray([samples[i]['pose_id'] for i in ids])
        rf_xyz = np.asarray([[samples[i][col] for col in ('x', 'y', 'yaw_body_deg')] for i in ids])
        dr_xyz = timeline[['x', 'y', 'yaw_body_deg']].to_numpy()
        if not np.allclose(dr_xyz[:, :2], ref['truth_scoring_only'][:, :2], atol=1e-10, rtol=0):
            raise ValueError(f'DR archive pose drift {case}')
        if np.max(np.abs(legacy.wrap(np.deg2rad(dr_xyz[:, 2]) - ref['truth_scoring_only'][:, 2]))) > 1e-10:
            raise ValueError(f'DR archive yaw drift {case}')
        xy = float(np.max(np.abs(rf_xyz[:, :2] - dr_xyz[:, :2])))
        yaw = float(np.max(np.abs((rf_xyz[:, 2] - dr_xyz[:, 2] + 180.) % 360. - 180.)))
        if xy > 1e-6 or yaw > 1e-5:
            raise ValueError(f'RF sample pose mismatch {case}: {xy=}, {yaw=}')
        _, _, dt, _ = legacy.PB.build_controls(ref['t_s'], ref['truth_scoring_only'][:, :3], 'B0', seed=0)
        second = timeline['t_s'].to_numpy()
        audit = audit_alignment(ref['t_s'], ref['pose_id'], second, rf_ids, dt)
        try:
            audit_alignment(ref['t_s'], ref['pose_id'], second, np.roll(rf_ids, 1), dt)
        except ValueError:
            pass
        else:
            raise AssertionError('positive control did not detect a one-row shift')
        records.append(dict(case=case, rf_pose_source_sha256=sha(s_path), dr_timeline_sha256=sha(t_path),
                            original_full_H_sha256=meta['input_H_sha256'], original_los_H_sha256=meta['H_sha256'],
                            shifted_pose_ids_detected=True, max_xy_error_m=xy, max_yaw_error_deg=yaw, **audit))
    return dict(status='PASS_ARCHIVED_KEYS', rf_source_git_sha=RF_SOURCE,
                verified_scope='original sample keys and geometry joined to archived E1 and DR timeline',
                conditions=records, raw_observation_values_redecoded=False)


def check_gates(legacy, model, case, bias):
    D = legacy.load(case, bias, model)
    _, _, L = legacy.run(D, 'MB', 'var', 'self', model=model)
    # The fixed-prior test is independent of the numeric nominal variance chosen for its fixture.
    nominal = np.median(D['R'].diagonal(axis1=1, axis2=2), axis=0)
    test = UpdateConfig(r_nom=nominal[0], s_nom=nominal[1], delta_r=.1, delta_s=1.5)
    checked = gate_invariance(D, L, model, test, legacy.GATE)
    if not checked['passed'] or not checked['max_posterior_state_change'] > 0:
        raise AssertionError(f'non-discriminating or failed A1 invariance test {checked}')
    # Match the fast sequential range row against the frozen physical observer over actual priors.
    xp = L['xp'][np.isfinite(L['nis'])]
    observe = range_observer(D['spec'], source_range_offset())
    errors = []
    for k in range(0, len(xp), 64):
        X = xp[k:k+64]
        h, H = model.batch(X, D['spec'])
        pairs = [observe(x) for x in X]
        errors.append((np.max(np.abs(h[:, 0] - [p[0] for p in pairs])),
                       np.max(np.abs(H[:, 0] - [p[1] for p in pairs]))))
    h_error, jac_error = np.max(errors, axis=0)
    if max(h_error, jac_error) > 1e-12:
        raise AssertionError(f'frozen range observer mismatch {h_error=} {jac_error=}')
    return dict(status='PASS_FIXED_PRIORS', case=case, bias=bias, prior_source='archived-input MB_VAR replay',
                joint_a1_mask_and_scalar_nis=True, range_observer_max_abs=float(h_error),
                range_jacobian_max_abs=float(jac_error), **checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reflect', type=Path, required=True)
    parser.add_argument('--rf-keys', type=Path)
    parser.add_argument('--case', default='R2_aA_m0')
    parser.add_argument('--bias', default='B0')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    meta = provenance(yaml.safe_load(CONFIG.read_text(encoding='utf-8')))
    legacy = load_runtime(args.reflect)
    args.out.mkdir(parents=True, exist_ok=False)
    if args.rf_keys is not None:
        json_write(args.out / 'time_alignment_audit.json', check_keys(legacy, args.rf_keys), meta)
    json_write(args.out / 'gate_invariance_test.json', check_gates(legacy, legacy.C.base_model(), args.case, args.bias), meta)


if __name__ == '__main__':
    main()
