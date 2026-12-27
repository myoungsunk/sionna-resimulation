#!/usr/bin/env bash
# Pi: execute physical stations up to <last> (default 27). STARTS WHEEL MOTION.
# Launch only after the operator confirmed the field conditions for this launch.
# Re-running the same command continues after the last verified station.
#   bash run27_execute.sh <work> [last]
# RF policy: the NEXT station must have a usable RF pair before it starts (require:
# nothing moves if not). Every later station of this launch starts anyway (warn) and
# records the RF state, so an RF defect never stops the drive.
set -uo pipefail
work="$1"; last="${2:-27}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
test "$(findmnt -n -o SOURCE -T "$work")" = /dev/sda1 || exit 3
test "$(findmnt -n -o TARGET -T "$work")" = /mnt/experiment || exit 3
test -f "$work/campaign/campaign.json" || exit 3
exec 9> "$work/run27.lock"
# fd 9 is closed for every child below: the Tag keeper outlives this script.
flock -n 9 || { echo "another run27 launch is active"; exit 4; }
stamp=$(date -u +%Y%m%dT%H%M%SZ)
log="$work/run27_$stamp.log"
flags="--base $work/template --controlled-space-observed --hardware-timeout-verified --clear-path-confirmed"
echo "start $stamp last=$last" > "$log"
python3 -IB "$work/candidate/kit/sweep_trial.py" execute "$work/campaign" $flags \
  --through "$last" --rf-prestart require --rf-prestart-rest warn >> "$log" 2>&1 9>&-
rc=$?
printf '%s\n' "$rc" > "$work/run27_$stamp.exit_code"
python3 -IB "$work/candidate/kit/sweep_trial.py" report "$work/campaign" \
  > "$work/run27_$stamp.report.json" 2> "$work/run27_$stamp.report.stderr" 9>&-
echo "finish $(date -u +%Y%m%dT%H%M%SZ) rc=$rc" >> "$log"
exit "$rc"
