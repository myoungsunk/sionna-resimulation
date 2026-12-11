"""Audit: does the LiDAR behave differently by its own bearing? Main run 36-angle scans, read only.
Per 30 deg of LiDAR bearing (0 = robot front, + = left): share of valid returns, and intensity if recorded.
usage: bearing_check.py <scratchpad>"""
import sys, os, math
import numpy as np
SP = sys.argv[1]; first = True; V = {}; I = {}; RNG = {}
for run, cnt in (('b', 10), ('c', 7), ('e', 3), ('g', 3), ('h', 3), ('i', 1)):
    for i in range(1, cnt + 1):
        for k in range(1, 37):
            f = '%s/main%s/P%03d/F6_execute_E1/collection/capture/scans/P%03d.npz' % (SP, run, i, k)
            if not os.path.isfile(f): continue
            z = np.load(f, allow_pickle=False)
            if first: print({n: z[n].shape for n in z.files}); first = False
            R = np.asarray(z['ranges'], float); L = z['lengths']; inten = z['intensities'] if 'intensities' in z.files else None
            for j in range(len(L)):
                n = int(L[j]); r = R[j, :n]; th = np.degrees(z['angle_min'][j] + z['angle_inc'][j] * np.arange(n)) % 360
                ok = np.isfinite(r) & (r > 0.15); b = (th // 30).astype(int)
                for s in range(12):
                    m = b == s; V.setdefault(s, []).append(ok[m].mean() if m.any() else np.nan)
                    near = m & ok & (r > 0.8) & (r < 1.5)                      # side walls at about 1 m: seen by every bearing over a sweep
                    if inten is not None and near.any(): I.setdefault(s, []).append(float(np.mean(np.asarray(inten[j, :n], float)[near])))
print('bearing deg | share of beams with a return | mean intensity of returns at 0.8-1.5 m')
for s in range(12): print('%3d..%3d | %.3f | %s' % (30 * s, 30 * s + 30, np.nanmean(V[s]), '%.0f' % np.mean(I[s]) if s in I else '-'))
