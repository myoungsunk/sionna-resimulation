"""For transactions with |s_dBm - s_mW| > 0.1: is the repeated-port FP spread accompanied by an RX-power spread?
Loop: ports_compression/out/loop_window_probes.csv (fp_unc, rx_unc per probe; no fp_index there).
Zigzag: C2_diag.npz (fp_dbm_uncorrected, rx_dbm_uncorrected, fp_index, cir_pwr per probe)."""
import numpy as np, pandas as pd
from pathlib import Path
H = Path(__file__).resolve().parents[1]; R = H.parents[1]
D = pd.read_csv(H/'out/txn_s_mw_vs_dbm.csv'); big = D[D.ds.abs() > 0.1]
P = pd.read_csv(H.parent/'ports_compression/out/loop_window_probes.csv')
rows = []
for t in big[big.run == 'Loop'].txn:
    g = P[P.txn == t]; rep = 'A' if (g.port == 'A').sum() > 1 else 'B'; q = g[g.port == rep]
    rows.append(dict(run='Loop', txn=t, rep=rep, fp_spread=np.ptp(q.fp_unc), rx_spread=np.ptp(q.rx_unc)))
d = np.load(R/'cir_ekf_b_c2_20261215/work/diag/full/C2_diag.npz')
for t in big[big.run == 'Zigzag'].txn:
    i = np.where(d['txn'] == t)[0][0]; c = d['ctrl'][i]; rep = 1 if (c == 1).sum() > 1 else 0; m = c == rep
    rows.append(dict(run='Zigzag', txn=t, rep='A' if rep else 'B', fp_spread=np.ptp(d['fp_dbm_uncorrected'][i][m]),
                     rx_spread=np.ptp(d['rx_dbm_uncorrected'][i][m]), fpidx_spread=np.ptp(d['fp_index'][i][m]),
                     cirpwr_spread=np.ptp(d['cir_pwr'][i][m])))
X = pd.DataFrame(rows); X.to_csv(H/'out/large_ds_repeat_spread.csv', index=False)
print(X.round(2).to_string())
for r, g in X.groupby('run'):
    print(r, 'n', len(g), 'fp_spread median', g.fp_spread.median().round(1), 'rx_spread median', g.rx_spread.median().round(2),
          'rx_spread>3dB', int((g.rx_spread > 3).sum()))
# all transactions: max repeat-port FP spread
print(D.groupby('run').spread_repeat_db.max())
