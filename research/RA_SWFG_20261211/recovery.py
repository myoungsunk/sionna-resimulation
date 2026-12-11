"""Admit the frozen Track A/B control replays for Track B v3."""

from dataclasses import fields
from pathlib import Path
import json
import platform
from types import SimpleNamespace

import numpy as np
import scipy

from research.RA_SWFG_20261211.preflight import sha
from replay import Replay


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def condition_key(row):
    return tuple(row[name] for name in ('case', 'channel', 'bias', 'seed'))


def condition_name(key):
    return '_'.join(map(str, key)).replace(' ', '_')


def check_metadata(receipt, expected):
    if any(receipt.get(name) != value for name, value in expected.items()):
        raise ValueError('incompatible replay provenance')


def check_file(root, relative, hashes):
    path = root / relative
    if relative not in hashes or sha(path) != hashes[relative]:
        raise ValueError(f'replay checksum mismatch {relative}')
    return path


def admit_b0(root, entries, metadata, source, starts, verify_parity, reference):
    path = root / 'b0_certificate.json'
    receipt = read(path)
    check_metadata(receipt, {field: metadata[field] for field in (
        'config_yaml_sha256', 'paired_input_manifest_sha256', 'seeds')})
    if (receipt['status'] != 'PASS' or receipt['exit_code'] != 0 or
            receipt['absolute_tolerance'] != 1e-12 or receipt['score_start_s'] != starts or
            receipt['track_a_run_manifest_sha256'] != sha(source / 'run_manifest.json')):
        raise ValueError('incompatible canonical B0 certificate')
    rows = {condition_key(row): row for row in receipt['conditions']}
    if (set(rows) != set(entries) or len(receipt['conditions']) != len(entries) or
            receipt['completed_conditions'] != len(entries) or receipt['expected_conditions'] != len(entries)):
        raise ValueError('incomplete canonical B0 certificate')
    for key, row in rows.items():
        if verify_parity(row['rows'], key, reference) != row['parity'] or len(row['rows']) != 5 * len(starts):
            raise ValueError(f'canonical B0 score proof mismatch {key}')
        expected = f'traces/{condition_name(key)}.npz'
        if row['trace_path'] != expected:
            raise ValueError(f'unexpected canonical B0 trace {key}')
        check_file(root, expected, receipt['output_sha256'])
    return rows, dict(sha256=sha(path), git_sha=receipt['git_sha'],
                      runtime=receipt['runtime'], verified_conditions=len(rows))


def load_b0(root, row, data):
    with np.load(root / row['trace_path'], allow_pickle=False) as source:
        check_indices(source, data)
        return {arm: Replay(**{field.name: source[f'{arm}_{field.name}'] for field in fields(Replay)})
                for arm in ('A1', 'A2')}


def check_indices(source, data):
    for key in ('t', 'pose_id'):
        if not np.array_equal(source[key], data[key]):
            raise ValueError(f'cached replay index mismatch {key}')


def admit_v2(root, entries, metadata, settings):
    """Verify the frozen delivery and the complete set of v2 baseline traces."""
    path = root / 'delivery_manifest.json'
    digest = sha(path)
    if digest != settings['v2_delivery_manifest_sha256']:
        raise ValueError('changed canonical v2 delivery manifest')
    receipt = read(path)
    expected = {field: metadata[field] for field in ('paired_input_manifest_sha256', 'seeds')}
    expected.update(git_sha=settings['v2_execution_git_sha'], config_yaml_sha256=settings['v2_config_yaml_sha256'])
    check_metadata(receipt, expected)
    check_metadata(receipt, dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__))
    if (receipt['exit_code'] != 0 or
            any(receipt[key] != len(entries) for key in ('expected_conditions', 'completed_conditions',
                                                         'matrix_conditions'))):
        raise ValueError('incomplete v2 delivery')
    cache = dict(root=root, hashes=receipt['output_sha256'], metadata=expected, receipt_sha256=digest)
    for key in entries:
        base = condition_name(key)
        for relative in (f'conditions/{base}.json', f'traces/B1_v2_{base}.npz'):
            check_file(root, relative, cache['hashes'])
    return cache


def load_v2_control(cache, key, data):
    root, hashes = cache['root'], cache['hashes']
    base = condition_name(key)
    receipt = read(check_file(root, f'conditions/{base}.json', hashes))
    check_metadata(receipt, cache['metadata'])
    if condition_key(receipt) != key:
        raise ValueError(f'wrong v2 control condition {key}')
    execution = receipt['graph_execution_git_sha']
    with np.load(check_file(root, f'traces/B1_v2_{base}.npz', hashes), allow_pickle=False) as source:
        check_indices(source, data)
        check_metadata({field: source[field].tolist() for field in cache['metadata']}, cache['metadata'])
        if source['graph_execution_git_sha'].item() != execution:
            raise ValueError(f'v2 control execution mismatch {key}')
        names = ('X', 'P', 'range_used', 'pol_used', 'pol_residual', 'pol_posterior_residual')
        trace = SimpleNamespace(**{field: source[field] for field in names})
    rows = [row for row in receipt['rows'] if row['arm'] == 'B1_v2']
    if sorted(row['start_s'] for row in rows) != [30, 40, 140]:
        raise ValueError(f'incomplete v2 control score windows {key}')
    return trace, rows
