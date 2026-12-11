"""Certify the frozen B0 matrix on the Track A reference runtime."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import multiprocessing
from pathlib import Path
import platform
import sys

import numpy as np
import scipy
import yaml

from research.RA_SWFG_20261211 import run


CERTIFICATE_NAME = 'b0_certificate.json'
TRACE_FIELDS = ('X', 'P', 'range_used', 'pol_used', 'pol_nis', 'pol_residual')


def certify_condition(key, entry):
    context = run.WORK
    data, estimates, _ = run.bind_condition(context['input_path'], key, entry)
    route = key[0].split('_')[0]
    for arm in ('A1', 'A2'):
        estimates[arm] = context['a_replay'](data, arm, context['a_fits'][route], observer=context['observer'])
    rows, _ = run.score_condition(data, estimates, dict.fromkeys(estimates, 'B0'), context['starts'])
    parity = run.b0_parity(rows, key, context['reference'])
    name = '_'.join(map(str, key)).replace(' ', '_')
    path = (Path('traces') / f'{name}.npz').as_posix()
    output = context['out'] / path
    np.savez_compressed(output, t=data['t'], pose_id=data['pose_id'], **{
        f'{arm}_{field}': getattr(estimates[arm], field)
        for arm in ('A1', 'A2') for field in TRACE_FIELDS
    })
    return dict(**run.label(key), parity=parity, trace_path=path, trace_sha256=run.sha(output), rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inputs', 'reflect', 'track-a', 'out'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    parser.add_argument('--source-lock', type=Path)
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('workers must be positive')

    start = datetime.now(timezone.utc).isoformat()
    settings = yaml.safe_load(run.CONFIG.read_text(encoding='utf-8'))
    git_sha, source_digest = run.provenance(args.source_lock)
    input_hash = run.sha(args.inputs)
    if (input_hash != settings['paired_input_manifest_sha256'] or
            run.sha(run.TRACK_A_CONFIG) != settings['track_a_config_yaml_sha256']):
        raise ValueError('changed campaign inputs')
    entries, admission = run.manifest_check(args.inputs, yaml.safe_load(run.TRACK_A_CONFIG.read_text(encoding='utf-8')))
    seeds = sorted({key[3] for key in entries})
    if admission['status'] != 'PASS' or seeds != settings['preflight_seeds']:
        raise ValueError(f'input preflight failed {admission}')
    reference, fits = run.read_baseline(args.track_a, settings)
    baseline_manifest_hash = run.sha(args.track_a / 'run_manifest.json')
    metadata = dict(git_sha=git_sha, config_yaml_sha256=run.sha(run.CONFIG), seeds=seeds,
                    paired_input_manifest_sha256=input_hash)
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / 'traces').mkdir()
    context = dict(input_path=args.inputs, reflect=args.reflect, a_fits=fits, reference=reference,
                   starts=settings['score_start_s'], out=args.out)
    conditions, errors = {}, []
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context('spawn'),
                             initializer=run.worker_init, initargs=(context,)) as pool:
        jobs = {pool.submit(certify_condition, key, entry): key for key, entry in entries.items()}
        for index, job in enumerate(as_completed(jobs), 1):
            key = jobs[job]
            try:
                conditions[key] = job.result()
            except Exception as error:
                errors.append(dict(**run.label(key), error=f'{type(error).__name__}: {error}'))
                print(f'B0 parity error for {key}: {error}', flush=True)
            if index % 12 == 0 or index == len(jobs):
                print(f'B0 certificate progress {index}/{len(jobs)}, verified {len(conditions)}', flush=True)

    passed = not errors and conditions.keys() == entries.keys()
    rows = [conditions[key] for key in sorted(conditions)]
    errors.sort(key=lambda row: (row['case'], row['channel'], row['bias'], row['seed']))
    run.json_write(args.out / CERTIFICATE_NAME,
                   dict(status='PASS' if passed else 'FAIL', exit_code=0 if passed else 1,
                        question=settings['question'], source_lock_sha256=source_digest,
                        expected_conditions=len(entries), completed_conditions=len(conditions),
                        absolute_tolerance=1e-12, score_start_s=settings['score_start_s'],
                        track_a_run_manifest_sha256=baseline_manifest_hash,
                        runtime=dict(platform=platform.platform(), python=platform.python_version(),
                                     executable=sys.executable, numpy=np.__version__, scipy=scipy.__version__),
                        started_utc=start, finished_utc=datetime.now(timezone.utc).isoformat(), command=sys.argv,
                        conditions=rows, errors=errors,
                        output_sha256={row['trace_path']: row['trace_sha256'] for row in rows}), metadata)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
