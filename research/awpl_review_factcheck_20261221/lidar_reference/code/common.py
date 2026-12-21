"""Shared helpers: rescoring stored C6 series against an alternative reference heading.
Mirrors ekf.py: error at each RF row time t = wrap(psi_est - interp(t, Tr.t, Tr.yaw)); per-seed RMSE = sqrt(mean over epochs);
Table I = median over seeds 10..29."""
from pathlib import Path
import json
import numpy as np

REPO = Path('/home/user/sionna-resimulation')
C6 = REPO/'research/awpl_c6_range_error_20261217'
OUT = Path(__file__).resolve().parent.parent/'out'
OUT.mkdir(exist_ok=True)
ARMS = ['H0', 'H1', 'H2']

def wrap(a):
    return (a+np.pi) % (2*np.pi) - np.pi

def load_route(route):
    f = np.load(C6/'inputs'/f'{route}.npz', allow_pickle=False)
    return {k: f[k] for k in f.files}

def load_series(route, arm):
    s = np.load(C6/'results/series'/f'kr716_{route}_{arm}.npz', allow_pickle=False)
    return s['t'], s['h'], s['p']

def table(route, new_ref=None):
    """new_ref: (t, yaw_rad unwrapped) alternative reference. Returns per-arm median heading RMSE (deg)."""
    d = load_route(route); Tr = d['Tr']
    res = {}
    for arm in ARMS:
        t, h, _ = load_series(route, arm)
        old = np.interp(t, Tr[:, 0], Tr[:, 3])
        est = np.deg2rad(h) + old[:, None]
        ref = old if new_ref is None else np.interp(t, new_ref[0], new_ref[1])
        e = np.rad2deg(wrap(est - ref[:, None]))
        per = np.sqrt((e**2).mean(0))
        res[arm] = dict(median=float(np.median(per)), per_seed=per.tolist())
    return res

def dump(name, obj):
    (OUT/name).write_text(json.dumps(obj, indent=2))
