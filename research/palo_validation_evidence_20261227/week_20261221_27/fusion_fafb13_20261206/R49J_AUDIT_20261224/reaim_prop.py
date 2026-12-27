"""Audit: my own check of lidar_route_plan.reaim on random plans: driving the returned steps from the measured pose
reaches the old next point, and the heading after the turns that follow it is the old one; later goals untouched."""
import math, random, sys
from offset_cal import lidar_route_plan as P
from offset_cal.route_plan import targets, validate_plan
random.seed(49); ok = refused = 0; why = {}
for n in range(4000):
    steps = []
    for _ in range(random.randint(2, 8)):
        steps.append({'line_m': round(random.uniform(.2, .7), 3)} if (not steps or 'turn_deg' in steps[-1] or random.random() < .4)
                     else {'turn_deg': random.choice([-1, 1])*round(random.uniform(10, 90), 1)})
    if 'turn_deg' in steps[-1]: steps.append({'line_m': .5})
    plan = validate_plan(dict(schema='f6_route/v4', name='p', mock_rf={'enabled': False}, steps=steps,
                              drive=dict(mode='lidar', keyframe_m=.18, speed_mps=.06, arrival_policy='FREE_REAIM')))
    g = targets(plan); i = random.randint(1, len(steps))
    pose = [g[i][0]+random.uniform(-.2, .2), g[i][1]+random.uniform(-.2, .2), g[i][2]+math.radians(random.uniform(-12, 12))]
    try:
        s2, g2, end, dist, bearing, aim = P.reaim(plan['steps'], g, i, pose)
    except ValueError as e:
        refused += 1; why[str(e).split('_', 3)[-1]] = why.get(str(e).split('_', 3)[-1], 0)+1; continue
    assert len(s2) == len(steps) and [('line_m' in a) == ('line_m' in b) for a, b in zip(s2, steps)].count(False) == 0
    assert s2[:i] == plan['steps'][:i]
    x, y, h = pose; k = i
    if aim is not None: assert abs(aim) <= 120; h += math.radians(aim)      # the separate aim turn before a line
    while k < len(s2) and (k < end or 'turn_deg' in s2[k]):
        if 'turn_deg' in s2[k]:
            assert 0 < abs(s2[k]['turn_deg']) <= 120 or s2[k]['turn_deg'] == 0, s2[k]; h += math.radians(s2[k]['turn_deg'])
        else:
            assert .05 <= s2[k]['line_m'] <= 1.; x += s2[k]['line_m']*math.cos(h); y += s2[k]['line_m']*math.sin(h)
        k += 1
        if k == end: assert math.hypot(x-g[end][0], y-g[end][1]) < 1e-9, (n, x, y, g[end])
    assert math.hypot(x-g[end][0], y-g[end][1]) < 1e-9
    off = abs(math.degrees(math.remainder(h-g[k][2], 2*math.pi)))
    if k == end:      # no turn after the re-aimed stretch (it is the plan's last): the heading stays the re-aimed one
        assert k == len(steps); why['ends_off_heading_max_deg'] = max(why.get('ends_off_heading_max_deg', 0), round(off, 1)); why['ends_off_heading'] = why.get('ends_off_heading', 0)+1; ok += 1; continue
    assert off < 1e-7, (n, h, g[k][2], i, end, k)
    assert s2[k:] == plan['steps'][k:]
    assert all(math.hypot(a[0]-b[0], a[1]-b[1]) < 1e-9 and abs(math.remainder(a[2]-b[2], 2*math.pi)) < 1e-9 for a, b in zip(g2[k:], g[k:])), (n, i, end, k)
    small = [s for s in s2[i:k] if 'turn_deg' in s and 0 < abs(s['turn_deg']) < 5]
    why['turn_under_5deg'] = why.get('turn_under_5deg', 0)+bool(small)
    ok += 1
print('ok', ok, 'refused', refused, why)
