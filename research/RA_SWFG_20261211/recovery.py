"""Admit a canonical control replay and reuse compatible, completed graph shards."""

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


def admit_graph(root, old_lock_path, current_lock_path, metadata, fits):
    path = root / 'delivery_manifest.json'
    receipt = read(path)
    check_metadata(receipt, {field: metadata[field] for field in (
        'config_yaml_sha256', 'paired_input_manifest_sha256', 'seeds')})
    check_metadata(receipt, dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__))
    old_lock, new_lock = read(old_lock_path), read(current_lock_path)
    if receipt['source_lock_sha256'] != sha(old_lock_path) or receipt['git_sha'] != old_lock['git_sha']:
        raise ValueError('unverified prior graph source')
    admin = {'run.py', 'report.py', 'recovery.py', 'certify_b0.py', 'extend_inputs.py', 'test_report.py'}
    def solver_sources(lock):
        return {name: value for name, value in lock['files'].items()
                if not (name.startswith('research/RA_SWFG_20261211/') and Path(name).name in admin)}
    if solver_sources(old_lock) != solver_sources(new_lock):
        raise ValueError('graph solver sources changed since the prior stage')
    hashes = receipt['output_sha256']
    for route, expected in fits.items():
        fold = read(check_file(root, f'loro_{route}.json', hashes))
        if fold['selected'] != expected:
            raise ValueError(f'changed LORO fit for reusable graph {route}')
    return dict(root=root, hashes=hashes, receipt_sha256=sha(path), git_sha=old_lock['git_sha'])


def load_graph(cache, key, data, stages):
    if cache is None:
        return None
    base = condition_name(key)
    relative = f'conditions/{base}.json'
    root, hashes = cache['root'], cache['hashes']
    if relative not in hashes:
        return None
    receipt = read(check_file(root, relative, hashes))
    if condition_key(receipt) != key or receipt['git_sha'] != cache['git_sha']:
        raise ValueError(f'cached graph condition mismatch {key}')
    audits = {item['stage']: item for item in receipt['audits']}
    if set(audits) != set(stages):
        raise ValueError(f'incomplete cached graph stages {key}')
    execution_sha = receipt.get('graph_execution_git_sha', cache['git_sha'])
    traces = {}
    for stage in stages:
        relative = f'traces/{stage}_{base}.npz'
        with np.load(check_file(root, relative, hashes), allow_pickle=False) as source:
            check_indices(source, data)
            if source['git_sha'].item() != cache['git_sha']:
                raise ValueError(f'cached graph trace provenance mismatch {key} {stage}')
            if 'graph_execution_git_sha' in source and source['graph_execution_git_sha'].item() != execution_sha:
                raise ValueError(f'cached graph execution provenance mismatch {key} {stage}')
            traces[stage] = SimpleNamespace(**{name: source[name] for name in source.files if name not in (
                't', 'pose_id', 'git_sha', 'graph_execution_git_sha', 'config_yaml_sha256', 'seeds',
                'paired_input_manifest_sha256')})
    return traces, [audits[stage] for stage in stages], execution_sha
