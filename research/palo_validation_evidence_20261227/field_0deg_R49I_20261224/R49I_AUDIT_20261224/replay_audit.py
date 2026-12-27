"""R49h: the recorded lines of the 12-22 field runs driven again, closed loop, by the real GuardedMotion._line_loop of the
candidate on PYTHONPATH. PC only. usage: replay49h.py <field dir x> <out.json> [delay_s tau_s]

Robot model: the command truncated to 0.01 (E1), dead time, first-order lag (yaw fitted on the field rows: 0.15 s,
0.05-0.10 s, 0.07-0.08 deg rms per cycle). Per cycle the difference between the recorded motion and the model under the
RECORDED command (wheel slip, LiDAR corrections, model error) is added to the model under the NEW command. So the code
that drove the record must reproduce the record exactly (checked on R49g), and a new law meets the same disturbances.
Each line starts from its recorded pose (lines are not chained). Only numbers and window labels are written."""
import glob, json, math, sys
import numpy as np
from sweep.waypoints2d_motion import GuardedMotion

DELAY, TAU = (float(a) for a in sys.argv[3:5]) if len(sys.argv) > 4 else (.15, .10)
RUNS = ('r02ccwb', 'r02cw', 't02ccw', 't02cw', 't04b', 'r04b', 'bl006', 't03010')
trunc = lambda x: math.trunc(round(x*100, 6))/100


class Plant:
    def __init__(self):
        self.rate = self.speed = 0.
        self.sent = []

    def step(self, t, dt, v, w):
        """Path length and yaw change over dt after sending (v, w) at t."""
        self.sent.append((t, trunc(v), trunc(w)))
        cv = cw = 0.
        for ts, a, b in self.sent:
            if ts <= t-DELAY+1e-9:
                cv, cw = a, b
        a = 1-math.exp(-dt/TAU)
        self.speed += (cv-self.speed)*a
        self.rate += (cw-self.rate)*a
        return self.speed*dt, self.rate*dt


def advance(pose, ds, dyaw):
    mid = pose[2]+dyaw/2
    return pose+np.array([ds*math.cos(mid), ds*math.sin(mid), dyaw])


class Line:
    def __init__(self, motion, rows, end):
        self.rows, self.m = rows, motion
        self.target = rows[0]['remaining_m']
        self.rec = [np.array([self.target-r['remaining_m'], r['lateral_m'], -r['heading_error_rad']]) for r in rows]
        self.t = [r['pose_read_s'] for r in rows]
        p, self.extra = Plant(), []
        for i in range(len(rows)-1):
            ds, dy = p.step(self.t[i], self.t[i+1]-self.t[i], rows[i]['v_mps'], rows[i]['w_rad_s'])
            self.extra.append(self.rec[i+1]-advance(self.rec[i], ds, dy))
        # stop and settle after the last row: 1.6 s of zero commands; the recorded end pose where the run has one
        q, now = self.rec[-1], self.t[-1]
        ds, dy = p.step(now, .05, rows[-1]['v_mps'], rows[-1]['w_rad_s'])
        q = advance(q, ds, dy)
        for k in range(1, 32):
            q = advance(q, *p.step(now+.05*k, .05, 0., 0.))
        self.tail = end-q if end is not None else np.zeros(3)
        self.recorded_end = end if end is not None else q

    def run(self):
        self.i, self.pose, self.plant, self.sent = 0, self.rec[0].copy(), Plant(), []
        g = GuardedMotion.__new__(GuardedMotion)
        g.cfg = dict(motion=self.m, robot={'odom_scale': 1.}, safety=dict(SAFETY))
        g.m, g.io = self.m, self
        g.odom = lambda: self.pose.copy()
        g._cmd = self.cmd
        g._line_loop(np.zeros(2), np.array([1., 0.]), np.array([0., 1.]), 0., self.target, 1., None)
        q, now = self.pose, self.now()
        for k in range(32):
            q = advance(q, *self.plant.step(now+.05*k, .05, 0., 0.))
        self.end = q+self.tail
        return self

    def now(self):
        n = len(self.t)-1
        return self.t[self.i] if self.i <= n else self.t[-1]+.05*(self.i-n)

    def cmd(self, v, w):
        self.sent.append((self.target-self.pose[0], v, w))
        self.next = v, w

    def sleep(self, s):
        t = self.now(); self.i += 1
        ds, dy = self.plant.step(t, self.now()-t, *self.next)
        self.pose = advance(self.pose, ds, dy)
        if self.i-1 < len(self.extra):
            self.pose = self.pose+self.extra[self.i-1]

    def fail(self, reason):
        raise RuntimeError(reason)


out = []
for run in RUNS:
    doc = json.load(open(glob.glob(f'{sys.argv[1]}/{run}/run*/F6_execute_E1/collection/capture/capture.json')[0], encoding='utf8'))
    motion, SAFETY = doc['config']['motion'], doc['config']['safety']
    for i, step in enumerate(doc['drive_shadow']['steps']):
        for a in step.get('attempts', []):
            rows = (a.get('steering_v1') or {}).get('rows') or []
            if not rows or a['steering_v1']['omitted']:
                continue
            end = None
            if i < len(doc['segments']):
                s = doc['segments'][i]; r = s['drive_result']
                # the yaw after settling is not in the line frame of the record: only the position end is used
                end = np.array([rows[0]['remaining_m']-r['along_remaining_m'], r['lateral_m'], np.nan])
            line = Line(motion, rows, end).run()
            old = np.array([[r['v_mps'], r['w_rad_s']] for r in rows])
            new = np.array([[v, w] for _, v, w in line.sent])
            before = [k for k, r in enumerate(rows) if motion['k_v']*r['remaining_m'] >= motion['v_max']]
            same = min(len(old), len(new))
            out.append(dict(run=run, step=i+1, window=step['window'], length_m=rows[0]['remaining_m'], v_max=motion['v_max'],
                            rec_last_yaw_deg=-math.degrees(rows[-1]['heading_error_rad']), last_yaw_deg=math.degrees(line.pose[2]),
                            rec_last_y_cm=100*rows[-1]['lateral_m'], last_y_cm=100*line.pose[1],
                            end_y_cm=100*line.end[1], rec_end_y_cm=100*line.recorded_end[1],
                            end_along_cm=100*(line.end[0]-line.target),
                            cycles=len(new), rec_cycles=len(old), max_w=float(np.abs(new[:, 1]).max()),
                            same_until_taper=bool(len(before) == 0 or np.abs(old[before]-new[before]).max() < 1e-9),
                            max_cmd_diff=float(np.abs(old[:same]-new[:same]).max())))
json.dump(out, open(sys.argv[2], 'w'), indent=0)
