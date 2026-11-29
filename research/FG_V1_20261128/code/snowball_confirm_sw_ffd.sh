#!/usr/bin/env bash
# Confirm-1 on Snowball: S-W rerun with h = FFD (B4), four arms (EKF/FG x gate/no gate), R5 x seeds 10..29.
# Cost here: ~13 min per FG arm per seed (FFD), 2 FG arms -> ~26 CPU-min per seed, ~9 CPU-h total.
# Prereq: repo at branch research/fg-v1-test-20261128, `bash research/FG_V1_20261128/code/setup.sh` done,
#         python with numpy/scipy/pandas/gtsam (same env as setup.sh).
# usage: bash snowball_confirm_sw_ffd.sh [NPROC] [ROUTES]     e.g. bash snowball_confirm_sw_ffd.sh 20 "R5"
set -euo pipefail
cd "$(dirname "$0")"
NPROC=${1:-$(nproc)}; ROUTES=${2:-R5}
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
LOG=../results/confirm_gate/snowball_logs; mkdir -p "$LOG"
for r in $ROUTES; do for s in $(seq 10 29); do echo "$r $s"; done; done \
  | xargs -P "$NPROC" -L 1 bash -c 'python3 confirm_gate.py "$0" "$1" ffd > '"$LOG"'/"$0"_s"$1".log 2>&1 || echo FAIL "$0" "$1"'
for r in $ROUTES; do python3 confirm_gate_summary.py ffd "$r"; done
python3 - <<'EOF'
import json, sys, time, hashlib, glob, subprocess
from pathlib import Path
res = Path("../results"); files = sorted(glob.glob(str(res / "confirm_gate/ffd_*.json"))) + sorted(glob.glob(str(res / "CONFIRM_GATE_ffd_*.json")))
code = {f: hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in ("confirm_gate.py", "confirm_gate_summary.py", "ekf3.py", "fg3.py", "sw_common.py")}
json.dump(dict(stage="confirm1_sw_ffd", host=subprocess.getoutput("hostname"), utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               command=" ".join(sys.argv), code_sha256=code, outputs=[str(Path(f).relative_to(res.parent)) for f in files]),
          open(res / "CONFIRM_SW_FFD_MANIFEST.json", "w"), indent=1)
EOF
echo done
