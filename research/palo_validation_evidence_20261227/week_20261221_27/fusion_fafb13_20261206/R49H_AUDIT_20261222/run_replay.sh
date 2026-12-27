#!/bin/bash
# audit re-run of the fix session's replay with 12-22 r04b, bl006, t03010 added
F=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128; W=$F/fusion_fafb13_20261206/R49H_AUDIT_20261222; V=$F/dev_template/F6_E1_10cm/vendor/candidate/runtime
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1; cd /
run() { A=$F/candidate_fafb13_fusion_c7_07_$1/kit/runtime/F6_E1_10cm
  PYTHONPATH=$A:$V python3 -B -c "import sweep,sys,runpy; sweep.__path__.insert(0,sys.argv.pop(1)); sys.argv.pop(0); runpy.run_path(sys.argv[0], run_name='__main__')" \
    "$A/vendor/candidate/runtime/sweep" "$W/replay_audit.py" "$F/fusion_fafb13_20261206/R49G_FIELD_20261222/x" "$W/replay_$1.json"; echo "$1 rc $?"; }
run r49g & run r49h & wait
