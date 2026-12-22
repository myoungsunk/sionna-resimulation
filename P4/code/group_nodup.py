"""Audit follow-up: s at the actual heading with the duplicate path removed from every group; duplicates per wall panel."""
import os
for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"): os.environ[v] = "1"
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
from zipfile import ZipFile
import json
import numpy as np, pandas as pd
import p4lib as P, paths_core as C
R, T = P.P4 / "runs", P.P4 / "server_trace"; rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
B = "02_simulation/results/"; ONLY = {k: v for k, v in C.GROUPS.items() if k not in ("full", "nodup", "late2")}


def solve(bk, src, yaws, dups):
    """dups: dup flag of the non-direct paths in stored order (same order as the path table)."""
    t = P.load_trace(src); lab = np.array([P.label(e, o) for e, o in zip(t["ev"], t["ob"])]); i0 = int(np.flatnonzero(lab == "direct")[0])
    d = np.insert(np.asarray(dups, bool), i0, False); assert len(d) == len(lab); q = dict(lab=lab, dup=d, tau=(t["tau"] - t["tau"][i0]) * 1e9)
    h = P.path_channels(bk, t, yaws); tot = h[~d].sum(0); o = dict(direct=P.L3.s_le(h[i0]), all=P.L3.s_le(tot))
    for g, f in ONLY.items():
        m = f(q) & ~d; m[i0] = False; x = h[m].sum(0); o["with_" + g], o["without_" + g] = P.L3.s_le(h[i0] + x), P.L3.s_le(tot - x)
    return o


def chunk(a):
    bk = P.bank(); return [dict(pos=i) | {k: v[0] for k, v in solve(bk, T / f"rt1/trace/position_{i:05}.npz", np.array([y]), d).items()} for i, y, d in a]


if __name__ == "__main__":
    tj = pd.read_csv(R / "traj_paths.csv.gz"); po = pd.read_csv(R / "traj_poses.csv.gz"); dup = {i: g.to_numpy() for i, g in tj.groupby("pos").dup}
    jobs = [(int(i), y, dup[i]) for i, y in zip(po.pos, po.yaw_deg)]
    with ProcessPoolExecutor(8) as ex: tr = pd.DataFrame([r for c in ex.map(chunk, [jobs[k:k + 200] for k in range(0, len(jobs), 200)]) for r in c])
    tr = po[["pos", "run", "x_map_m", "y_map_m", "yaw_deg", "s_full", "s_nodup"]].merge(tr, on="pos"); assert abs(tr["all"] - tr.s_nodup).max() < 2e-6
    z = ZipFile(P.ZIP); st = pd.read_csv(R / "station_paths.csv"); sp = pd.read_csv(R / "station_poses.csv"); bk = P.bank(); out = []
    for r in json.loads(z.read(B + "RUN_MANIFEST.json"))["receipts"]:
        q = sp[(sp.x_m == r["x_m"]) & (sp.y_m == r["y_m"])]; o = solve(bk, BytesIO(z.read(B + r["path"])), q.yaw_deg.to_numpy(), st[st.task == r["task"]].dup); out.append(q[["pose_id", "x_m", "y_m", "yaw_deg", "in899", "s_full", "s_nodup"]].assign(**o))
    ce = pd.concat(out); assert abs(ce["all"] - ce.s_nodup).max() < 1e-6
    ce.to_csv(R / "group_nodup_station.csv", index=False, float_format="%.8g"); tr.to_csv(R / "group_nodup_traj.csv.gz", index=False, float_format="%.8g")
    rows = [dict(set=n, group=g, only=rms(q["with_" + g] - q.direct), resid=rms(q["all"] - q["with_" + g]), without=rms(q["without_" + g] - q.direct), all=rms(q["all"] - q.direct)) for n, q in (("899", ce[ce.in899]), ("1106", ce), ("traj", tr)) for g in ONLY]
    t = pd.DataFrame(rows); t.to_csv(R / "group_nodup_summary.csv", index=False, float_format="%.5g"); print(t.round(4).to_string())
    tr["r"] = np.hypot(tr.x_map_m - P.V4_ANCHOR[0], tr.y_map_m - P.V4_ANCHOR[1]); tr["rbin"] = pd.cut(tr.r, [0, 1, 2, 3, 4]).astype(str); rows = []
    for by, g in [("run", x) for x in tr.groupby("run")] + [("range", x) for x in tr.groupby("rbin")] + [("all", ("all", tr))]:
        k, q = g; f, w = q.with_floor - q.direct, q.with_wall - q.direct; rows.append(dict(by=by, key=k, n=len(q), all=rms(q["all"] - q.direct), floor=rms(f), wall=rms(w), wall_gt_floor_pct=100 * (abs(w) > abs(f)).mean()))
    t = pd.DataFrame(rows); t.to_csv(R / "floor_vs_wall.csv", index=False, float_format="%.5g"); print(t.round(4).to_string())
    # duplicates per single-bounce wall panel, with the hit point's distance to the quad's shared triangle edge (vertex 0 - vertex 2)
    a = tj[tj.label.isin(["left", "right"])].merge(po[["pos", "x_map_m", "y_map_m"]], on="pos").rename(columns={"x_map_m": "x", "y_map_m": "y"}); a = a.assign(A0=P.V4_ANCHOR[0], A1=P.V4_ANCHOR[1], set="traj", panel=a.seq.str.strip("R>"))
    b = st[st.label.isin(["left", "right"])].rename(columns={"x_m": "x", "y_m": "y", "task": "pos"}); b = b.assign(A0=P.RT_ANCHOR[0], A1=P.RT_ANCHOR[1], set="center", panel=b.seq.str.strip("R>")); rows = []
    for (s, n), q in pd.concat([a, b]).groupby(["set", "panel"]):
        V = np.array([list(map(float, l.split())) for l in z.read(next(k for k in z.namelist() if k.endswith(f"/{n}.ply"))).decode().replace("\r", "").split("end_header\n")[1].split("\n")[:4]])
        u = q.groupby("pos").agg(x=("x", "first"), y=("y", "first"), A0=("A0", "first"), A1=("A1", "first"), dup=("dup", "any"))
        if np.ptp(V[:, 1]) > 1e-6: continue
        c = V[0, 1]; f = (c - u.A1) / ((c - u.A1) + (c - u.y)); X, Z = u.A0 + f * (u.x - u.A0), 1.8 + f * (.232 - 1.8); e = V[2] - V[0]
        dist = abs((X - V[0, 0]) * e[2] - (Z - V[0, 2]) * e[0]) / np.hypot(e[0], e[2]); qd, qn = dist[u.dup], dist[~u.dup]
        rows.append(dict(set=s, panel=n, n_pos=len(u), n_dup=int(u.dup.sum()), dup_pct=100 * u.dup.mean(), dist_dup_min=qd.min(), dist_dup_med=qd.median(), dist_dup_max=qd.max(), dist_single_min=qn.min(), dist_single_med=qn.median(), dist_single_max=qn.max(), n_within5cm=int((dist < .05).sum()), dup_within5cm=int((u.dup & (dist < .05)).sum())))
    t = pd.DataFrame(rows); t.to_csv(R / "duplicate_by_panel.csv", index=False, float_format="%.4g"); print(t.round(3).to_string())
