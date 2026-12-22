"""B3-B5: path statistics, P3 curves vs the corridor RT, and the single reflection needed for a given distortion."""
import json
import numpy as np, pandas as pd
from scipy.interpolate import RegularGridInterpolator
import p4lib as P, paths_core as C
L = P.L3; R = P.P4 / "runs"; P3R = P.P4.parent / "P3/runs"
rms = lambda v: float(np.sqrt(np.mean(np.square(v)))); wrms = lambda v, w: float(np.sqrt(np.average(np.square(v), weights=w)))
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40)

# ---- B3 ----
BINS, NAMES = [-1, 1.7, 2.0, 4.0, 1e9], ["<1.7 (main lobe)", "1.7-2.0 (edge)", "2-4 (side lobe)", ">=4 (separated)"]
KIND = lambda s: s.replace({"left": "wall", "right": "wall", "rear": "end", "curtain": "end", "multi2": "multi", "multi3": "multi"})
st = pd.read_csv(R / "station_paths.csv"); st["pos"], st["set"] = st.task, "CENTER"
tj = pd.read_csv(R / "traj_paths.csv.gz"); po = pd.read_csv(R / "traj_poses.csv.gz"); tj = tj.merge(po[["pos", "x_map_m", "y_map_m", "run"]], on="pos")
tj["r_m"] = np.hypot(tj.x_map_m - P.V4_ANCHOR[0], tj.y_map_m - P.V4_ANCHOR[1]); tj["set"] = "TRAJ"
allp = pd.concat([st[["set", "pos", "r_m", "label", "seq", "tau_ns", "rho", "kappa", "dup"]], tj[["set", "pos", "r_m", "label", "seq", "tau_ns", "rho", "kappa", "dup"]]]); allp["type"] = KIND(allp.label); allp["bin"] = pd.cut(allp.tau_ns, BINS, labels=NAMES, right=False)
npos = allp.groupby("set").pos.nunique()
u = allp[~allp.dup]
t = u.groupby(["set", "type", "bin"], observed=True).agg(n=("pos", "size"), n_pos=("pos", "nunique"), tau_min=("tau_ns", "min"), tau_med=("tau_ns", "median"), rho_med=("rho", "median"), rho_p95=("rho", lambda v: v.quantile(.95)), rho_max=("rho", "max"), kappa_med=("kappa", "median"), kappa_p95=("kappa", lambda v: v.quantile(.95)), kappa_max=("kappa", "max")).reset_index()
t["pos_pct"] = 100 * t.n_pos / t.set.map(npos); t.to_csv(R / "path_inside_le.csv", index=False, float_format="%.5g"); print(t.round(4).to_string())
u.assign(rbin=pd.cut(u.r_m, [0, 1, 2, 3, 4.1]))[u.label.isin(["floor", "left", "right", "ceiling", "rear", "curtain", "transmitted"])].groupby(["set", "label", "rbin"], observed=True).agg(n_pos=("pos", "nunique"), tau_min=("tau_ns", "min"), tau_med=("tau_ns", "median"), tau_max=("tau_ns", "max"), rho_med=("rho", "median"), rho_max=("rho", "max"), kappa_med=("kappa", "median"), kappa_max=("kappa", "max")).reset_index().to_csv(R / "path_by_range.csv", index=False, float_format="%.5g")
d = allp[allp.dup]; dupinfo = {s: dict(n_position=int(npos[s]), with_any=int(d[d.set == s].pos.nunique()), with_single_wall=int(d[(d.set == s) & d.label.isin(["left", "right"])].pos.nunique()), with_floor=int(d[(d.set == s) & (d.label == "floor")].pos.nunique())) for s in npos.index}; print(dupinfo)

