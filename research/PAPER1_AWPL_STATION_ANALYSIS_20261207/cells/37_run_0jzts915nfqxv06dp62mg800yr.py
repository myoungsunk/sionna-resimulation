# cell 37 | run run_0jzts915nfqxv06dp62mg800yr | status succeeded | admitted 2026-12-07T10:58:04.367Z
# null까지 유효한 수정 예측식을 Monte Carlo와 실측(잡음 주입, 실제 packet)에 대조
# group: 포트 이득 보정 확인, heading 역산 오차, 잡음 주입, 수정 예측식
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import glob as _glob, os, pathlib
_plugins = os.environ.get("CS_PLUGINS") or (os.environ["CS_WORKDIR"].rpartition("/claude-science-work/")[0] if os.environ.get("CS_WORKDIR") else os.environ.get("HOME", "")) + "/.claude/plugins/synced/*"
try:
    _helper_files = [f for g in ("", "~g*") for f in _glob.glob(_plugins + "/claude-science" + g + "/skills/sci-core-figure-style/kernel.py") if os.path.isfile(f) and os.access(f, os.R_OK) and (_plugins == os.environ.get("CS_PLUGINS") or os.name == "posix" and all(not s.st_mode & (0o22 if s.st_gid else 2) and s.st_uid in (0, os.getuid()) for s in map(os.stat, [f, *list(pathlib.Path(f).parents)[:8]])))]
    exec(pathlib.Path(max(_helper_files, key=os.path.getctime) if len({f.rpartition("/claude-science")[0] for f in _helper_files}) == 1 else "/helpers-not-found").read_text(encoding="utf-8"))
except OSError:
    print("figure helpers not loaded")
    apply_figure_style = lambda **k: None
    set_frame = panel_letter = goodness_arrow = lambda *a, **k: None
    panel_crops = lambda *a, **k: {}
    render_check = lambda *a, **k: dict.fromkeys(("overlaps", "outside", "cut", "small", "on_data"), ())
import numpy as np, pandas as pd, matplotlib as mpl, matplotlib.pyplot as plt
apply_figure_style(frame="boxed", sizes=(8, 8, 7))
mpl.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
                     "mathtext.fontset": "stix", "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True, "savefig.dpi": 600})
# Methods:
# 1. Corrected prediction: sigma_psi = sigma / sqrt(4 eta^2 sin^2(2 Delta) + 2 sqrt(2 pi) eta sigma), which equals the linear result sigma/(2 eta |sin 2 Delta|) at high sensitivity and sqrt(sigma/eta)/sqrt(2 sqrt(2 pi)) at a sensitivity null.
# 2. Panel (a): ideal model s = eta cos 2 Delta (eta = 0.85) plus Gaussian noise, 4000 draws per heading, inverted by Delta = arccos(clip(s/eta))/2 with the candidate nearest the true heading.
# 3. Panels (b) and (c): R5 station sweeps within 1.5 m of the point below the anchor; s0 + eta cos 2(psi - psi0) fitted per station attempt to pose-mean s.
# 4. Panel (b): Gaussian noise of standard deviation 0, 0.1 or 0.2 added to pose-mean s (300 draws) before inversion; sigma in the prediction is sqrt(fit residual^2 + injected^2).
# 5. Panel (c): every single transaction inverted; sigma is sqrt(fit residual^2 + per-transaction sigma_s^2) of its pose.
# 6. Solid lines with markers are RMS errors in eight bins of |sin 2 Delta|; predictions are evaluated per pose and combined as RMS within each bin.
def invert(s, s0, eta, psi0, tru):
    dl = np.rad2deg(np.arccos(np.clip((s - s0)/eta, -1, 1)))/2; best = np.full(np.shape(s), np.inf)
    for sg in (1, -1):
        for k in (0, 180):
            e = (psi0 + sg*dl + k - tru + 180) % 360 - 180; best = np.where(np.abs(e) < np.abs(best), e, best)
    return best
K = 2*np.sqrt(2*np.pi)
lin = lambda sig, eta, sn: np.rad2deg(sig/(2*eta*sn))
cor = lambda sig, eta, sn: np.rad2deg(sig/np.sqrt(4*eta**2*sn**2 + K*eta*sig))
rng = np.random.default_rng(2)
# (a) ideal model Monte Carlo
eta0 = 0.85; dd = np.linspace(0.5, 44.5, 45); snA = np.sin(2*np.deg2rad(dd)); mc = {}
for sg in (0.05, 0.1, 0.2):
    s = eta0*np.cos(2*np.deg2rad(dd))[None, :] + rng.normal(0, sg, (4000, len(dd)))
    mc[sg] = np.sqrt((invert(s, 0.0, eta0, 0.0, dd[None, :])**2).mean(0))
    r = mc[sg]/cor(sg, eta0, snA); print(f"ideal MC sigma={sg}: MC/corrected ratio min {r.min():.2f} max {r.max():.2f}; at null MC {mc[sg][0]:.1f} deg, corrected {cor(sg,eta0,snA[0]):.1f}, linear {lin(sg,eta0,snA[0]):.0f}")
