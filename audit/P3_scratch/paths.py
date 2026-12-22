import numpy as np, pandas as pd
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; P3 = ROOT / "P3"; C0 = 299792458.0
parts = [np.load(f) for f in sorted((P3 / "runs/full").glob("shard_*.npz"))]
cond = np.concatenate([p["cond"] for p in parts]); tau = np.concatenate([p["tau"] for p in parts]); J = np.concatenate([p["jones"] for p in parts]); ang = np.concatenate([p["ang"] for p in parts])
q = pd.read_csv(P3 / "runs/conditions.csv").set_index("cond").loc[cond]
print("n", len(cond), "unique", len(set(cond)), "groups", q.groupby(["group", "geom", "material"], dropna=False).size().to_dict())
A = np.array([5.3564, 0, 1.8]); tag = np.column_stack((q.x, q.y, np.full(len(q), 0.232)))
d = np.linalg.norm(tag - A, axis=1); img = np.tile(A, (len(q), 1))
fl = (q.geom == "floor").to_numpy(); wl = (q.geom == "wall").to_numpy(); no = (q.geom == "none").to_numpy()
img[fl, 2] = 2 * q.plane[fl] - A[2]; img[wl, 1] = 2 * q.plane[wl] - A[1]
l = np.linalg.norm(tag - img, axis=1); ex = (l - d) / C0
r = ~no
print("direct tau vs geometry max ps", abs(tau[:, 0] - d / C0).max() * 1e12)
print("refl: n", r.sum(), "excess vs image-source max ps", abs((tau[r, 1] - tau[r, 0]) - ex[r]).max() * 1e12, "| vs conditions tau_ns max ps", abs((tau[r, 1] - tau[r, 0]) * 1e9 - q.tau_ns[r]).max() * 1e3)
print("none: tau1 all 0", (tau[no, 1] == 0).all(), "jones1 all 0", abs(J[no][:, :, 1]).max() == 0, "| refl: jones1 nonzero all", (abs(J[r][:, :, 1]).reshape(r.sum(), -1).max(1) > 0).all(), "jones0 nonzero all", (abs(J[:, :, 0]).reshape(len(q), -1).max(1) > 0).all())
# departure direction of reflected path must point at the image of the tag (specular), sample print
import sys; sys.path.insert(0, str(P3 / "code/ref")); sys.dont_write_bytecode = True
import pattern_apply as P
kd = P.direction(ang[:, 0, 0], ang[:, 1, 0]); print("direct departure vs (tag-A) max err", abs(kd - (tag - A) / d[:, None]).max())
ka = P.direction(ang[:, 2, 0], ang[:, 3, 0]); print("direct arrival vs (A-tag) max err", abs(ka - (A - tag) / d[:, None]).max())
timg = tag.copy(); timg[fl, 2] = 2 * q.plane[fl] - 0.232; timg[wl, 1] = 2 * q.plane[wl] - tag[wl, 1]
kr = P.direction(ang[r, 0, 1], ang[r, 1, 1]); print("refl departure vs (tagimage-A) max err", abs(kr - (timg[r] - A) / l[r, None]).max())
# metal PEC Jones magnitude at mid node: |J| = lambda/(4 pi l) * sqrt(2) (Frobenius of transverse reflection)
m = (q.material == "metal").to_numpy(); lam = C0 / parts[0]["node_freq_hz"][8]
fro = np.linalg.norm(J[m][:, 8, 1].reshape(m.sum(), -1), axis=1); print("metal n", m.sum(), "Frobenius ratio to PEC min/max", (fro / (lam / (4 * np.pi * l[m]) * np.sqrt(2))).min(), (fro / (lam / (4 * np.pi * l[m]) * np.sqrt(2))).max())
s = q[r].assign(dt_ps=((tau[r, 1] - tau[r, 0]) - ex[r]) * 1e12, ex_ns=ex[r] * 1e9).groupby(["geom", "material"]).apply(lambda g: g.sample(3, random_state=1))[["r", "phi", "tau_ns", "plane", "ex_ns", "dt_ps"]]
print(s.to_string())
print("wall plane min-y margin", (q.plane[wl] - q.y[wl]).min(), "floor plane below tag min margin", (0.232 - q.plane[fl]).min(), "; wall plane y range", q.plane[wl].min(), q.plane[wl].max(), "floor z range", q.plane[fl].min(), q.plane[fl].max())
