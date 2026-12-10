"""Run the existing Track 3 simulator in independent seed batches."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import hashlib
import json
import multiprocessing
import pickle
import sys
import tempfile

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_office_ekf_track3 as runner

TRACK2_RESULTS = None


def replay_batch(context_path, work, track2_results, seeds, steps):
    with context_path.open('rb') as source:
        obs, packets, cal, truth, baseline = pickle.load(source)
    modules = runner.get_legacy_modules({})
    env = runner.native_environment(work, modules, {})
    registry = runner.load_track3_models(track2_results)
    runner.TRACK3_DERIVATIVE_STEPS[:] = steps
    runner.SEEDS = seeds
    # Only the label is changed in console output. The simulator and scorer are reused.
    def progress(message, **kwargs):
        print(f'Seeds {seeds[0]}-{seeds[-1]}: {message.replace("20 seeds", str(len(seeds)) + " seeds")}', **kwargs)
    runner.print = progress
    return SERIAL_REPLAY(registry, obs, packets, cal, truth, baseline, env, modules)


def parallel_replay(registry, obs, packets, cal, truth, baseline, env, modules):
    seeds = tuple(runner.SEEDS)
    batches = [seeds[start:start + 2] for start in range(0, len(seeds), 2)]
    runner.need(len(seeds) == 20 and len(batches) == 10, 'Expected ten batches of two seeds')
    steps = runner.TRACK3_DERIVATIVE_STEPS.copy()
    with tempfile.TemporaryDirectory(prefix='seed_batches_', dir=Path(__file__).resolve().parent) as path:
        work = Path(path)
        context = work / 'inputs_from_parent.pickle'
        with context.open('xb') as target:
            pickle.dump((obs, packets, cal, truth, baseline), target, protocol=pickle.HIGHEST_PROTOCOL)
        with ProcessPoolExecutor(max_workers=len(batches), mp_context=multiprocessing.get_context('spawn')) as pool:
            jobs = {}
            for batch in batches:
                folder = work / str(batch[0])
                folder.mkdir()
                jobs[pool.submit(replay_batch, context, folder, TRACK2_RESULTS, batch, steps)] = batch
            results = {}
            for job in as_completed(jobs):
                results[jobs[job]] = job.result()
    by_route = pd.concat([results[batch][0] for batch in batches], ignore_index=True)
    diagnostics = pd.concat([results[batch][1] for batch in batches], ignore_index=True)
    counts = {}
    for batch in batches:
        for key, values in results[batch][2].items():
            counts.setdefault(key, []).extend(values)
    for table in (by_route, diagnostics):
        order = table.scenario.map({name: i for i, name in enumerate(registry)})
        table['_sequence'] = (order * 2 + table.dr_mode.eq('DR_PostZUPT')) * 100 + table.seed
        table.sort_values('_sequence', kind='stable', inplace=True, ignore_index=True)
        table.drop(columns='_sequence', inplace=True)
    identity = ['scenario', 'dr_mode', 'rss_policy', 'model', 'k', 'seed', 'route']
    runner.need(not by_route.duplicated(identity).any(), 'Duplicate seed results')
    runner.need(by_route.groupby(identity[:5] + ['route']).seed.nunique().eq(20).all(), 'Incomplete seed batches')
    runner.need(all(len(values) == 20 for values in counts.values()), 'Incomplete integrity assessments')
    return by_route, diagnostics, counts


SERIAL_REPLAY = runner.simulate

if __name__ == '__main__':
    multiprocessing.freeze_support()
    TRACK2_RESULTS = Path(sys.argv[1]).resolve()
    runner.simulate = parallel_replay
    status = runner.main()
    receipt = Path(sys.argv[2]) / 'run_info.json'
    info = json.loads(receipt.read_text(encoding='utf-8'))
    info['execution_wrapper_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    info['seed_batches'] = [list(runner.SEEDS[i:i + 2]) for i in range(0, len(runner.SEEDS), 2)]
    runner.write_json(receipt, info)
    raise SystemExit(status)
