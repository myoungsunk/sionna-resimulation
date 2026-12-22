# Degraded-LiDAR scan-to-map tracks (PC, offline, inputs read-only). Reuses the two existing matchers unchanged:
#   Loop   = R30 b_loop3 -> MAP_REFERENCE_R30_20261214/mapref.py (the map-reference rescoring)
#   Zigzag = C2 of 12-11 -> cir_ekf_b_c2_20261215/stage/code/mapicp.py (the matcher behind the paper's Zigzag reference)
# Only the scans are degraded before they reach the matcher. Mode "adapted" also scales the matcher's
# minimum-point counts and (mapref) rms gate, because the fixed counts reject every scan below ~1/3 of the beams.
# usage: python -B run.py OUT_DIR TMP_DIR [N_PROC] [FILTER_SUBSTRING]
import gzip, json, math, os, pickle, sys
from multiprocessing import Pool
import numpy as np

F = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAPER_WORK = r'C:\Users\Myoungsun Kim\Documents\Codex\2026-12-15\cir-1-2-data-b-c2\work'
STAGE = PAPER_WORK + r'\publish\research\cir_ekf_b_c2_20261215\stage'
MAPREF = os.path.join(F, 'MAP_REFERENCE_R30_20261214', 'mapref.py')
LOOP_COL = os.path.join(F, 'R30_RAW_UPLOAD_20261214', 'stage', 'b_loop3_rf', 'collection')
MAPICP = STAGE + r'\code\mapicp.py'
MAPD = os.path.join(os.path.dirname(os.path.dirname(F)), 'REFERENCE_MAP_STATIC_20261203')
X_MAX = 11.5                                   # mapref default result: map without the curtain end wall
SEEDS = range(5)
FOV = dict(L=lambda a: (a > 30) & (a < 150),   # beams REMOVED, body-frame degrees (0 = ahead, + = left)
           R=lambda a: (a < -30) & (a > -150),
           F60=lambda a: np.abs(a) > 60)
FOV_FRAC = dict(L=2 / 3, R=2 / 3, F60=1 / 3)


def cond(beam=1, fov=None, sigma=0., skip=1):
    return dict(beam=beam, fov=fov, sigma=sigma, skip=skip)


SINGLE = {'base': cond(), **{f'beam{k}': cond(beam=k) for k in (2, 4, 8, 16)},
          **{f'fov{k}': cond(fov=k) for k in FOV}, **{f'sig{int(s * 100):02d}': cond(sigma=s) for s in (.02, .05, .10)},
          **{f'skip{k}': cond(skip=k) for k in (2, 4, 8)}}
COMBO = {'c1_beam4_sig05': cond(beam=4, sigma=.05), 'c2_beam8_sig05': cond(beam=8, sigma=.05),
         'c3_F60_sig05': cond(fov='F60', sigma=.05), 'c4_beam4_skip4_sig05': cond(beam=4, skip=4, sigma=.05),
         'c5_F60_beam4_sig05': cond(fov='F60', beam=4, sigma=.05),
         'c6_F60_beam16_skip8_sig10': cond(fov='F60', beam=16, skip=8, sigma=.10)}
CONDS = {**SINGLE, **COMBO}


def degrade(r, amin, ainc, c, rng):
    r = np.array(r, float)
    i = np.arange(len(r))
    if c['beam'] > 1:
        r[i % c['beam'] != 0] = np.nan
    if c['fov']:
        a = np.degrees((amin + ainc * i + np.pi) % (2 * np.pi) - np.pi)
        r[FOV[c['fov']](a)] = np.nan
    if c['sigma']:
        ok = np.isfinite(r) & (r > 0)
        r[ok] += rng.normal(0, c['sigma'], ok.sum())
    return r


def limits(c, mode):
    f = 1. if mode == 'strict' else (1 / c['beam']) * FOV_FRAC.get(c['fov'], 1.)
    return dict(MINPTS=max(8, round(60 * f)), MININL=max(6, round(30 * f)),
                RMSGATE=.03 if mode == 'strict' else math.hypot(.03, c['sigma']))


def load(path, subs, extra):
    s = open(path, encoding='utf8').read()
    for a, b in subs:
        assert s.count(a) == 1, a
        s = s.replace(a, b)
    ns = dict(__file__=path, __name__='degraded', **extra)
    exec(compile(s, path, 'exec'), ns)
    return ns


