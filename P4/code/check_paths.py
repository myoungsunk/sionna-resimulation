"""Reflector labels vs mirror-image delays (scene planes), and rho on the 24- vs 72-heading grid."""
from io import BytesIO
from zipfile import ZipFile
import json
import numpy as np, pandas as pd
import p4lib as P
R = P.P4 / "runs"; z = ZipFile(P.ZIP); plane = {}; out = {}
for o in P.NAMES.values():
    t = z.read(next(n for n in z.namelist() if n.endswith(f"/{o}.ply"))).decode().replace("\r", "").split("end_header\n")[1].split("\n")[:4]
    v = np.array([list(map(float, l.split())) for l in t]); ax = int(np.ptp(v, axis=0).argmin()); plane[o] = (ax, v[0, ax])
po = pd.read_csv(R / "traj_poses.csv.gz")[["pos", "x_map_m", "y_map_m"]].rename(columns={"x_map_m": "x_m", "y_map_m": "y_m"})
for name, p, A in (("center", pd.read_csv(R / "station_paths.csv"), P.RT_ANCHOR), ("traj", pd.read_csv(R / "traj_paths.csv.gz").merge(po, on="pos"), P.V4_ANCHOR)):
    p = p[p.label.isin(["floor", "ceiling", "left", "right", "rear", "curtain"])]; ob = p.seq.str.strip("R>").to_numpy(); ax = np.array([plane[o][0] for o in ob]); c = np.array([plane[o][1] for o in ob])
    tag = np.column_stack((p.x_m, p.y_m, np.full(len(p), .232))); im = tag.copy(); i = np.arange(len(p)); im[i, ax] = 2 * c - tag[i, ax]
    e = abs((np.linalg.norm(im - A, axis=1) - np.linalg.norm(tag - A, axis=1)) / P.C0 * 1e9 - p.tau_ns.to_numpy()) * 1e3
    out[name] = {k: dict(n=int((p.label == k).sum()), max_err_ps=float(e[p.label == k].max())) for k in p.label.unique()}
bk = P.bank(); w = []
for k in (0, 6, 12, 18, 24, 31):
    t = P.load_trace(BytesIO(z.read(f"02_simulation/results/trace/position_{k:03}.npz"))); h = P.path_channels(bk, t, P.L3.PSI); i0 = [P.label(a, b) for a, b in zip(t["ev"], t["ob"])].index("direct")
    r = [np.sqrt((abs(h[:, ::s])**2).sum((1, 2, 3)) / (abs(h[i0, ::s])**2).sum()) for s in (1, 3)]; w.append(float(abs(r[1] / r[0] - 1).max()))
out["rho_24_vs_72_max_relative"] = max(w); out["status"] = "PASS" if max(v["max_err_ps"] for n in ("center", "traj") for v in out[n].values()) < .1 else "FAIL"
(R / "path_check.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out))
