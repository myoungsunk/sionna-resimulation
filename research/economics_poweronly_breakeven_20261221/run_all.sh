#!/usr/bin/env bash
# Rebuild every output. Step 0 needs the LFS zip of branch data/cir-r5-sweep-20261214 (389 MB); steps 1-3 run from files in this folder.
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = "--from-zip" ]; then
  ZIP="$2"   # path to CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip
  python3 -I -c "import zipfile,sys; open('inputs/R5_INDEX.csv','wb').write(zipfile.ZipFile(sys.argv[1]).read('R5_station_sweep/INDEX.csv'))" "$ZIP"
  python3 -I scripts/sweep_timing.py "$ZIP" inputs/R5_INDEX.csv out/sweep_pose_times.csv
fi
python3 scripts/sweep_timing_summary.py out/sweep_pose_times.csv out/sweep_timing_summary.csv
python3 scripts/info_vs_distance.py inputs/station_fits_eq5_20261209.csv 1.335 out/info_vs_distance.csv figs/info_vs_distance.png
python3 scripts/breakeven.py inputs/params.csv inputs/cal_scenarios.csv out figs > out/breakeven_stdout.txt
