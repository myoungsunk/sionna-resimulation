#!/usr/bin/env bash
# Job A (Confirm-1, plan v2 B4): S-W rerun with h = FFD, four arms (EKF/FG x gate/no gate), R5 x seeds 10..29.
# Handoff: research/FG_V1_20261128/SNOWBALL_HANDOFF_CONFIRM1.md
# Output: results/confirm_gate_snowball/ffd_B0_R5_s*.json, results/CONFIRM_GATE_ffd_R5_confirm_gate_snowball.json,
#         results/CONFIRM_SW_FFD_SNOWBALL_MANIFEST.json. Never overwrites; re-running resumes (skips finished seeds).
# usage: bash snowball_confirm_sw_ffd.sh [NPROC] [ROUTES]      e.g. bash snowball_confirm_sw_ffd.sh 20 R5
set -euo pipefail
cd "$(dirname "$0")"
NPROC=${1:-$(nproc)}; ROUTES=${2:-R5}
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CG_DIR=confirm_gate_snowball
LOG=../results/$CG_DIR/logs; mkdir -p "$LOG"
START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
# A0 smoke: FFD EKF on R5 seed10 must reproduce the reference rejection fraction 0.01272084805653706
python3 - <<'EOF'
from common import *; import ekf3
an = env()["spec"]["anchor"]; ek = ekf3.replay(packet("B0", 10, "R5"), ffd_h, "B0", nstate=3, anchor=an, lateral=1e-4)
r = 1 - ek["mask"].mean(); assert abs(r - 0.01272084805653706) < 1e-12, f"A0 FAIL: rejection {r}"; print("A0 PASS", r)
EOF
for r in $ROUTES; do for s in $(seq 10 29); do echo "$r $s"; done; done \
  | xargs -P "$NPROC" -L 1 bash -c 'python3 confirm_gate.py "$0" "$1" ffd > '"$LOG"'/"$0"_s"$1".log 2>&1 || echo FAIL "$0" "$1"'
for r in $ROUTES; do
  n=$(ls ../results/$CG_DIR/ffd_B0_${r}_s*.json | wc -l); [ "$n" -eq 20 ] || { echo "A1 FAIL: $r has $n/20 seeds"; exit 1; }
  [ -e ../results/CONFIRM_GATE_ffd_${r}_${CG_DIR}.json ] || python3 confirm_gate_summary.py ffd "$r"
done
# A2 reproduction: seed14 must match the committed FFD run (results/confirm_gate/ffd_B0_R5_s14.json)
python3 - <<'EOF'
import json
a = json.load(open("../results/confirm_gate/ffd_B0_R5_s14.json")); b = json.load(open("../results/confirm_gate_snowball/ffd_B0_R5_s14.json"))
for k in ("EKF_gate", "FG_ekfgate", "EKF_nogate", "FG_nogate"):
    d = abs(a[k]["anees"] - b[k]["anees"]) / a[k]["anees"]; print("A2", k, a[k]["anees"], b[k]["anees"], "rel", d)
    assert d < 1e-6 and a[k]["recovery_k"] == b[k]["recovery_k"], "A2 FAIL: seed14 does not reproduce"
print("A2 PASS")
EOF
python3 - "$START" "$*" <<'EOF'
import json, sys, time, hashlib, glob, subprocess
from pathlib import Path
res = Path("../results"); cg = "confirm_gate_snowball"
files = sorted(glob.glob(str(res / cg / "ffd_*.json"))) + sorted(glob.glob(str(res / f"CONFIRM_GATE_ffd_*_{cg}.json")))
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
code = {f: sha(f) for f in ("confirm_gate.py", "confirm_gate_summary.py", "ekf3.py", "fg3.py", "sw_common.py", "common.py", "snowball_confirm_sw_ffd.sh")}
env = subprocess.getoutput("python3 -c 'import sys,numpy,scipy,pandas,gtsam;print(sys.version.split()[0],numpy.__version__,scipy.__version__,pandas.__version__)'; pip show gtsam 2>/dev/null | grep -i ^version")
json.dump(dict(stage="Job A confirm1 S-W FFD", host=subprocess.getoutput("hostname"), started_utc=sys.argv[1],
               finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), git_head=subprocess.getoutput("git rev-parse HEAD"),
               command="bash snowball_confirm_sw_ffd.sh " + sys.argv[2], python_env=env, nproc=subprocess.getoutput("nproc"),
               config=dict(h="FFD", lateral=1e-4, gate_2d=9.21, isam2="QR/1e-3/skip1", seeds="10..29", cond="B0"),
               code_sha256=code, outputs={str(Path(f).relative_to(res.parent)): sha(f) for f in files}),
          open(res / "CONFIRM_SW_FFD_SNOWBALL_MANIFEST.json", "x"), indent=1)
print("manifest written")
EOF
echo "Job A done"
