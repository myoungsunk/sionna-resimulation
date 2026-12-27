"""C4 line-of-sight table per RF row. Source: 64173c59 stage5/rt/placement_log.csv and stage5/rt/out/positions_C4.csv.gz (RT, synthetic).
Loop poses = in-window rows with finite s, first 4723; Zigzag poses = all rows. Order is checked with the C4 slant distance (<1 mm)."""
from pathlib import Path
import numpy as np, pandas as pd
O = Path(__file__).resolve().parents[1]; V = O.parents[1] / 'wt_DE/research/palo_validation_20261222/stage5/rt'
OFF = np.array([2.0476936631970295, 0.00571432716697462])
S = pd.read_csv(V / 'placement_log.csv').set_index('anchor_id')[['x_m', 'y_m']] - OFF
S.to_csv(O / 'inputs/sites_drive_frame.csv'); P = pd.read_csv(V / 'out/positions_C4.csv.gz'); out = []
for r, q in (('Loop', 'Loop'), ('Zigzag', 'C2')):
    f = np.load(O / f'lf_7a82dd8d/research/awpl_dlp_vs_anchors_20261221/c6_snapshot/inputs/{r}.npz'); X, T, w = f['X'], f['Tr'], f['win']; t = X[:, 0]; p = P[P.run == q]
    m = np.flatnonzero(np.isfinite(X[:, 1]) & ((t >= w[0]) & (t <= w[1]) if r == 'Loop' else True))[:len(p)]
    d = np.sqrt((np.interp(t[m], T[:, 0], T[:, 1]) - S.x_m['C4']) ** 2 + (np.interp(t[m], T[:, 0], T[:, 2]) - S.y_m['C4']) ** 2 + 1.568 ** 2)
    e = np.abs(d - p.dist_m.values).max(); print(r, len(p), 'max distance mismatch m', e); assert e < 1e-3
    out.append(pd.DataFrame(dict(drive=r, t=t[m], direct=p.direct.values.astype(int), excess_m=np.where(p.direct, 0, p.first_minus_geom_m.clip(lower=0)))))
pd.concat(out).to_csv(O / 'inputs/c4_los.csv', index=False, float_format='%.17g')
