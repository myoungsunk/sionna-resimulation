#!/usr/bin/env bash
# VERIFY-HC-001 (VERIFY_HC_PLAN.md v2) on Snowball. Handoff: research/FG_V1_20261128/SNOWBALL_HANDOFF_VERIFY_HC.md
#   P0   checks + regression (S-E reproduces the P2 U1AE runs, rel < 1e-9) + reproduction of local smoke runs
#   V0   S-GM own-model runs (gate): judged (range w white), x0 = truth control, original model, cross; -> STAGEV_SUMMARY_V0.json
#   V1   offset sweep (seed 10, nmax 400) + x0 = truth baseline + swap check; -> STAGEV_SUMMARY_V1.json and STAGEV_V3_CASES.json
#        STOP after V1: commit STAGEV_V3_CASES.json before V23 (plan §7).
#   V23  V2 variants and V3 block ladder on the committed cases; -> STAGEV_SUMMARY_V23.json, STAGEV_SUMMARY.json
# usage: bash snowball_stageV.sh NPROC "P0 V0"   then   "V1"   then (after the cases commit)   "V23"
# VARMS restricts the s arms of V1/V23 (default: all five). After the V0 H5 failure (deviation record
# results/STAGEV_DEVIATION_V0_H5_20261130.json):  VARMS="S-E S-white" bash snowball_stageV.sh 96 "V1"
# Re-running resumes: finished runs are skipped (outputs are never overwritten). Jobs are sorted longest first.
set -euo pipefail
cd "$(dirname "$0")"
NPROC=${1:-$(nproc)}; PHASES=${2:-"P0 V0"}; VARMS=${VARMS:-"S-Ad S-Ag-S S-Ag-L S-E S-white"}; export VARMS
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
LOGD=../results/stageV/logs; mkdir -p "$LOGD" ../traces
START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
run_jobs() { xargs -P "$NPROC" -L 1 bash -c 'n=$(echo "$@" | tr " " "_"); python3 stageV_run.py "$@" > '"$LOGD"'/"$n".log 2>&1 || echo "FAIL $*" >> '"$LOGD"'/FAILED.txt' _ < "$1"; }
ROUTES="N3 N4 N6 N1 N2 N5"
for P in $PHASES; do
case $P in
P0)
  if [ ! -e ../packets_n/truth/N1.npz ]; then python3 stage2_prep_packets_check.py --regenerate; fi
  python3 stage2_prep_packets_check.py
  if [ ! -e ../sur/ffd_grid.npz ]; then mkdir -p ../sur; for r in "0 200" "200 400" "400 600" "600 761"; do python3 gen_grid.py $r & done; wait; fi
  python3 -c "import surrogate as S; S._load(); print('surrogate grid ok')"
  for r in N1 N3 N6; do python3 stageV_run.py neval $r B0 10 S-E E > "$LOGD/P0_regr_$r.log" 2>&1; done
  for f in ../results/stageV_smoke_local/*/*.json; do st=$(basename $(dirname $f)); a=$(python3 -c "import json,sys;print(' '.join(json.load(open(sys.argv[1]))['manifest']['argv'][1:]))" $f)
    python3 stageV_run.py $a > "$LOGD/P0_repro_$(basename $f .json).log" 2>&1; done
  python3 - <<'PY'
import json, glob, os
for r in ("N1", "N3", "N6"):
    a = json.load(open(f"../results/stageV/neval/B0_{r}_s10_S-EE_zorig_p05.json"))["raw"]["anees"]; b = json.load(open(f"../results/stageU/neval/B0_{r}_s10_U1AE_Wnone_x0+0_p05.json"))["raw"]["anees"]
    d = abs(a - b) / b; print("P0 regression", r, a, b, d); assert d < 1e-9, "P0 FAIL: S-E does not reproduce U1AE"
for f in sorted(glob.glob("../results/stageV_smoke_local/*/*.json")):
    st = f.split("/")[-2]; g = f"../results/stageV/{st}/{os.path.basename(f)}"
    a = json.load(open(f))["raw"]["anees"]; b = json.load(open(g))["raw"]["anees"]; d = abs(a - b) / a; print("P0 repro", os.path.basename(f), d)
    assert d < 1e-9, "P0 FAIL: local smoke run does not reproduce"
PY
  echo "P0 PASS" ;;
V0)
  J=$LOGD/jobs_V0.txt; : > "$J"
  for est in F E; do for arm in S-Ad S-Ag-S S-Ag-L; do for r in $ROUTES; do for s in $(seq 10 19); do
    echo "sgm3 $r B0 $s $arm $est --range-w-white" >> "$J"
    echo "sgm3 $r B0 $s $arm $est --range-w-white --x0-truth --p0 0.5 --p0xy 0.01" >> "$J"
    echo "sgm3 $r B0 $s $arm $est" >> "$J"; done; done; done
    for r in $ROUTES; do for s in $(seq 10 19); do
      echo "sgm3 $r B0 $s S-Ad $est --range-w-white --data-arm S-Ag-L" >> "$J"; echo "sgm3 $r B0 $s S-Ag-L $est --range-w-white --data-arm S-Ad" >> "$J"; done; done; done
  run_jobs "$J"; python3 stageV_summary.py v0 | tee "$LOGD/V0_summary.log" ;;
