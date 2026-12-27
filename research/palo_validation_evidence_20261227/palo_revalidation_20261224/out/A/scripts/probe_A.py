"""Hash sensitivity to the OpenBLAS kernel, and facts used in NOTES_A.md. argv[1] = npz to write."""
import sys, time, hashlib; from pathlib import Path
import numpy as np
P = Path(__file__).resolve().parents[3] / 'wt_A/research/awpl_dlp_vs_anchors_20261221'; sys.path[:0] = [str(P / 'code')]
import run_compare as rc; km = rc.km; out = {}
for d, lay, K, sm in (('Zigzag','line',1,None), ('Zigzag','line',1,'s_all'), ('Loop','line',1,None), ('Loop','line',1,'s_all'), ('Loop','rnd0',4,None)):
    D = rc.DATA[d]; s = rc.s_series(D, d, 'E0', 0, sm) if sm else D['X'][:, 1]; t = time.time()
    o = km.run(D['U'], D['Tr'], D['t0'], D['t1'], D['X'][:, 0], s, rc.ranges(D, d, 'E0', lay, 0, K, 'rate'), rc.LAYOUTS[lay][:K], rc.MODEL, use_s=bool(sm))
    k = f'{d}_{lay}_{K}_{sm}'; out[k] = o['eh']; print(k, hashlib.sha256(o['eh'].tobytes()).hexdigest()[:16], f'{time.time()-t:.1f}s')
np.savez(sys.argv[1], **out)
if len(sys.argv) > 2:
    b = np.load(sys.argv[2])
    for k in out: print(k, 'max |dheading| deg', np.abs(out[k] - b[k]).max())
    print('jobs', len(rc.specs()))
    for d, D in rc.DATA.items():
        X = D['X']; r = D['rng_ep']; s = np.isfinite(X[:, 1])
        print(d, 'rows', len(X), 's finite', s.sum(), 'ranging', len(r), 's finite on ranging', s[r].sum(), 'dropouts', (~D['ok']).sum(), 'max dist A1', np.hypot(D['xr']-rc.A1[0], D['yr']-rc.A1[1]).max())
        for l, a in rc.LAYOUTS.items():
            f = [np.mean(np.hypot(D['xr'][r]-x, D['yr'][r]-y) > 3.3) for x, y in a]; print('  frac epochs >3.3 m', l, np.round(f, 2))
