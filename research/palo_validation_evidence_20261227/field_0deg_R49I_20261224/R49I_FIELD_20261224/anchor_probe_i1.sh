set -eo pipefail
test "$(cat /proc/sys/kernel/random/boot_id)" = 9765e0a9-dbe6-4a41-bf4c-79189cf32fad
test "$(vcgencmd get_throttled)" = throttled=0x0
test "$(readlink -f /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0)" = /dev/ttyUSB0
if fuser /dev/ttyACM0 /dev/ttyUSB0 /dev/ttyUSB1; then echo BUSY; exit 4; fi
if pgrep -af 'a1_launch|a1_run.py|staged_run.sh|driver_execute.bin|cmd_vel|lane_campaign|run_r35.sh|turtlebot3_ros|ld08_driver|sweep_trial|run27_|f6_e1_supervisor|run_trial.py|owned_job.py'; then echo BUSY; exit 4; fi
if pgrep -f '[r]03_tag_seriald'; then echo KEEPER_ALREADY_ON; exit 4; fi
date -u
W=/mnt/experiment/F6_RUN5_FAFB13C7_07R49H_20261222T102132Z; cd "$W"
echo "a66831908db8cbba1fffced566acf6bdbbaf6b3b05363e4da2508ed2a626a787  RUNS/bloop/b_loop3_s006.json
9208f58aa674b41c92193c50ed2a77e671081b36876a4a1df21d0125f840751d  candidate/kit/SHA256SUMS" | sha256sum --strict -c --status -
(cd candidate/kit && sha256sum --strict --check --status SHA256SUMS)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -IB - <<'PY'
import sys,pathlib,json,time
sys.path.insert(0,str(pathlib.Path('template/F6_E1_10cm').resolve()))
from offset_cal import mode6_worker as W
from offset_cal.mode6_transport import guarded_transport
host=json.loads(pathlib.Path('RUNS/bloop/b_loop3_s006.json').read_bytes())['rf_stream']['settings']['anchor_ip']
k=guarded_transport(W._transport_module(),deadline=time.monotonic()+12)
ep=k.TcpEndpoint(host,connect_timeout=4)
try:
 for op in ['HELLO','STATUS','CTRLMEM','ROUTEINFO']:
  v=ep.request(op,timeout=3)[0]
  print('PRE',op,{x:v[x] for x in ('role','boot','ok','hw_ok','ant_readback_ok','radio_health_ok','fault_latched','recording','route_id','total_records','session_active','finalized','brownout','panic','wdt','fs_free_bytes','capacity_records') if x in v},flush=True)
finally: ep.close()
PY
echo ANCHOR_PROBE_DONE