V1)
  J=$LOGD/jobs_V1.txt; : > "$J"
  for est in F E; do for arm in $VARMS; do for r in $ROUTES; do
    for p0 in 5 15; do for d in -15 -12.5 -10 -7.5 -5 -2.5 0 2.5 5 7.5 10 12.5 15; do echo "neval $r B0 10 $arm $est --head-abs $d --p0 $p0 --nmax 400" >> "$J"; done; done
    echo "neval $r B0 10 $arm $est --x0-truth --nmax 400" >> "$J"; done; done
    for r in N3 N6; do echo "neval $r B0 14 S-E $est --head-from 10 --nmax 400" >> "$J"; echo "neval $r B0 15 S-E $est --head-from 10 --nmax 400" >> "$J"
      echo "neval $r B0 10 S-E $est --head-abs -13.6 --nmax 400" >> "$J"; echo "neval $r B0 10 S-E $est --head-abs -7.6 --nmax 400" >> "$J"; done; done
  run_jobs "$J"; python3 stageV_summary.py v1 | tee "$LOGD/V1_summary.log"
  echo "V1 done: commit results/STAGEV_V3_CASES.json (and V1 outputs) before running V23" ;;
V23)
  [ -e ../results/STAGEV_V3_CASES.json ] || { echo "no STAGEV_V3_CASES.json: run V1 first"; exit 1; }
  J=$LOGD/jobs_V23.txt
  python3 - "$J" <<'PY'
import json, sys, os
C = json.load(open("../results/STAGEV_V3_CASES.json")); jobs = []; VA = os.environ["VARMS"].split()
for grp in ("failing", "controls", "extras"):
    for c in C[grp]:
        base = lambda arm, est: f"neval {c['route']} B0 {c['seed']} {arm} {est} {c['args']} --nmax 400".replace("  ", " ")
        for est in ("F", "E"):
            for arm in [a for a in ("S-Ad", "S-Ag-S", "S-Ag-L", "S-E", "S-white") if a in VA]:
                for z in ("orig", "no_s", "no_r", "no_both"): jobs.append(base(arm, est) + f" --zmode {z}")
            for arm in [a for a in ("S-Ad", "S-E", "S-white") if a in VA]:
                for B in (150, 50, 15, 5, 1):
                    for rep in range(20): jobs.append(base(arm, est) + f" --zmode perm --B {B} --rep {rep}")
                jobs.append(base(arm, est) + " --zmode flip_s")
jobs.sort(key=lambda j: (" E " in j, " N3 " not in j and " N4 " not in j))
open(sys.argv[1], "w").write("\n".join(jobs) + "\n"); print("V23 jobs", len(jobs))
PY
  run_jobs "$J"; python3 stageV_summary.py v23 | tee "$LOGD/V23_summary.log"; python3 stageV_summary.py final | tee "$LOGD/final_summary.log" ;;
esac
done
python3 - "$START" "$NPROC" "$PHASES" <<'PY'
import json, sys, time, hashlib, glob, subprocess
from pathlib import Path
res = Path("../results"); sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
outs = sorted(glob.glob(str(res / "stageV/*/*.json"))) + sorted(glob.glob(str(res / "STAGEV_*.json")))
code = {f: sha(f) for f in ("fgv.py", "fgu.py", "fgx.py", "stageV_run.py", "stageV_summary.py", "stageV_fit.py", "stageV_prep.py", "snowball_stageV.sh", "mu_sweep_tiefix.py", "common.py", "surrogate.py")}
fails = (res / "stageV/logs/FAILED.txt").read_text().splitlines() if (res / "stageV/logs/FAILED.txt").exists() else []
env = subprocess.getoutput("python3 -c 'import sys,numpy,scipy,pandas;print(sys.version.split()[0],numpy.__version__,scipy.__version__,pandas.__version__)'; pip show gtsam 2>/dev/null | grep -i ^version")
fn = res / f"STAGEV_SNOWBALL_MANIFEST_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
json.dump(dict(stage="VERIFY-HC-001 Snowball", host=subprocess.getoutput("hostname"), started_utc=sys.argv[1], finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               nproc=sys.argv[2], phases=sys.argv[3], git_head=subprocess.getoutput("git rev-parse HEAD"), python_env=env, code_sha256=code, n_outputs=len(outs),
               failed_runs=fails, outputs={str(Path(f).relative_to(res.parent)): sha(f) for f in outs}), open(fn, "x"), indent=1)
print("manifest", fn.name, "outputs", len(outs), "failed", len(fails))
PY
echo "done: $PHASES"
