#!/usr/bin/env bash
# Stage U (structure S1 / U0, Fable reply 3) on Snowball. Handoff: research/FG_V1_20261128/SNOWBALL_HANDOFF_STAGEU.md
#   P0  checks: N partial packets present and SHA-matched, surrogate grid present, reproduction of local smoke runs (EKF)
#   P1  S-GM v2 (implementation check, h = sur): N1-N6 x seeds 10-19 x B0 x {U0,T1,U-kr,U-near} FG + {U0,T1} EKF
#   P2  N-eval main (h = ffd, LORO):            N1-N6 x seeds 10-19 x B0 x {T1,U0,U+krig,U1,U1A} FG + EKF
#   P4  U1A+krig (S-all screen winner: U1A with the 200-station kriging mean): N1-N6 x seeds 10-19 x B0, FG + EKF
#   P3  optional: FG ablations {U-kr,U-near,U-reg,U+dpsi} B0, and {T1,U0} FG on L2_GYRO_ARW      (not in the default set)
# usage: bash snowball_stageU.sh NPROC [PHASES]       e.g. bash snowball_stageU.sh 96 "P0 P1 P2"
# Re-running resumes: finished runs are skipped (outputs are never overwritten). Jobs are sorted longest first.
set -euo pipefail
cd "$(dirname "$0")"
NPROC=${1:-$(nproc)}; PHASES=${2:-"P0 P1 P2"}
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
LOGD=../results/stageU/logs; mkdir -p "$LOGD" ../traces
START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
run_jobs() {
  xargs -P "$NPROC" -L 1 bash -c 'n=$(echo "$@" | tr " " "_"); python3 stageU_run.py "$@" > '"$LOGD"'/"$n".log 2>&1 || echo "FAIL $*" >> '"$LOGD"'/FAILED.txt' _ < "$1"
}
for P in $PHASES; do
case $P in
P0)
  if [ ! -e ../packets_n/truth/N1.npz ]; then python3 stage2_prep_packets_check.py --regenerate; fi
  python3 stage2_prep_packets_check.py
  if [ ! -e ../sur/ffd_grid.npz ]; then
    mkdir -p ../sur; for r in "0 200" "200 400" "400 600" "600 761"; do python3 gen_grid.py $r & done; wait
  fi
  python3 -c "import surrogate as S; S._load(); print('surrogate grid ok')"
  for a in "neval N1 B0 10 U0 E" "neval N1 B0 10 T1 E" "neval N1 B0 10 U1 E" "neval N1 B0 10 U1A E" "neval N6 B0 10 U0 E" "sgm2 N1 B0 10 U0 E" "sgm2 N6 B0 10 T1 E"; do python3 stageU_run.py $a > "$LOGD/P0_repro_$(echo $a | tr ' ' '_').log" 2>&1; done
  python3 - <<'PY'
import json, glob, os
for f in sorted(glob.glob("../results/stageU_smoke_local/*/*E_Wnone_x0+0_p05.json")):
    st = f.split("/")[-2]; g = f"../results/stageU/{st}/{os.path.basename(f)}"
    if not os.path.exists(g): continue
    a = json.load(open(f))["raw"]["anees"]; b = json.load(open(g))["raw"]["anees"]; d = abs(a - b) / a; print("P0 repro", st, os.path.basename(f), a, b, d)
    assert d < 1e-9, "P0 FAIL: local smoke run does not reproduce"
PY
  echo "P0 PASS" ;;
P1)
  J=$LOGD/jobs_P1.txt; : > "$J"
  for ae in "U-kr F" "U-near F" "U0 F" "T1 F" "U0 E" "T1 E"; do for r in N6 N3 N4 N1 N2 N5; do for s in $(seq 10 19); do echo "sgm2 $r B0 $s $ae" >> "$J"; done; done; done
  run_jobs "$J"; python3 stageU_summary.py sgm2 --cond B0 > "$LOGD/P1_summary.log" 2>&1 || true ;;
