set -eo pipefail
test "$(cat /proc/sys/kernel/random/boot_id)" = d59902d6-0594-4bc3-8c34-047fb2ca17f5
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
test ! -e RUNS/rfreboot_i6
python3 -IB - <<'PY'
import sys,json,pathlib
sys.path[:0]=[str(pathlib.Path('candidate/kit').resolve()),str(pathlib.Path('candidate/kit/runtime/F6_E1_10cm').resolve())]
import rf_prestart as P
s=json.loads(pathlib.Path('RUNS/bloop/b_loop3_s006.json').read_bytes())['rf_stream']['settings']
r=P.prepare(s, pathlib.Path('RUNS/rfreboot_i6/prestart'), tries=1)  # one try = at most one Anchor reboot (unexplained latch seen 12-24 15:37; user approved "ㅇㅇ" 12-25; i5 sent nothing: REBOOT_NOT_SENT_PRECONDITION_CHANGED, kit RETRY)
keep=('state','reason','keeper','repaired','fs_free_bytes','capacity_records','r03_routes','motion_commands','rf_measurements')
print('PRESTART',json.dumps({k:r.get(k) for k in keep},default=str)[:1500])
for t in r.get('tries') or []:
  print(' TRY',json.dumps({k:t.get(k) for k in ('try_index','state','reason','verdict','repaired','reboot','boots','probe_verdict')},default=str)[:900])
PY
KP=$(pgrep -f '[r]03_tag_seriald' | head -1); echo KEEPER_PID $KP
if [ -n "$KP" ]; then kill "$KP"; sleep 3; pgrep -f '[r]03_tag_seriald' && echo KEEPER_STILL_ON || echo KEEPER_OFF; fi
echo RFREBOOT_I6_DONE
