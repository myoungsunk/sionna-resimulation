#!/usr/bin/env bash
# Pi: FAFB12R5 non-drive M7. NEW test campaign (mode assist, start reference = the M6 static scan) + plan + P001
# read-only check. No ARM, no velocity command, no RF acquisition, no RF pre-start (check returns before it).
# Copy of the FAFB11R2 run27_check_fafb11.sh (c722e4b9...); changes: test campaign folder name, the result also
# records campaign.json start_reference.end_wall (REAR0, H0, L0, W0) and the guard / battery fields of RESULT.json.
#   bash run27_check_r5.sh <work> <start reference npz>
set -eo pipefail
work="$1"; ref="$2"; mode=assist
test -f "$ref" && test ! -L "$ref"
base="$work/template"
test -f "$base/binding.json"
test "$(findmnt -n -o TARGET -T "$work")" = /mnt/experiment
test "$(findmnt -n -o SOURCE -T "$work")" = /dev/sda1
source /opt/ros/humble/setup.bash
set -u
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
previous=/mnt/experiment/F6_TIMING_OFF_20261126T1215
campaign="$work/m7_test_campaign"
test ! -e "$campaign"
cp "$previous/mode6_30_settings.json" "$work/mode6_30_current_settings.json"
python3 -IB "$work/candidate/kit/sweep_trial.py" init "$campaign" \
  --settings "$work/mode6_30_current_settings.json" --station-lidar-mode "$mode" \
  --start-reference "$ref" --angle-adjust --rotation-track on
python3 -IB "$work/candidate/kit/sweep_trial.py" plan "$campaign" > "$work/m7_campaign_plan.json"
python3 -IB "$work/candidate/kit/sweep_trial.py" check "$campaign" \
  --base "$base" --controlled-space-observed
python3 -IB - "$work" "$mode" "$ref" <<'PY'
from pathlib import Path
import datetime,hashlib,json,sys
w=Path(sys.argv[1]);mode=sys.argv[2];ref=Path(sys.argv[3]);p=w/'m7_test_campaign/P001'
r=json.loads((p/'F6_check_E1/RESULT.json').read_bytes())
b=json.loads((p/'binding.json').read_bytes())
req=json.loads((p/'route_request.json').read_bytes())
c=json.loads((w/'m7_test_campaign/campaign.json').read_bytes())
g=r['final_guard'];sw=req['plan']['sweep']
sr=c.get('start_reference',{})
row=dict(timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),result=r['result'],
         arm_calls=r['arm_calls'],commands=r['commands_observed'],final_guard=g,
         cleanup_error_free=r['cleanup_error_free'],driver_sha256=b['driver_sha256'],
         station_lidar_mode=req.get('station_lidar_mode'),sweep_schedule=c.get('sweep_schedule'),
         plan_schedule=sw['schedule'],steps=len(req['plan']['steps']),
         rf_samples=req['plan']['mode6_rf']['rf_samples'],
         start_reference_sha256=sr.get('sha256'),
         reference_file_sha256=hashlib.sha256(ref.read_bytes()).hexdigest(),
         campaign_end_wall=sr.get('end_wall'),
         plan_alignment=sw.get('alignment',{}).get('role'),
         plan_alignment_reference_sha256=sw.get('alignment',{}).get('reference',{}).get('sha256'),
         plan_end_wall=(sw.get('alignment') or {}).get('end_wall') or sw.get('end_wall'),
         angle_adjust_rules=(sw.get('angle_adjust') or {}).get('schema'),
         angle_adjust_rotation_track=(sw.get('angle_adjust') or {}).get('rotation_track'),
         campaign_keys=sorted(c),sweep_keys=sorted(sw),result_keys=sorted(r),
         robot_motion_commanded=False,rf_acquisition_started=False)
(w/'M7_CHECK_RESULT.json').write_text(json.dumps(row,indent=2)+'\n')
print(json.dumps(row,indent=2))
assert r['result']=='READ_ONLY_READY' and r['arm_calls']==0 and r['commands_observed']['total']==0
assert r['cleanup_error_free'] and g['state']=='DISARMED' and g['fault']=='0' and g['worker_fault']=='0'
assert req.get('station_lidar_mode')==mode==c['station_lidar_mode']=='assist'
assert row['start_reference_sha256']==row['reference_file_sha256']
PY
