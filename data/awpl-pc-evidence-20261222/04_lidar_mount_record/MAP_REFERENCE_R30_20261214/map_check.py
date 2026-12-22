# Map walls in each run's P001 frame vs the recorded corridor values (walls +0.973 / -1.005, width0 per end_wall).
# usage: python3 -B map_check.py TRACK_JSON... ; map-only check, no independent ground truth
import json, math, sys
import numpy as np
F6 = __import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..', '..'))
xy = np.load(F6 + '/REFERENCE_MAP_STATIC_20261203/reference_map_points.npz')['xy_m']
out = {}
for f in sys.argv[1:]:
    d = json.load(open(f)); x0, y0, h0 = d['reference']['fit']['pose']
    c, s = math.cos(-h0), math.sin(-h0)
    q = (xy - [x0, y0]) @ np.array([[c, s], [-s, c]])          # map -> this run's P001 body frame
    near = (q[:, 0] > -.5) & (q[:, 0] < .5)
    left, right = np.median(q[near & (q[:, 1] > .7) & (q[:, 1] < 1.3), 1]), np.median(q[near & (q[:, 1] < -.7) & (q[:, 1] > -1.3), 1])
    out[f.split('/')[-1]] = dict(p001_in_map=[round(x0, 4), round(y0, 4), round(math.degrees(h0), 3)],
                                 left_wall_y=round(float(left), 4), right_wall_y=round(float(right), 4),
                                 width=round(float(left - right), 4), map_x_of_p001_from_rear_wall=round(x0, 4))
print(json.dumps(out, indent=1))
