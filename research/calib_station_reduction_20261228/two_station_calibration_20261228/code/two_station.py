"""Two-station calibration on the eight recorded drives. Rules fixed 2026-12-28 BEFORE any two-station drive result was seen.
Seen before writing: the 1, 3, 5, 7, 11, 22-station results, and static calibration values (b0, b1, V, kappa, static held-out s) of seven pairs.

Settings: identical to other_drives.py (C6 PRIMARY, M4 = K3 with range noise inflation, DYF off, gate 10.83, seeds 10-29). Everything is
recomputed from the two retained stations with calib.calibrate unchanged. No tuning, no pair picked by its result.
Start: data start on all eight drives (main); box start on Loop, Zigzag, B (values comparable with the paper).

Placements ("end" = |dx| > 2.4 m: 4 stations on the left, 3 on the right; all combinations are used)
  A both_ends  : left end + right end, no nadir (12 pairs)
  B nadir_end  : nadir + one end (7 pairs)
  controls     : nadir_other (nadir + non-end, 14), opposite_other (one per side, not both ends), same_side (rest). All 231 pairs in total.

Criteria (same as for three stations, RULES_before_results.md addition 4), per drive, seed medians, bars = min(H0, H1 with 22 stations):
  pass    : every pair of the placement is below the bars in heading AND position
  partial : the placement median is below the bars in both, but some pair is not
  fail    : the placement median is not below a bar in heading or position
  A placement WORKS if no drive is "fail" (three stations, nadir + both ends, satisfied this on all eight drives).
Conclusion rule
  neither A nor B works -> "three is the smallest tested count that works with a fixed placement rule" may be written.
  A or B works          -> that sentence may NOT be written; then two is "as good as three" only if the eight-drive mean of the placement
                           medians rises by <= 1.0 deg over three stations (heading), otherwise "works but worse".
Diagnostic only (uses 22-station information, not part of the decision): S+range22 = s coefficients, V_s, kappa_s from the pair, range model from 22.
"""
import os; os.environ['OPENBLAS_NUM_THREADS'] = '1'
from itertools import combinations
from other_drives import *
END = set(L+R)
def place(a, b):
    if {a, b} <= END and a in L and b in R: return 'both_ends'
    if 11 in (a, b): return 'nadir_end' if (a in END or b in END) else 'nadir_other'
    return 'opposite_other' if a < 11 < b else 'same_side'
P2 = [(place(a, b), (a, b)) for a, b in combinations(range(22), 2)]
E3 = [(k, s) for k, s in SETS if k in ('ends3', 'nominal1', 'nominal22')]
def h(a):
    name, start = a; kern._IN[name] = load(*a); D = Data(); c22 = calibrate(range(22), D); S = E3+P2
    C = [calibrate(s, D) for _, s in S]
    cf = [kern.cfg(c22, 0, 0), kern.cfg(c22, 1, 0)]+[kern.cfg(c) for c in C]+[kern.cfg(c, rng=c22) for c in C[len(E3):]]
    lab = [('H0', (), 'full'), ('H1', (), 'full')]+[(k, s, 'full') for k, s in S]+[(k, s, 'S+range22') for k, s in P2]
    st = [np.nan, np.nan]+[heldout(c, s, D) for (_, s), c in zip(S, C)]+[heldout(c, s, D) for (_, s), c in zip(P2, C[len(E3):])]
    o = kern.run(name, cf); return [dict(drive=name, start=start, variant=v, set=k, stations='-'.join(map(str, s)), head=np.median(o['head'][i]), xy=np.median(o['xy'][i]), mirror=int(o['mir'][i].sum()), nees3=np.median(o['nees'][i]), static=st[i]) for i, (k, s, v) in enumerate(lab)]
if __name__ == '__main__':
    with Pool(4) as p: d = pd.DataFrame(sum(p.map(h, JOBS, chunksize=1), []))
    d.to_csv('../results/two_station_all.csv', index=False)
