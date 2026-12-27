source /opt/ros/humble/setup.bash
B=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128; C=$B/candidate_fafb13_fusion_c7_07_r49h
export PYTHONDONTWRITEBYTECODE=1
ls -d $HOME/prep_r49h/w/host_only $HOME/audit49h.*/prepared 2>&1 | head
T=$(mktemp -d $HOME/pai49h.XXXX); cd $T
python3 -IB $C/tests/check_post_arm_imports.py --release $C --template $HOME/prep_r49h/w/host_only --output $T/out 2>&1 | grep -v "^\[INFO\]" | tail -4 | cut -c1-300
echo "rc=${PIPESTATUS[0]}"
python3 -c "
import json;d=json.load(open('$T/out/post_arm_imports.json'));print({k:(v if not isinstance(v,(list,dict)) else len(v)) for k,v in d.items()})" 2>&1 | cut -c1-500
find $C -name __pycache__