# ---- trajectory group contributions at the actual headings, and archive check ----
m = pd.read_csv(R / "pose_distortion.csv.gz"); chk = {}
for run, a in po.groupby("run"):
    q = m[m.set == (f"MEAS_{run}" if run in ("B", "C2") else run)]
    a = a.sort_values("txn"); q = q.iloc[:len(a)] if len(q) == len(a) else q.iloc[[int(np.hypot(q.x_m - x, q.y_m - y).to_numpy().argmin()) for x, y in zip(a.x_map_m, a.y_map_m)]]
    dd = a.s_full.to_numpy() - a.s_direct.to_numpy(); e = q.ds.to_numpy()
    chk[run] = dict(n=len(a), anchor="same" if run not in ("B", "C2") else "RT(5.3564,0) vs V4(5.3586,0.0156)", xy_max=float(np.hypot(q.x_m.to_numpy() - a.x_map_m, q.y_m.to_numpy() - a.y_map_m).max()), dds_max=float(abs(dd - e).max()), dds_rms=rms(dd - e), dds_med=float(np.median(abs(dd - e))), ds_rms_archive=rms(e), ds_rms_trace=rms(dd), corr=float(np.corrcoef(dd, e)[0, 1]))
print(pd.DataFrame(chk).T.to_string())
sp = pd.read_csv(R / "station_poses.csv"); G = [g for g in C.GROUPS if g != "full"]; row = []
sp["s_direct_"], po["r_m"] = sp.s_direct, np.hypot(po.x_map_m - P.V4_ANCHOR[0], po.y_map_m - P.V4_ANCHOR[1])
for name, q in [("CENTER_1106", sp), ("CENTER_899", sp[sp.in899])] + [(f"TRAJ_{k}", v) for k, v in po.groupby("run")] + [("TRAJ_ALL", po)]:
    r = dict(set=name, n=len(q), full=rms(q.s_full - q.s_direct))
    for g in G: r[g], r["resid_" + g] = rms(q["s_" + g] - q.s_direct), rms(q.s_full - q["s_" + g])
    if "a_L4" in q:
        k = abs(q.a_L4) >= 1
        for g in ("full", "nodup"): e = abs(np.rad2deg((q["s_" + g] - q.s_direct) / q.a_L4)[k]); r |= {f"he_med_{g}": e.median(), f"he_p95_{g}": e.quantile(.95), f"he_max_{g}": e.max()}
    row.append(r)
gc = pd.DataFrame(row); gc.to_csv(R / "group_contribution.csv", index=False, float_format="%.5g"); print(gc.round(4).T.to_string())

# ---- B4: P3 curves (phi = 0; concrete floor, plasterboard wall; phase-averaged) at each path's (r, tau, rho) ----
s = pd.read_csv(P3R / "condition_summary.csv"); s = s[(s.kind == "sweep") & (s.phi == 0)]; itp = {}
for g, mat in (("floor", "concrete"), ("wall", "plasterboard")):
    for k in ("ds_rms", "dpsi_rms"):
        q = s[(s.geom == g) & (s.material == mat)].assign(tau=lambda v: v.tau_ns.round(3)).pivot_table(index=["r", "tau"], columns="rho", values=k); q.insert(0, 0.0, 0.0)
        ax = [q.index.levels[0].to_numpy(), q.index.levels[1].to_numpy(), q.columns.to_numpy(float)]; itp[g, k] = RegularGridInterpolator(ax, q.to_numpy().reshape([len(a) for a in ax]))
pred = lambda g, k, r, tau, rho: itp[g, k](np.column_stack([np.clip(r, .3, 3), np.clip(tau, .4, 6), np.clip(rho, 0, 5)]))
w = st[st.label.isin(["floor", "left", "right"]) & ~st.dup].copy(); w["type"] = KIND(w.label)
for g in ("floor", "wall"):
    k = w.type == g
    w.loc[k, "p3_ds"], w.loc[k, "p3_dpsi"] = pred(g, "ds_rms", w.r_m[k], w.tau_ns[k], w.rho[k]), pred(g, "dpsi_rms", w.r_m[k], w.tau_ns[k], w.rho[k])
