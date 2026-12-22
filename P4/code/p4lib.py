"""P4 helpers: existing path traces -> per-path channels, reflector labels, 30% LE. Post-processing only."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json, sys
import numpy as np

P4 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P4.parent / "P3/code"))
import p3lib as L3            # frozen pattern_apply, fp_proxy, fit, distortion
import meas_ffd_forward as M

REPO = L3.REPO
ZIP = REPO / "deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip"
FREQ, C0 = L3.FREQ, L3.C0
RT_ANCHOR, V4_ANCHOR = np.array([5.3564, 0.0, 1.8]), np.array([5.3586, 0.0156, 1.8])
SCENE = json.loads(ZipFile(ZIP).read("02_simulation/scene_f6/SCENE.json"))
NAMES = {i + 1: b["object"] for i, b in enumerate(SCENE["material_bindings"])}   # Sionna object id = load order


def surface(i):
    n = NAMES[int(i)]
    return n.split("_")[0]


def label(ev, ob):
    k = int((ev != 0).sum())
    if k == 0: return "direct"
    if (ev == 4).any(): return "transmitted"
    return surface(ob[0]) if k == 1 else f"multi{k}"


def load_trace(src):
    """Return per-path union arrays with a presence mask, for both storage formats."""
    a = dict(np.load(src))
    if "bin_path_offsets" not in a:
        return dict(tau=a["tau"], ang=a["ang"], jones=a["jones"], node=a["node_freq_hz"], present=a["present"], ev=a["interactions"], ob=a["objects"].astype(np.int64))
    off = a["bin_path_offsets"]; nb = len(off) - 1; keys, rows = {}, []
    for k in range(nb):
        seen = {}
        for p in range(off[k], off[k + 1]):
            base = (tuple(a["interactions"][p]), tuple(a["objects"][p]), int(round(a["tau"][p] * 1e13)))
            seen[base] = seen.get(base, -1) + 1
            # A delay can round to either side between bins; match the neighbour before opening a new path.
            for d in (0, -1, 1):
                key = (base[0], base[1], base[2] + d, seen[base])
                if key in keys and (k, keys[key]) not in seen: break
            else:
                key = base + (seen[base],); keys[key] = len(keys)
            i = keys[key]; seen[(k, i)] = 0; rows.append((k, i, p))
    n = len(keys); r = np.array(rows)
    J = np.zeros((nb, n, 3, 3), complex); pres = np.zeros((nb, n), bool); J[r[:, 0], r[:, 1]] = a["jones"][r[:, 2]]; pres[r[:, 0], r[:, 1]] = True
    assert pres.sum() == len(r)
    first = np.array([r[r[:, 1] == i, 2][0] for i in range(n)])
    return dict(tau=a["tau"][first], ang=a["ang"][first].T, jones=J, node=a["node_freq_hz"], present=pres, ev=a["interactions"][first], ob=a["objects"][first])


def bank():
    return M._DirectBank([L3.BANK_DIR / f"{p}_bank.npz" for p in M.PORTS], "npz_257")


def path_channels(bk, t, yaws_deg):
    """(path, yaw, freq, tag port) at anchor TX port 0. The field contraction is the frozen FFD forward's."""
    J = L3.P.interp_jones(t["jones"], t["node"], FREQ, t["present"])
    dirn = lambda th, ph: L3.P.direction(th, ph)
    n, m = len(t["tau"]), len(yaws_deg)
    tx = bk._field(dirn(t["ang"][0], t["ang"][1]), np.broadcast_to(L3.ANCHOR_ROT, (n, 3, 3)), bk.angular[0])       # (n, f, 3)
    e = np.einsum("fnij,nfj->nfi", J, tx) * np.exp(-2j * np.pi * t["tau"][:, None] * FREQ)[..., None] * M.FIELD_SCALE2
    y = np.deg2rad(np.asarray(yaws_deg, float)); R = np.zeros((m, 3, 3)); R[:, 2, 2] = 1
    R[:, 0, 0] = R[:, 1, 1] = np.cos(y); R[:, 1, 0] = np.sin(y); R[:, 0, 1] = -R[:, 1, 0]
    d = np.repeat(dirn(t["ang"][2], t["ang"][3]), m, axis=0); R = np.tile(R, (n, 1, 1))
    out = np.empty((n, m, len(FREQ), 2), complex)
    for q in range(2):
        out[..., q] = np.einsum("nmfi,nfi->nmf", bk._field(d, R, bk.angular[q]).reshape(n, m, len(FREQ), 3), e)
    return out


def tap(h):
    """First-path tap by fp_proxy's rule."""
    m = abs(np.fft.ifft(h * np.hanning(257)[None, :, None], n=1028, axis=1))
    ref = m[np.arange(len(h)), :, m.max(axis=1).argmax(axis=1)]
    return (ref >= 0.30 * ref.max(axis=1, keepdims=True)).argmax(axis=1)


def at_tap(h, k):
    """CIR value of (..., yaw, freq, port) at each yaw's tap k."""
    ker = np.exp(2j * np.pi * k[:, None] * np.arange(257) / 1028) * np.hanning(257)
    return np.einsum("yf,...yfq->...yq", ker, h)
