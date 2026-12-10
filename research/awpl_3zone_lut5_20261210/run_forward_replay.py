"""Re-fit the archived AWPL comparison from bundled LoS and measured-s samples."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np
import pandas as pd

import run_station_transfer as transfer


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    root = Path(__file__).parent
    replay = root/'forward_replay_inputs'
    provenance = json.loads((replay/'manifest.json').read_text(encoding='utf8'))
    if any(transfer.sha256(replay/name) != digest for name, digest in provenance['replay_sha256'].items()):
        raise ValueError('Bundled forward replay input hash mismatch')
    poses = pd.read_csv(replay/'poses.csv', float_precision='round_trip')
    support = pd.read_csv(replay/'los_yaw_support.csv', float_precision='round_trip')
    if len(poses) != provenance['pose_rows'] or len(support) != provenance['support_rows'] or poses.groupby('physical_block').split.nunique().max() != 1:
        raise ValueError('Unexpected counts or shared physical groups across splits')

    train = poses[poses.split == 'train']
    val = poses[poses.split == 'val']
    curves, _ = transfer.periodic_sweeps(support)
    fits, trials = transfer.tune(train, val, curves)
    m3 = min(('M3_attenuation', 'M3_logit'), key=lambda name: fits[name][0]['val_block_rmse'])
    poses['Ideal'] = np.cos(2*poses.yaw_rad)
    poses['M0'] = poses.q
    poses['M2'] = transfer.predict(poses, curves, 'M2', fits['M2'][1])
    poses['M3'] = transfer.predict(poses, curves, m3, fits[m3][1])
    poses['LUT3'] = transfer.lut(train, poses)
    models = ['Ideal', 'M0', 'M2', 'M3', 'LUT3']
    metrics = transfer.summary(poses, models)
    cols = ['pose_id', 'split', 'station', 'physical_block', 'dx_m', 'psi_deg', 's_meas']+models
    args.output.mkdir(parents=True, exist_ok=False)
    poses[cols].to_csv(args.output/'predictions.csv', index=False)
    metrics.to_csv(args.output/'metrics.csv', index=False)
    trials.to_csv(args.output/'validation_trials.csv', index=False)
    (args.output/'selected_fits.json').write_text(json.dumps({'M2': fits['M2'][0], 'M3': fits[m3][0]}, indent=2)+'\n', encoding='utf8')
    print(metrics.loc[metrics.split == 'test', ['model','block_rmse','pose_rmse']].to_string(index=False))


if __name__ == '__main__':
    main()
