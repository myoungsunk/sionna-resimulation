"""Trace direct + one planar reflection with the frozen F6 runtime (thin wrapper around run_f6_rt / G8 capture_trace)."""
import argparse
import csv
import json
from pathlib import Path
import time

import numpy as np
import run_f6_rt as f6

ap = argparse.ArgumentParser()
ap.add_argument("--conditions", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--shard", required=True)
ap.add_argument("--only", type=int, nargs="*")
args = ap.parse_args()
shard, shards = map(int, args.shard.split("/"))
STATION = Path("/station")
core, _, versions = f6.load_runtime(Path("/ref"))
spec = json.loads((STATION / "scene_f6/SCENE.json").read_text())
native = json.loads((STATION / "M7_RT_CONFIG.json").read_text())
cfg = native["solver"]
freq = np.load(STATION / "merged_results/frequencies_hz.npy")
bins = core.node_bins(len(freq), "17")
assert bins == native["base_node_bins"] and cfg == json.loads(core.C.SOLVER_SOURCE.read_text())["solver"]
ax, ay, az = (spec["anchor"][k] for k in ("x_m", "y_m", "z_m"))
length, width = spec["map"]["approximate_plan_dimensions_m"]
height = spec["map"]["ceiling_height_m"]
setup = core.CorridorSetup(length_m=length, width_m=width, height_m=height, anchor_x_m=ax, anchor_y_m=ay,
                           anchor_standoff_m=height - az, robot_antenna_z_m=spec["tag"]["z_m"])
assert np.allclose(setup.anchor_position, [5.3564, 0, 1.8], atol=1e-12)
MATERIAL = {"metal": dict(itu_type="metal", thickness_m=0.01), "concrete": dict(itu_type="concrete", thickness_m=0.2),
            "plasterboard": dict(itu_type="plasterboard", thickness_m=0.0125)}   # last two = F6 SCENE.json bindings
NONE = int(core.rt.constants.InteractionType.NONE)
SPECULAR = int(core.rt.constants.InteractionType.SPECULAR)
meshes = args.out / f"mesh_{shard}"
meshes.mkdir(parents=True)


def bindings(row):
    if row["geom"] == "none":
        return []
    p = float(row["plane"])
    # One large triangle: no shared edge that could split or duplicate the specular path.
    uv = np.array([[-60.0, -40.0], [60.0, -40.0], [0.0, 80.0]])
    v = [(ax + a, b, p) if row["geom"] == "floor" else (ax + a, p, az + b) for a, b in uv]
    path = meshes / f"c{row['cond']}.ply"
    path.write_text("ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\n"
                    "element face 1\nproperty list uchar int vertex_indices\nend_header\n"
                    + "".join("%.9g %.9g %.9g\n" % q for q in v) + "3 0 1 2\n")
    return [dict(object="plane", ply=path.name, sha256=f6.sha(path), **MATERIAL[row["material"]])]


rows = list(csv.DictReader(args.conditions.open(newline="")))
rows = [r for r in rows if int(r["cond"]) in args.only] if args.only else rows[shard::shards]
out = dict(cond=[], jones=[], tau=[], ang=[])
solver = core.rt.PathSolver()
for n, row in enumerate(rows):
    t0 = time.monotonic()
    scene = f6.load_scene(core, meshes, dict(material_bindings=bindings(row)), setup)
    task = dict(x=float(row["x"]), y=float(row["y"]), tag=f"cond_{row['cond']}")
    raw, used = f6.capture_trace(core, scene, solver, cfg, freq, bins, task, setup)
    ev = raw["interactions"]
    direct = np.flatnonzero((ev == NONE).all(axis=1))
    refl = np.flatnonzero(((ev == SPECULAR).sum(axis=1) == 1) & ((ev == NONE).sum(axis=1) == ev.shape[1] - 1))
    want = 0 if row["geom"] == "none" else 1
    if len(direct) != 1 or len(refl) != want or len(ev) != 1 + want or not raw["present"].all() or list(used) != bins:
        raise ValueError(f"{task['tag']}: unexpected path set {ev.tolist()} nodes {len(used)}")
    order = np.r_[direct, refl]
    pad = 2 - len(order)
    out["cond"].append(int(row["cond"]))
    out["jones"].append(np.pad(raw["jones"][:, order], ((0, 0), (0, pad), (0, 0), (0, 0))))
    out["tau"].append(np.pad(raw["tau"][order], (0, pad)))
    out["ang"].append(np.pad(np.asarray(raw["ang"])[:, order], ((0, 0), (0, pad))))
    if n < 3 or n % 20 == 0:
        print(json.dumps(dict(cond=int(row["cond"]), n=n, of=len(rows), s=round(time.monotonic() - t0, 2))), flush=True)
np.savez_compressed(args.out / f"shard_{shard}.npz", node_freq_hz=freq[bins], freqs_hz=freq, **{k: np.array(v) for k, v in out.items()})
(args.out / f"shard_{shard}.json").write_text(json.dumps(dict(status="COMPLETE", n=len(rows), versions=versions, solver=cfg, node_bins=bins)))
