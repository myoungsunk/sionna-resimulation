#!/bin/bash
# Rebuild the fd350ad short-route inputs (RF tables, scans, map-ICP truth) and rerun fd350ad run_rs.py, code unchanged.
# usage: prepare_sr_fd350ad.sh <fd350ad stage dir: code/ inputs/ eq5/ work/> <data/short_routes_20261211> <SR_ROOT> <SR_WORK>
#   stage/code   = research/awpl_meas_ekf_bc2_20261211 at fd350ad
#   stage/inputs = data/b_c2_r13_20261211 at b2438d9 (ekf_export/rfb5.py, maps/REFERENCE_MAP_STATIC_20261203)
# SR_ROOT is a staging folder: <run> -> <data>/<run>/F6_execute_E1, maps -> stage/inputs/maps, ekf_export/ holds the
# unchanged fd350ad exporter (rf_txn_export_sr.py writes next to itself, ROOT = its parent).
set -e
STAGE=$(realpath "$1"); DATA=$(realpath "$2"); R=$(realpath -m "$3"); W=$(realpath -m "$4")
RUNS="S1_R18 S2_R18 A1_R19B A2_R19B A2_R20 C2S_R20 B_SEAM055_R20"
mkdir -p "$R/ekf_export" "$W/out" "$W/../bc2_work/out"
for r in $RUNS; do ln -sfn "$DATA/$r/F6_execute_E1" "$R/$r"; done
ln -sfn "$STAGE/inputs/maps" "$R/maps"
cp "$STAGE/code/short_routes/rf_txn_export_sr.py" "$STAGE/inputs/ekf_export/rfb5.py" "$R/ekf_export/"
(cd "$R/ekf_export" && python3 rf_txn_export_sr.py "$DATA" $RUNS)
cd "$STAGE/code"
for r in $RUNS; do
  BC2_ROOT="$R" WORK="$W" PYTHONPATH="$STAGE/code" python3 short_routes/mkscans.py $r
  BC2_ROOT="$R" WORK="$W" PYTHONPATH="$STAGE/code" python3 mapicp.py $r
done
cp -n "$STAGE"/work/*.pkl "$W/../bc2_work/"
for r in A1_R19B A2_R20 B_SEAM055_R20 C2S_R20 S1_R18; do
  RUNS=$r BC2_ROOT="$STAGE/inputs" BC2_WORK="$W/../bc2_work" SR_ROOT="$R" SR_WORK="$W" EQ5_DATA="$STAGE/eq5" \
    WORK="$W/../bc2_work" python3 run_rs.py          # -> $W/out/ekf_rs_summary_<run>.csv
done
