#!/usr/bin/env bash
# Stages 4-5 on Snowball (handoff: research/FG_V1_20261128/SNOWBALL_HANDOFF_STAGE4_5.md)
#   P0  checks: fgx regression (must pass), N partial packets regenerated and SHA-matched, surrogate grid present
#   P1  stage 4 S-GM  (h = sur): N1-N6 x seeds 10-29 x variants {base,L0.5,L2,V0.5,V2} x arms {T1p,T1,T3} x {E,F}, B0
#   P2  stage 5 main  (h = ffd): N1-N6 x seeds 10-29 x {B0,L2_GYRO_ARW} x arms {T0,T1p,T1,T3} x {E,F}
#   P3  stage 5b heading axis (h = ffd): N1-N6 x seeds 10-19 x B0 x x0 offset {-15,-10,-5,0,5,10,15} x P0 {5,15} (except 0/5 = P2)
#       x arms {T1p,T1} x {E,F}
# usage: bash snowball_stage45.sh NPROC [PHASES]      e.g. bash snowball_stage45.sh 120 "P0 P1 P2 P3"
# Re-running resumes: finished runs are skipped (outputs are never overwritten).
set -euo pipefail
cd "$(dirname "$0")"
NPROC=${1:-$(nproc)}; PHASES=${2:-"P0 P1 P2 P3"}
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
LOGD=../results/stage45/logs; mkdir -p "$LOGD" ../traces
START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
run_jobs() {  # $1 = job file (one "args" line per run, already sorted longest first)
  xargs -P "$NPROC" -L 1 bash -c 'n=$(echo "$@" | tr " " "_"); python3 stage45_run.py "$@" > '"$LOGD"'/"$n".log 2>&1 || echo "FAIL $*" >> '"$LOGD"'/FAILED.txt' _ < "$1"
}
for P in $PHASES; do
case $P in
P0)
  FGX_REGRESSION_OUT=FGX_REGRESSION_SNOWBALL.json python3 fgx_regression.py > "$LOGD/P0_regression.log" 2>&1 || { [ -e ../results/FGX_REGRESSION_SNOWBALL.json ] && grep -q '"pass": true' ../results/FGX_REGRESSION_SNOWBALL.json || { echo "P0 FAIL: fgx regression"; exit 1; }; }
  if [ ! -e ../packets_n/truth/N1.npz ]; then python3 stage2_prep_packets_check.py --regenerate; fi
  python3 stage2_prep_packets_check.py
  if [ ! -e ../sur/ffd_grid.npz ]; then
    mkdir -p ../sur; for r in "0 200" "200 400" "400 600" "600 761"; do python3 gen_grid.py $r & done; wait
  fi
  python3 -c "import surrogate as S; S._load(); print('surrogate grid ok')"
  # reproduction of two local smoke runs (EKF, fast): ANEES must match to 1e-9 relative
  python3 stage45_run.py neval N3 B0 10 T1 E ffd > "$LOGD/P0_repro_neval.log" 2>&1
  python3 stage45_run.py sgm N3 B0 10 T3 E sur > "$LOGD/P0_repro_sgm.log" 2>&1
  python3 - <<'PY'
import json
for st, f in (("neval", "ffd_B0_N3_s10_T1E_none_x0+0_p05.json"), ("sgm", "sur_B0_N3_s10_T3E_base_x0+0_p05.json")):
    a = json.load(open(f"../results/stage45_smoke_local/{st}/{f}")); b = json.load(open(f"../results/stage45/{st}/{f}"))
    d = abs(a["anees"] - b["anees"]) / a["anees"]; print("P0 repro", st, a["anees"], b["anees"], d)
    assert d < 1e-9, "P0 FAIL: local smoke run does not reproduce"
PY
  echo "P0 PASS" ;;
