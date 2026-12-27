set -eo pipefail
test "$(cat /proc/sys/kernel/random/boot_id)" = 9765e0a9-dbe6-4a41-bf4c-79189cf32fad
test "$(findmnt -n -o TARGET,SOURCE -T /mnt/experiment | xargs)" = "/mnt/experiment /dev/sda1"
test "$(vcgencmd get_throttled)" = throttled=0x0
if fuser /dev/ttyACM0 /dev/ttyUSB0; then echo BUSY; exit 4; fi
if pgrep -af 'a1_launch|a1_run.py|staged_run.sh|driver_execute.bin|cmd_vel|lane_campaign|run_r35.sh|turtlebot3_ros|ld08_driver|sweep_trial|run27_|f6_e1_supervisor|run_trial.py|owned_job.py'; then echo BUSY; exit 4; fi
test "$(df -Pk /mnt/experiment | tail -1 | awk '{print $4}')" -gt 1048576
R=/mnt/experiment/F6_RUN5_FAFB13C7_07R35_20261216T014412Z
test "$(sha256sum $R/pi_prepare_v2.py|cut -d' ' -f1)" = d18aeb94c84f3057c5d66c358b5bb553450cb7a093cb7b68ba4ab6fc0fb9e689
W=/mnt/experiment/F6_RUN5_FAFB13C7_07R49I_20261224T071325Z
cd "$W"; test "$(pwd -P)" = "$W"
echo "0ec9a5f2a57ebd83d7885f925c8e215b53ea7c3c96e6509ad59e9b2464412256  INPUT_SHA256SUMS" | sha256sum --strict -c -
sha256sum --strict -c INPUT_SHA256SUMS
test ! -e candidate; test ! -e template; test ! -e RUNS; test ! -e prep.out
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -IB "$R/pi_prepare_v2.py" "$W" 383c2b73e46b6a20085d26444d34478184616246ca91a5c2edc1fee002f88753 8cb12d44ea149cd0f22cab9dbd22811e9ee1b5d8fabd93e51a9b4ce6455834df F6_R49I_PC_SOURCE.zip > prep.out 2>&1 || { tail -c 1400 prep.out; exit 2; }
(cd candidate && sha256sum --strict --check --status SHA256SUMS)
(cd candidate/kit && sha256sum --strict --check --status SHA256SUMS)
python3 -IB - <<'PY'
from pathlib import Path as P
import json,hashlib
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a=P('template/F6_E1_10cm'); k=P('candidate/kit')
rep=json.loads(P('PI_PREPARE_RESULT.json').read_bytes()); b=rep['binding']
assert b['app_manifest_sha256']==sha(a/'MANIFEST.json') and rep['driver_binary_unchanged']
assert b['driver_sha256']=='4f97c35a7d8b56c9a0e2f233be4a9c4bbc3fd0cb62c13c08e9d9d0881531fd38'
assert b['lidar']['binary_sha256']=='f40b333311a3aef9ae86ffb6826832660b799afb1084c6b9a84fa31dfc62a29b'
mf=json.loads((a/'MANIFEST.json').read_bytes())
for n,h in mf.items(): assert sha(a/n)==h,n
src=json.loads((k/'runtime/sources.json').read_bytes()); c=0
for n,v in src.items():
  if n.startswith('F6_E1_10cm/'):
    assert v['sha256']==sha(k/'runtime'/n)==sha(P('template')/n)==mf[n.split('/',1)[1]],n; c+=1
out=dict(app=sha(a/'MANIFEST.json'),files=len(mf),runtime_bound=c,release=sha(P('candidate/SHA256SUMS')),kit_sums=sha(k/'SHA256SUMS'),run_trial=sha(k/'run_trial.py'))
with P('installed_check.json').open('x') as fo: json.dump(out,fo)
print(json.dumps(out))
PY
python3 -IB template/F6_E1_10cm/verify_package.py
mkdir RUNS
echo R49I_INSTALLED
