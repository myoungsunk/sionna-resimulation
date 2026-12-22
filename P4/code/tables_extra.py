"""Tables that need every earlier output: duplicate-free position map, 899-pose heading error, required attenuation."""
import json
import numpy as np, pandas as pd
import p4lib as P
R = P.P4 / "runs"; rms = lambda v: float(np.sqrt(np.mean(np.square(v)))); q95 = lambda v: v.quantile(.95)
po = pd.read_csv(R / "traj_poses.csv.gz"); po["r"] = np.hypot(po.x_map_m - P.V4_ANCHOR[0], po.y_map_m - P.V4_ANCHOR[1]); po["dn"] = po.s_nodup - po.s_direct
po["he"] = abs(np.rad2deg(po.dn / po.a_L4)).where(abs(po.a_L4) >= 1); po["rbin"] = pd.cut(po.r, [0, 1, 2, 3, 4]); po["ybin"] = pd.cut(abs(po.y_map_m), [-.001, .05, .2, .4, .7])
for by, name in ((["rbin", "ybin"], "map_by_position_nodup"), (["rbin"], "map_by_range_nodup")):
    po.groupby(by, observed=True).agg(n=("dn", "size"), n_run=("run", "nunique"), ds_rms=("dn", rms), ds_max=("dn", lambda v: abs(v).max()), kept=("he", lambda v: v.notna().mean()), he_med=("he", "median"), he_p95=("he", q95)).reset_index().to_csv(R / f"{name}.csv", index=False, float_format="%.5g")
sp = pd.read_csv(R / "station_poses.csv"); c = pd.read_csv(R / "pose_distortion.csv.gz"); sp["a"] = c[c.set == "CENTER"].a_psi.to_numpy(); assert abs(sp.s_L4 - c[c.set == "CENTER"].s_L4.to_numpy()).max() < 1e-6
out = {}
for n, q in (("1106", sp), ("899", sp[sp.in899])):
    for g in ("full", "nodup"):
        for t in (.5, 1.0):
            k = abs(q.a) >= t; e = abs(np.rad2deg((q["s_" + g] - q.s_direct) / q.a)[k]); out[f"{n}_{g}_a{t}"] = dict(kept_pct=100 * k.mean(), he_med=e.median(), he_p95=q95(e), he_max=e.max(), ds_rms=rms(q["s_" + g] - q.s_direct))
x = abs(sp.s_full - sp.s_nodup); out["dup_effect"] = dict(n1106_gt_002=int((x > .02).sum()), max1106=x.max(), n899_gt_002=int((x[sp.in899] > .02).sum()), max899=x[sp.in899].max())
xt = abs(po.s_full - po.s_nodup); out["dup_effect_traj"] = dict(n_gt_002=int((xt > .02).sum()), n_gt_005=int((xt > .05).sum()), max=xt.max(), max_ds_archive=abs(po.s_full - po.s_direct).max(), max_ds_nodup=abs(po.dn).max())
# Extra direct-path loss that would turn the scene's own floor / wall reflection into the required one.
N = pd.read_csv(R / "inverse_required_rho.csv"); st = pd.read_csv(R / "station_paths.csv"); st = st[~st.dup & st.label.isin(["floor", "left", "right"])]; rows = []
for r in (1, 2, 3):
    for g, lab in (("floor", ["floor"]), ("wall", ["left", "right"])):
        z = st[st.label.isin(lab)]; z = z[abs(z.r_m - r) < .1]
        if z.empty: continue
        p = z.sort_values("rho").iloc[-1]; q = N[(N.geom == g) & (N.r == r)]
        for k in ("rho_ds_rms", "rho_he_med"):
            u = q[q[k].notna()]
            if u.empty: continue
            i = (u.tau_ns - p.tau_ns).abs().idxmin(); rows.append(dict(geom=g, r=r, scene_tau=p.tau_ns, scene_rho=p.rho, target=k[4:], need_tau=u.tau_ns[i], need_rho=u[k][i], loss_dB=20 * np.log10(u[k][i] / p.rho), far=abs(u.tau_ns[i] - p.tau_ns) > .2))
A = pd.DataFrame(rows); A.to_csv(R / "inverse_vs_scene.csv", index=False, float_format="%.4g"); (R / "extra_summary.json").write_text(json.dumps(out, indent=1, default=float)); print(json.dumps(out, indent=0, default=float)); print(A.round(3).to_string())
print(N.groupby("geom").agg(ds_min=("rho_ds_rms", "min"), he_min=("rho_he_med", "min")), N[N.tau_ns <= 2].groupby("geom").ds_rms_at_he5.describe().round(3))