_NS = {}


def loop(c, mode, seed, tmp):
    ns = _NS.get('loop')
    if ns is None:
        ns = _NS['loop'] = load(MAPREF, [('len(pts) >= 60', 'len(pts) >= MINPTS'), ('if ok.sum() < 30:', 'if ok.sum() < MININL:'),
                                         ("f['rms'] <= .03", "f['rms'] <= RMSGATE")], {})
        ns['_orig'] = ns['scan_msg']
    ns.update(limits(c, mode))
    rng, n = np.random.default_rng(1000 + seed), [0]

    def scan_msg(b):
        t, s = ns['_orig'](b)
        n[0] += 1
        if (n[0] - 1) % c['skip']:
            return -1, s                        # outside the odom span: mapref skips it
        s['ranges'] = degrade(s['ranges'], s['angle_min'], s['angle_inc'], c, rng)
        return t, s
    ns['scan_msg'] = scan_msg
    out = os.path.join(tmp, f'{os.getpid()}.json')
    ns['run'](LOOP_COL, out, X_MAX)
    tr = json.load(open(out))['track']
    os.remove(out)
    return (np.array([r['t_mono'] for r in tr]), np.array([r['ref'][2] for r in tr]), np.array([r['fit'] for r in tr]))


def zigzag(c, mode, seed, tmp):
    ns = _NS.get('zz')
    if ns is None:
        os.environ['BC2_ROOT'] = (STAGE + r'\inputs').replace('\\', '/')
        sys.path.insert(0, STAGE + r'\code')
        ns = _NS['zz'] = load(MAPICP, [("MAPD=ROOT+'/maps/REFERENCE_MAP_STATIC_20261203'", 'MAPD=MAPD_'),
                                       ('if ok.sum()<30: return pose,None,0', 'if ok.sum()<MININL: return pose,None,0'),
                                       # a failed scan keeps the odom-carried pose (same as mapref) instead of a gap
                                       ('rows.append(dict(t=t,mx=np.nan,my=np.nan,myaw=np.nan,n=0))',
                                        'rows.append(dict(t=t,mx=seed[0]-REAR0,my=seed[1]-LAT0,myaw=seed[2],n=0))')],
                               dict(MAPD_=MAPD.replace('\\', '/'), MININL=30))
        ns['_scans'] = ns['scans']('C2')
    ns.update(MININL=limits(c, mode)['MININL'])
    rng = np.random.default_rng(1000 + seed)
    work = os.path.join(tmp, f'zz{os.getpid()}')
    os.makedirs(work, exist_ok=True)
    os.environ['WORK'] = work
    pickle.dump([(st, amin, ainc, degrade(r, amin, ainc, c, rng)) for st, amin, ainc, r in ns['_scans'][::c['skip']]],
                open(os.path.join(work, 'scans_C2.pkl'), 'wb'))
    D = ns['run']('C2')
    return D.t.values, D.myaw.values, (D.n.values > 0)


def job(a):
    route, name, mode, seed, out, tmp = a
    dst = os.path.join(out, f'{route}__{name}__{mode}__s{seed}.npz')
    if not os.path.exists(dst):
        t, yaw, fit = (loop if route == 'Loop' else zigzag)(CONDS[name], mode, seed, tmp)
        np.savez_compressed(dst, t=t, yaw=yaw, fit=fit)
    return dst


def jobs(out, tmp):
    for route in ('Zigzag', 'Loop'):
        for name, c in CONDS.items():
            changed = c['beam'] > 1 or c['fov'] or c['sigma']      # skip-only and base: adapted == strict
            for mode in ('strict', 'adapted') if changed else ('strict',):
                for seed in (SEEDS if c['sigma'] else (0,)):
                    yield route, name, mode, seed, out, tmp


if __name__ == '__main__':
    out, tmp = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    os.makedirs(tmp, exist_ok=True)
    todo = [j for j in jobs(out, tmp) if len(sys.argv) < 5 or sys.argv[4] in '__'.join(map(str, j[:4]))]
    print(len(todo), 'jobs', flush=True)
    with Pool(int(sys.argv[3]) if len(sys.argv) > 3 else 12, maxtasksperchild=8) as p:
        for d in p.imap_unordered(job, todo):
            print(os.path.basename(d), flush=True)
