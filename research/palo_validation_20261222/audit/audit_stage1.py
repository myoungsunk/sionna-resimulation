"""Audit re-run of Stage 1 T0 and T2 (9 candidates, 33 freqs) using the repo's ffd_los.py unchanged.
args: code_dir bank_dir results_dir kit_results_dir"""
import sys, tempfile
from pathlib import Path
import numpy as np, pandas as pd
code, bank, res, kit = map(Path, sys.argv[1:5])
sys.path.insert(0, str(code)); import ffd_los as F
tmp = Path(tempfile.mkdtemp())
for p in ('LP_plus45', 'LP_minus45'):
    d = np.load(bank/f'{p}_bank.npz')
    np.savez(tmp/f'{p}.npz', theta_deg=d['theta_deg'], phi_deg=d['phi_deg'], e_theta=d['e_theta'][::8], e_phi=d['e_phi'][::8])
M = F.LoSModel(tmp/'LP_plus45.npz', tmp/'LP_minus45.npz'); D = np.deg2rad(.5)
d = pd.read_csv(res/'meas_drive_epochs.csv.gz'); dx, dy, psi, R = d.dx.to_numpy(), d.dy.to_numpy(), d.psi.to_numpy(), d.R.to_numpy()
def q(tag):
    g = np.deg2rad(tag); out = []
    for sg in (1, -1):
        c, s = np.cos(sg*D), np.sin(sg*D)
        out.append(M.s(F.AX+dx*c-dy*s, F.AY+dx*s+dy*c, psi+sg*D+g))   # anchor fixed, tag input psi+gamma
    return (out[0]-out[1])/(2*D)
q0 = q(0); print('T0 s rms/max', np.sqrt(np.mean((M.s(F.AX+dx, F.AY+dy, psi)-d.s_LoS)**2)), 'Hg rms', np.sqrt(np.mean((q0-d.Hg_LoS)**2)), 'max', np.abs(q0-d.Hg_LoS).max())
k = pd.read_csv(kit/'candidates.csv').set_index(['route', 'signed_tag_deg']); worst = 0
for a in (0, 20, 22.5, 25, 45, -45, -25, -22.5, -20):
    J = q(a)**2/R
    for r in ('Loop', 'Zigzag', 'B'):
        i = (d.route == r).to_numpy(); m, p = J[i].mean(), np.quantile(J[i], .05); km = k.mean_J[(r, a)]; worst = max(worst, abs(m/km-1))
        print(f'{r:7s}{a:+6.1f} mean {m:.4f} kit {km:.4f} rel {100*(m/km-1):+.4f}%  P05 {p:.4f} kit {k.p05_J[(r, a)]:.4f}')
print('worst mean_J rel diff %', 100*worst)