w.to_csv(R / "p3_vs_corridor_paths.csv", index=False, float_format="%.5g")
gp = pd.read_csv(R / "station_groups.csv"); n9 = sp[sp.in899].merge(st[["task", "x_m", "y_m"]].drop_duplicates(), on=["x_m", "y_m"]).groupby("task").size()
f = gp.pivot(index="task", columns="group", values="ds_rms"); b4 = pd.DataFrame(dict(dx_m=gp.groupby("task").dx_m.first(), n899=n9)).fillna(0)
b4["p3_floor"] = w[w.type == "floor"].groupby("task").p3_ds.apply(lambda v: np.sqrt((v**2).sum())); b4["p3_wall"] = w[w.type == "wall"].groupby("task").p3_ds.apply(lambda v: np.sqrt((v**2).sum())); b4 = b4.fillna(0)
b4["p3_total"] = np.hypot(b4.p3_floor, b4.p3_wall); b4["corridor_floor_phase_avg"] = w[w.type == "floor"].groupby("task").ph_ds_rms.first()
for g in ("full", "nodup", "floor", "wall", "early2"): b4["rt_" + g] = f[g]
b4.to_csv(R / "p3_vs_corridor_station.csv", float_format="%.5g"); print(b4.round(4).to_string())
fl, wa = w[w.type == "floor"], w[w.type == "wall"]
res = dict(duplicates=dupinfo, archive_check=chk, weighted_899={k: wrms(b4[k], b4.n899) for k in b4 if k not in ("dx_m", "n899")},
           floor_ratio_p3_over_corridor=np.quantile(fl.p3_ds / fl.ph_ds_rms, [0, .25, .5, .75, 1]).tolist(), wall_ratio_p3_over_corridor=np.quantile(wa.p3_ds / wa.ph_ds_rms, [0, .25, .5, .75, 1]).tolist(),
           corr_station_p3_vs_rt=float(np.corrcoef(b4.p3_total, b4.rt_full)[0, 1]), ratio_station_rt_over_p3=np.quantile(b4.rt_nodup / b4.p3_total, [0, .25, .5, .75, 1]).tolist())
print(json.dumps(res, indent=1)); (R / "compare_summary.json").write_text(json.dumps(res, indent=1))

# ---- B5: which single reflection gives RMS(ds) 0.35 or a median equivalent heading error of 5 deg ----
bk, T = L.load_banks(), L.load_traces(P3R / "full"); cd = pd.read_csv(P3R / "conditions.csv").set_index("cond"); RHO = np.r_[np.arange(.05, 1, .05), np.arange(1, 5.01, .25)]; rows = []
for i, c in enumerate(T["cond"]):
    q = cd.loc[int(c)]
    if q.group != "main" or q.phi != 0 or (q.geom, q.material) not in (("floor", "concrete"), ("wall", "plasterboard")): continue
    Hd, Hr = L.path_channels(bk, T["jones"][i], T["node"], T["tau"][i], T["ang"][i], L.PSI); s0 = L.s_le(Hd); a = (np.roll(s0, -1) - np.roll(s0, 1)) / np.deg2rad(10); k = abs(a) >= 1
    r0 = np.sqrt((abs(Hr)**2).sum() / (abs(Hd)**2).sum())
    for rho in RHO:
        ds = np.array([L.s_le(Hd + rho / r0 * np.exp(1j * b) * Hr) - s0 for b in np.arange(8) * np.pi / 4]); e = abs(np.rad2deg(ds[:, k] / a[k]))
        rows.append(dict(geom=q.geom, r=q.r, tau_ns=q.tau_ns, rho=rho, ds_rms=rms(ds), he_med=np.median(e)))
B = pd.DataFrame(rows); B.to_csv(R / "inverse_grid.csv", index=False, float_format="%.5g"); need = []
for (g, r, tau), q in B.groupby(["geom", "r", "tau_ns"]):
    x = dict(geom=g, r=r, tau_ns=tau)
    for k, v in (("ds_rms", .35), ("he_med", 5.0)):
        hit = q.rho[q[k] >= v]; x["rho_" + k] = hit.min() if len(hit) else np.nan
    z = q[np.isclose(q.rho, x["rho_he_med"])]; x["ds_rms_at_he5"] = z.ds_rms.iloc[0] if len(z) else np.nan; need.append(x)
N = pd.DataFrame(need); N.to_csv(R / "inverse_required_rho.csv", index=False, float_format="%.4g")
print(N[N.tau_ns.round(2).isin([.2, .4, .8, 1.2, 1.6, 2.0, 3.0, 4.0, 6.0])].pivot_table(index=["geom", "tau_ns"], columns="r", values=["rho_ds_rms", "rho_he_med"], dropna=False).round(2).to_string())