# data
wd = os.environ.get("CS_WORKDIR", ".") + "/.cache"; pose = pd.read_csv(wd + "/eqcheck_pose.csv"); pose = pose[pose.dx.abs() < 1.5].copy()
edges = np.linspace(0, 1, 9); pose["bin"] = np.clip(np.digitize(pose.sens, edges) - 1, 0, 7); xc = pose.groupby("bin").sens.median()
binrms = lambda v, b: np.array([np.sqrt(np.mean(v[..., (b == k)]**2)) for k in range(8)])
inj = {}
for sg in (0.0, 0.1, 0.2):
    n = rng.normal(0, sg, (300, len(pose))) if sg > 0 else np.zeros((1, len(pose)))
    err = invert(pose.s.values[None, :] + n, pose.s0.values, pose.eta.values, pose.psi0.values, pose.psi_deg.values)
    sig = np.sqrt(pose.rms.values**2 + sg**2)
    inj[sg] = (binrms(err, pose.bin.values), binrms(cor(sig, pose.eta.values, pose.sens.values), pose.bin.values), binrms(lin(sig, pose.eta.values, pose.sens.values.clip(0.02)), pose.bin.values))
D = "/mnt/user-data/uploads/DATA_FUSION_20261206/"; p = pd.read_csv(D + "rf_probes_r5.csv", low_memory=False); p = p[(p.txn_ok == 1) & (p.probe != "POLL")]
pw = p.groupby(["new_name", "rf_dir", "txn", "route"]).fp_dbm.mean().unstack("route").dropna().reset_index(); pw["s1"] = np.tanh((pw.A - pw.B)*np.log(10)/20)
t = pw.merge(pose[["new_name", "rf_dir", "s0", "eta", "psi0", "psi_deg", "bin", "rms", "sd_s", "sens"]], on=["new_name", "rf_dir"])
t["err"] = invert(t.s1.values, t.s0.values, t.eta.values, t.psi0.values, t.psi_deg.values); sigt = np.sqrt(t.rms**2 + t.sd_s**2).values
real = (binrms(t.err.values, t.bin.values), binrms(cor(sigt, t.eta.values, t.sens.values), t.bin.values), binrms(lin(sigt, t.eta.values, t.sens.values.clip(0.02)), t.bin.values))
tab = pd.DataFrame({"sens": xc.round(2).values, "meas_0": inj[0.0][0], "corr_0": inj[0.0][1], "meas_0.1": inj[0.1][0], "corr_0.1": inj[0.1][1], "meas_0.2": inj[0.2][0], "corr_0.2": inj[0.2][1], "real": real[0], "corr_real": real[1], "lin_real": real[2]})
print(tab.round(1).to_string(index=False))
for nm, (m, c, l) in {"inj0": inj[0.0], "inj0.1": inj[0.1], "inj0.2": inj[0.2], "real": real}.items(): print(f"{nm}: corrected/measured ratio per bin {np.round(c/m, 2)}; rms log-ratio corrected {np.sqrt(np.mean(np.log(c/m)**2)):.2f} vs linear {np.sqrt(np.mean(np.log(l/m)**2)):.2f}")
BL = {0.05: "#9ecae1", 0.0: "#9ecae1", 0.1: "#4292c6", 0.2: "#08519c"}; GREEN = "#009E73"
fig, (a, b, c) = plt.subplots(1, 3, figsize=(7.2, 2.9), sharey=True)
for sg in (0.05, 0.1, 0.2):
    a.plot(snA, lin(sg, eta0, snA), color=BL[sg], ls=":", lw=0.8); a.plot(snA, cor(sg, eta0, snA), color=BL[sg], lw=1.2); a.plot(snA[::3], mc[sg][::3], "o", ms=2.6, color=BL[sg], mec="k", mew=0.3)
    a.text(1.0, cor(sg, eta0, 1.0) + 1.0, rf"$\sigma_s={sg:g}$", color=BL[sg], ha="right", va="bottom")
a.plot([], [], "o", ms=2.6, color="0.5", mec="k", mew=0.3, label="Monte Carlo"); a.plot([], [], color="0.3", lw=1.2, label="corrected"); a.plot([], [], color="0.3", ls=":", lw=0.8, label="linear (5)")
a.legend(loc="upper right", handlelength=1.8, labelspacing=0.2); a.set_title("Ideal model"); a.set_ylabel("RMS heading error (deg)")
for sg in (0.0, 0.1, 0.2):
    b.plot(xc, inj[sg][1], color=BL[sg], lw=1.2); b.plot(xc, inj[sg][0], "o", ms=3, color=BL[sg], mec="k", mew=0.3)
b.plot([], [], "o", ms=3, color="0.5", mec="k", mew=0.3, label=r"measured, injected $\sigma_n$=0, 0.1, 0.2"); b.plot([], [], color="0.3", lw=1.2, label="corrected")
b.legend(loc="upper right", handlelength=1.8, labelspacing=0.2); b.set_title("Measured + injected noise")
c.plot(xc, real[2], color=GREEN, ls=":", lw=0.8, label="linear (5)"); c.plot(xc, real[1], color=GREEN, lw=1.2, label="corrected"); c.plot(xc, real[0], "o", ms=3, color=GREEN, mec="k", mew=0.3, label="single transactions")
c.legend(loc="upper right", handlelength=1.8, labelspacing=0.2); c.set_title("Real packets")
for ax, L in zip((a, b, c), "abc"):
    ax.set_xlim(0, 1.04); ax.set_ylim(0, 32); ax.set_xlabel(r"Sensitivity $|\sin 2\Delta|$"); ax.grid(True, color="0.88", lw=0.4); panel_letter(ax, L, dx=-0.08, dy=1.05)
fig.tight_layout(w_pad=0.8)
fig.savefig("Fig_heading_error_corrected_prediction.png"); print(render_check(fig, final_width_in=7.2, min_pt=7)); plt.close(fig)

