"""Field stalls (R49h run_bl006 109 ms in _cmd, R49g run_r04b ~100 ms on wp2d-safety): is it Python's full garbage
collection? The real collect_route_v4 on the virtual IO of check_config5_collector (no RF, no robot), a long route;
gc.callbacks times every collection. No kit file is changed. usage: gcprobe.py <candidate> <host template> <out dir>
<lines> [freeze|gen2off|disable]. Only times and counts are printed."""
import collections, gc, json, sys, threading, time
from pathlib import Path
from unittest.mock import patch
C, T, OUT, N = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4])
MODE = sys.argv[5] if len(sys.argv) > 5 else ''
sys.path[:0] = [str(C/'tests'), str(C/'kit/runtime/F6_E1_10cm'), str(T/'F6_E1_10cm/vendor/candidate/runtime')]
import rclpy, rosbag2_py                                  # noqa: the field process holds them (heap size)
from nav_msgs.msg import Odometry                         # noqa
from sensor_msgs.msg import LaserScan                     # noqa
from offset_cal.common import config
from offset_cal.lidar_route_collect import collect_route_v4
from offset_cal import lidar_motion
from offset_cal.live import CalibrationRosIO
from offset_cal.route_plan import plan_digest, validate_plan
from offset_cal.scan_quality import ControlledSpace, safety_clearance
from sweep.config import DEFAULTS
from sweep.sim_io import SimIO
WALL = .12
rows, begun, sim = [], {}, None


def watch(phase, info):
    now = time.perf_counter()
    if phase == 'start':
        begun['t'] = now
    else:
        rows.append((info['generation'], now-begun['t'], sim.now() if sim else 0., threading.current_thread().name,
                     info['collected']))


class IO(SimIO):
    new_command_progress_monitor = staticmethod(CalibrationRosIO.new_command_progress_monitor)
    attestation = None; armed = False; cmds = 0

    def _make_scan(self):
        s = super()._make_scan(); s.update(stamp_ns=round(s['t']*1e9)+1, source_mono=s['t']); return s

    def clearance(self, scan, cfg, v, w):
        if self.attestation is None:
            self.attestation = ControlledSpace.confirm(cfg, self.now(), space_confirmed=True, continuous_observation=True)
        return safety_clearance(scan, cfg, v, w, basis=self.attestation, now=self.now())

    def cmd(self, v, w):
        if v or w:
            self.cmds += 1
            if not self.armed:                       # first motion command: the point where arm is done
                self.armed = True
                self.first = dict(t=self.now(), tracked=len(gc.get_objects()))
                if MODE == 'freeze':
                    gc.collect(); gc.freeze()
                if MODE == 'gen2off':                # young collections stay, the full one is never due
                    gc.set_threshold(*gc.get_threshold()[:2], 2**31-1)
                if MODE == 'disable':
                    gc.disable()
        return super().cmd(v, w)

    def sleep(self, dt):
        super().sleep(dt); time.sleep(WALL*dt)


if __name__ == '__main__':
    params = dict(gain=.35, max_xy_innovation_m=.04, max_yaw_innovation_deg=3., max_xy_update_m=.005, max_yaw_update_deg=.2,
                  cap_xy_per_m=.02, cap_xy_m=.002, cap_yaw_deg_per_m=1., cap_yaw_deg=.15, max_age_s=.65/WALL,
                  self_stop=True, cap_sum='abs')
    steps = []
    for i in range(N):
        steps += [{'line_m': .6}, {'turn_deg': 90.}, {'turn_deg': 90.}]
    plan = validate_plan(dict(schema='f6_route/v4', name='gcprobe', steps=steps, drive=dict(mode='lidar', keyframe_m=.18),
                              mock_rf=dict(enabled=False)))
    cfg = config(DEFAULTS); cfg['robot']['odom_scale'] = .96756; cfg['_lidar_drive'] = params
    cfg['_field_route_plan_sha256'] = plan_digest(plan); cfg['_field_route_schema'] = plan['schema']
    sim = IO(seed=505, odom_origin=[0., 0., 0.], start_true=[-2., 0., 0.])
    gc.callbacks.append(watch)
    error = None
    try:
        with patch.multiple(lidar_motion, FIT_LOST_S=lidar_motion.FIT_LOST_S/WALL, FIT_LOST_M=lidar_motion.FIT_LOST_M/WALL):
            status = collect_route_v4(sim, cfg, OUT, plan=plan, mode='teach')['status']
    except BaseException as exc:
        status, error = 'FAILED', f'{type(exc).__name__}: {str(exc)[:200]}'
    gc.callbacks.clear()
    import resource
    print(json.dumps(dict(mode=MODE, status=status, error=error, virtual_s=round(sim.now(), 1), cmds=sim.cmds, first=getattr(sim, 'first', None),
          tracked_end=len(gc.get_objects()), frozen=gc.get_freeze_count(), rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024,
          runs=dict(collections.Counter(r[0] for r in rows)), max_ms={g: round(1e3*max((r[1] for r in rows if r[0] == g), default=0), 2) for g in (0, 1, 2)},
          gen2=[(round(r[2], 1), round(1e3*r[1], 1), r[3], r[4]) for r in rows if r[0] == 2],
          collected_in_motion=sum(r[4] for r in rows if hasattr(sim, 'first') and r[2] > sim.first['t']))))
    top = collections.Counter(type(o).__name__ for o in gc.get_objects()); print(top.most_common(8))
