"""How many garbage-collector tracked containers a field run's own record holds (capture.json, read in memory; only
counts are printed) and how long a full collection takes with them. usage: heapcount.py <capture dir>..."""
import collections, gc, json, sys, time
from pathlib import Path
gc.disable()
def n(o):
    s, k = [o], 0
    while s:
        x = s.pop()
        if isinstance(x, (dict, list)):
            k += 1; s.extend(x.values() if isinstance(x, dict) else x)
    return k
base = len(gc.get_objects())
for d in map(Path, sys.argv[1:]):
    f = d/'capture.json'; doc = json.loads(f.read_bytes())
    gc.collect(); t = [0]*5
    for i in range(5):
        a = time.perf_counter(); gc.collect(); t[i] = time.perf_counter()-a
    parts = collections.Counter()
    for k, v in doc.items(): parts[k] = n(v)
    print(d.parts[-5][:12], 'MB', round(f.stat().st_size/1e6, 1), 'containers', n(doc), 'gc-tracked', len(gc.get_objects())-base, 'full collect ms', round(1e3*min(t), 1), parts.most_common(6))
    del doc