P1)
  J=$LOGD/jobs_P1.txt; : > "$J"
  for arm in T3 T1 T1p; do for est in F E; do for v in base L0.5 L2 V0.5 V2; do for r in N3 N4 N6 N1 N2 N5; do for s in $(seq 10 29); do
    echo "sgm $r B0 $s $arm $est sur --variant $v" >> "$J"; done; done; done; done; done
  run_jobs "$J"
  for v in base L0.5 L2 V0.5 V2; do f=../results/STAGE45_sgm_sur_${v}_x0+0_p05_B0.json; [ -e "$f" ] || python3 stage45_summary.py sgm sur --variant $v --cond B0; done ;;
P2)
  J=$LOGD/jobs_P2.txt; : > "$J"
  for arm in T3 T1 T1p T0; do for est in F E; do for c in B0 L2_GYRO_ARW; do for r in N3 N4 N6 N1 N2 N5; do for s in $(seq 10 29); do
    echo "neval $r $c $s $arm $est ffd" >> "$J"; done; done; done; done; done
  run_jobs "$J"
  for f in "" "--cond B0" "--cond L2_GYRO_ARW"; do
    t=../results/STAGE45_neval_ffd_none_x0+0_p05${f:+_${f#--cond }}.json; [ -e "$t" ] || python3 stage45_summary.py neval ffd $f; done ;;
P3)
  J=$LOGD/jobs_P3.txt; : > "$J"
  for arm in T1 T1p; do for est in F E; do for p0 in 5 15; do for o in -15 -10 -5 0 5 10 15; do
    [ "$o" = 0 ] && [ "$p0" = 5 ] && continue
    for r in N3 N4 N6 N1 N2 N5; do for s in $(seq 10 19); do echo "neval $r B0 $s $arm $est ffd --x0-offset $o --p0 $p0" >> "$J"; done; done; done; done; done; done
  run_jobs "$J"
  for p0 in 5 15; do for o in -15 -10 -5 0 5 10 15; do
    [ "$o" = 0 ] && [ "$p0" = 5 ] && continue
    t=../results/STAGE45_neval_ffd_none_x0$(printf '%+g' $o)_p0${p0}_B0.json; [ -e "$t" ] || python3 stage45_summary.py neval ffd --x0-offset $o --p0 $p0 --cond B0; done; done ;;
esac
done
python3 - "$START" "$NPROC" "$PHASES" <<'EOF'
import json, sys, time, hashlib, glob, subprocess
from pathlib import Path
res = Path("../results"); sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
outs = sorted(glob.glob(str(res / "stage45/*/*.json"))) + sorted(glob.glob(str(res / "STAGE45_*.json"))) + sorted(glob.glob(str(res / "FGX_REGRESSION_SNOWBALL.json")))
code = {f: sha(f) for f in ("fgx.py", "stage45_run.py", "stage45_summary.py", "mu_sweep.py", "common.py", "surrogate.py", "fgx_regression.py", "snowball_stage45.sh", "stage2_prep_packets_check.py")}
inp = {f: sha(res / f) for f in ("STAGE2_CORR.json", "STAGE2_FROZEN_PARAMS.json", "STAGE2_VARIANCE.json", "STAGE3_RANGE_MODEL.json", "stage2/N_PACKETS_MANIFEST.json")}
fails = (res / "stage45/logs/FAILED.txt").read_text().splitlines() if (res / "stage45/logs/FAILED.txt").exists() else []
env = subprocess.getoutput("python3 -c 'import sys,numpy,scipy,pandas;print(sys.version.split()[0],numpy.__version__,scipy.__version__,pandas.__version__)'; pip show gtsam 2>/dev/null | grep -i ^version")
fn = res / f"STAGE45_SNOWBALL_MANIFEST_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
json.dump(dict(stage="stages 4-5 Snowball", host=subprocess.getoutput("hostname"), started_utc=sys.argv[1], finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               nproc=sys.argv[2], phases=sys.argv[3], git_head=subprocess.getoutput("git rev-parse HEAD"), python_env=env, code_sha256=code, frozen_inputs_sha256=inp,
               n_outputs=len(outs), failed_runs=fails, outputs={str(Path(f).relative_to(res.parent)): sha(f) for f in outs}), open(fn, "x"), indent=1)
print("manifest", fn.name, "outputs", len(outs), "failed", len(fails))
EOF
echo "done: $PHASES"
