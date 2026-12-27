"""Build inputs/B.npz (R13 b_loop3 recording "B", 2026-12-10) in the C6 input format, for a supplementary run.

Uses the archived loaders exactly as the C6 release built Zigzag (R13 C2) in
evidence/original_code/C6_distance_20261216/prepare.py:
  U, Tr, X  <- common_rs.load_run('B')  (rosbag /imu + /odom, map ICP truth, ekf_export rf_txn_B.csv)
  s         <- s_PRIMARY of awpl_rxlevel_recal_mw_20261213/out/rf_txn_B_recal.csv (drive_input check)
Start: the box rule of start_box_20261214/box.py for the b_loop3 route (first reference sample with x > 1.25 m,
end of the straight entry). End: min(last RF transaction, last reference sample).

Usage: python -B code/prep_B.py <checkout of analysis/awpl-c6-range-error-20261217 (git lfs pulled)>
"""
from pathlib import Path
import sys, tempfile, json, hashlib
import numpy as np
import pandas as pd

repo = Path(sys.argv[1]).resolve()
stage = repo / 'research/cir_ekf_b_c2_20261215/stage'
rec = repo / 'research/awpl_rxlevel_recal_mw_20261213'
OUT = Path(__file__).resolve().parent.parent / 'supplementary_inputs'
sys.path.insert(0, str(rec))
import run_recal_ekf as old  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    rs = old.baseline(stage, Path(tmp))
    u, tr, x, obs = old.drive_input(rec / 'out', stage, rs, 'B')
    assert old.CALIBRATIONS[1] == 'PRIMARY'
    x = x.assign(s=obs[:, 1])
    assert (x.pair_leg.eq('A') == np.isfinite(x.range_direct_m)).all()
    end = min(x.t.max(), tr.t.max())
    t0 = float(tr.t[tr.x > 1.25].iloc[0])
    p01 = float(rs.STARTS.loc['B'].p01_mono)
    print('B box start', t0, 'p01', p01, 'box - p01', t0 - p01, 'archived BOX_OFFSET', old.BOX_OFFSET['B'],
          'anchor', rs.AXd, rs.AYd, 'end', end, 'dur', end - t0)
    OUT.mkdir(exist_ok=True)
    np.savez_compressed(OUT / 'B.npz', U=u[['t', 'ds', 'wz']].values, txn=x.txn.to_numpy(dtype=int),
                        X=x[['t', 's', 'range_direct_m']].values, Tr=tr[['t', 'x', 'y', 'yaw']].values,
                        win=[t0, end])
    meta = dict(source='analysis/awpl-c6-range-error-20261217', drive='B (R13 b_loop3, 2026-12-10)',
                start_rule='first reference sample with x > 1.25 m (box.py rule for b_loop3)',
                t0=t0, t1=float(end), p01_mono=p01, anchor_drive_frame=[float(rs.AXd), float(rs.AYd)],
                sha256=hashlib.sha256((OUT / 'B.npz').read_bytes()).hexdigest())
    (OUT / 'B_meta.json').write_text(json.dumps(meta, indent=2))