P2)
  J=$LOGD/jobs_P2.txt; : > "$J"
  for ae in "U1A F" "U+krig F" "U1 F" "T1 F" "U0 F" "U1A E" "U+krig E" "U1 E" "T1 E" "U0 E"; do for r in N6 N3 N4 N1 N2 N5; do for s in $(seq 10 19); do echo "neval $r B0 $s $ae" >> "$J"; done; done; done
  run_jobs "$J"; python3 stageU_summary.py neval --cond B0 > "$LOGD/P2_summary.log" 2>&1 || true ;;
P3)
  J=$LOGD/jobs_P3.txt; : > "$J"
  for ae in "U-kr F" "U-near F" "U-reg F" "U+dpsi F"; do for r in N6 N3 N4 N1 N2 N5; do for s in $(seq 10 19); do echo "neval $r B0 $s $ae" >> "$J"; done; done; done
  for ae in "T1 F" "U0 F" "T1 E" "U0 E"; do for r in N6 N3 N4 N1 N2 N5; do for s in $(seq 10 19); do echo "neval $r L2_GYRO_ARW $s $ae" >> "$J"; done; done; done
  run_jobs "$J"
  python3 stageU_summary.py neval --cond L2_GYRO_ARW > "$LOGD/P3_summary_L2.log" 2>&1 || true
  echo "P3: B0 ablations are in results/stageU/neval; summarize them with: python3 stageU_summary.py neval --cond B0 (after moving the P2 summary aside, it is never overwritten)" ;;
P4)
  J=$LOGD/jobs_P4.txt; : > "$J"
  for ae in "U1A+krig F" "U1A+krig E"; do for r in N6 N3 N4 N1 N2 N5; do for s in $(seq 10 19); do echo "neval $r B0 $s $ae" >> "$J"; done; done; done
  run_jobs "$J"; python3 stageU_summary.py neval --cond B0 --tag P4 > "$LOGD/P4_summary.log" 2>&1 || true ;;
esac
done
python3 - "$START" "$NPROC" "$PHASES" <<'PY'
import json, sys, time, hashlib, glob, subprocess
from pathlib import Path
res = Path("../results"); sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
outs = sorted(glob.glob(str(res / "stageU/*/*.json"))) + sorted(glob.glob(str(res / "STAGEU_SUMMARY_*.json")))
code = {f: sha(f) for f in ("stageU1_fit.py", "fgu.py", "fgx.py", "stageU_run.py", "stageU_summary.py", "mu_sweep_tiefix.py", "mu_sweep.py", "common.py", "surrogate.py", "snowball_stageU.sh", "stage2_prep_packets_check.py")}
inp = {f: sha(res / f) for f in ("STAGEU_MODEL.json", "STAGEU1_RANGE_BIAS.json", "STAGE2_CORR.json", "STAGE3_RANGE_MODEL.json", "stage2/N_PACKETS_MANIFEST.json")}
fails = (res / "stageU/logs/FAILED.txt").read_text().splitlines() if (res / "stageU/logs/FAILED.txt").exists() else []
env = subprocess.getoutput("python3 -c 'import sys,numpy,scipy,pandas;print(sys.version.split()[0],numpy.__version__,scipy.__version__,pandas.__version__)'; pip show gtsam 2>/dev/null | grep -i ^version")
fn = res / f"STAGEU_SNOWBALL_MANIFEST_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
json.dump(dict(stage="stage U Snowball", host=subprocess.getoutput("hostname"), started_utc=sys.argv[1], finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               nproc=sys.argv[2], phases=sys.argv[3], git_head=subprocess.getoutput("git rev-parse HEAD"), python_env=env, code_sha256=code, frozen_inputs_sha256=inp,
               n_outputs=len(outs), failed_runs=fails, outputs={str(Path(f).relative_to(res.parent)): sha(f) for f in outs}), open(fn, "x"), indent=1)
print("manifest", fn.name, "outputs", len(outs), "failed", len(fails))
PY
echo "done: $PHASES"
