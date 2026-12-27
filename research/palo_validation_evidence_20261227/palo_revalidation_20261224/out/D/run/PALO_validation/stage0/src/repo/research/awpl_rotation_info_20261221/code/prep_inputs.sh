#!/bin/sh
# Fetch the large inputs that are not committed in this folder into $WORK (default /home/user/work).
# Run from the repository root. Needs git-lfs.
set -eu
WORK=${WORK:-/home/user/work}
mkdir -p "$WORK/f6/B" "$WORK/f6/C2"
# 1) HFSS far-field banks (root of main, Git LFS, 248 MB each) -> every 8th of 257 frequency bins
git lfs pull --include "LP_plus45_bank.npz,LP_minus45_bank.npz"
python3 - "$WORK" <<'PY'
import sys, numpy as np
for p in ('LP_plus45', 'LP_minus45'):
    d = np.load(f'{p}_bank.npz')
    np.savez(f'{sys.argv[1]}/{p}_sub8.npz', freqs_hz=d['freqs_hz'][::8], theta_deg=d['theta_deg'], phi_deg=d['phi_deg'],
             e_theta=d['e_theta'][::8], e_phi=d['e_phi'][::8])
PY
# 2) Sionna RT package on the measured B / C2 poses (branch data/f6-meastraj-rt-20261212)
R=origin/data/f6-meastraj-rt-20261212; P=data/F6_RF_PACKAGE_MEASTRAJ_20261212
git fetch origin data/f6-meastraj-rt-20261212:refs/remotes/$R
for r in B C2; do
  for f in H_full.npy H_LoS.npy; do git show "$R:$P/$r/$f" | git lfs smudge "$P/$r/$f" > "$WORK/f6/$r/$f"; done
  git show "$R:$P/$r/RF_MEASUREMENTS.csv" > "$WORK/f6/$r/RF_MEASUREMENTS.csv"
done
git show "$R:$P/frequencies_hz.npy" > "$WORK/f6/frequencies_hz.npy"
