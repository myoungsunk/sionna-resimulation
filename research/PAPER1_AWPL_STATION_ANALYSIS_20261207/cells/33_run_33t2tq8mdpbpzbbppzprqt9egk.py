# cell 33 | run run_33t2tq8mdpbpzbbppzprqt9egk | status succeeded | admitted 2026-12-07T10:11:59.300Z
# station sweep으로 II장 수식을 검증하는 6-panel 그림
# group: II장 수식 검증 6-panel 그림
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
# 1. First-path powers of ports A and B were averaged over the probes of each transaction (R5 station sweeps, transactions flagged OK), giving D = A - B in dB and s = tanh(D ln10 / 20).
# 2. Each pose (station attempt x heading, at least 15 transactions) is summarised by the mean and standard deviation of s and the standard deviation of D; headings are the recorded yaw angles.
# 3. Per station attempt, s0 + eta cos 2(psi - psi0) was fitted by linear least squares to the pose means; harmonic amplitudes come from separate least-squares fits of each order.
# 4. The noise-transfer curve is (ln10/20)(1 - s^2) sigma_D with the median sigma_D of all poses.
# 5. Heading was recovered from each pose-mean s by inverting the fitted model, taking the branch nearest the recorded heading; the prediction is 0.674 x (station fit residual) / (2 eta |sin 2 Delta|), the median absolute error of a Gaussian.
# 6. Panels (b) and (e) use stations within 1.5 m of the point below the anchor.
wd = os.environ.get("CS_WORKDIR", ".") + "/.cache"; pose = pd.read_csv(wd + "/eqcheck_pose.csv"); fits = pd.read_csv(wd + "/eqcheck_fits.csv")
GREEN, BLUE, ORANGE, GREY = "#009E73", "#0072B2", "#D55E00", "0.55"
fig, axs = plt.subplots(2, 3, figsize=(7.2, 4.5)); (a, b, c), (d, e, f) = axs
# (a) response at the nadir station
g = pose[pose.new_name == "R5/campaign_p012/P001"].sort_values("psi_deg"); ft = fits[fits.new_name == "R5/campaign_p012/P001"].iloc[0]
pp = np.linspace(0, 360, 721)
a.plot(pp, np.cos(2*np.deg2rad(pp)), color=GREY, ls=":", lw=0.9, label=r"ideal $\cos 2\psi$")
a.plot(pp, ft.s0 + ft.eta*np.cos(2*np.deg2rad(pp - ft.psi0)), color="k", lw=1.0, label="fit of (4)")
a.errorbar(g.psi_deg, g.s, yerr=g.sd_s, fmt="o", ms=2.8, color=GREEN, elinewidth=0.6, capsize=0, label=r"measured $\pm\sigma_s$")
a.set_xlim(-8, 368); a.set_xticks([0, 90, 180, 270, 360]); a.set_ylim(-1.15, 1.75); a.set_yticks([-1, 0, 1])
a.set_xlabel(r"Heading $\psi$ (deg)"); a.set_ylabel(r"$s$"); a.set_title(r"$s$ follows a $2\psi$ cosine")
a.legend(loc="upper center", ncol=1, handlelength=1.6, labelspacing=0.2, borderaxespad=0.2)
# (b) harmonic amplitudes, stations within 1.5 m
nr = fits[fits.dx.abs() < 1.5]; ks = np.arange(1, 7); H = nr[[f"a{k}" for k in ks]].values
b.bar(ks, np.median(H, 0), width=0.62, color=[GREEN if k == 2 else "0.8" for k in ks], zorder=2)
rng = np.random.default_rng(0)
for i, k in enumerate(ks): b.plot(k + rng.uniform(-0.18, 0.18, len(H)), H[:, i], "o", ms=1.8, color="k", alpha=0.55, zorder=3)
b.set_xticks(ks); b.set_xticklabels([f"{k}$\\psi$" for k in ks]); b.set_ylim(0, 1.15); b.set_xlabel("Harmonic of heading"); b.set_ylabel(r"Amplitude in $s$")
b.set_title(r"Only the $2\psi$ term is large")
# (c) eta and s0 versus position
c.axhline(1, color=GREY, ls=":", lw=0.8); c.axhline(0, color=GREY, ls=":", lw=0.8)
c.plot(fits.dx, fits.eta, "o-", ms=3, lw=0.8, color=GREEN); c.plot(fits.dx, fits.s0, "s-", ms=2.6, lw=0.8, color=ORANGE, mfc="white")
c.text(-3.3, 1.12, r"$\eta$", color=GREEN, ha="left"); c.text(-3.3, 0.13, r"$s_0$", color=ORANGE, ha="left")
c.set_xlim(-3.6, 3.4); c.set_ylim(-0.4, 1.3); c.set_xlabel("Offset from below anchor (m)"); c.set_ylabel("Fitted parameter")
c.set_title(r"$s_0$ stays near 0; $\eta$ varies")
# (d) noise transfer
sdD = pose.sd_D.median(); ss = np.linspace(-1, 1, 201)
d.plot(pose.s, pose.sd_s, "o", ms=1.6, color=GREEN, alpha=0.35, mew=0)
d.plot(ss, np.log(10)/20*(1 - ss**2)*sdD, color="k", lw=1.1)
d.text(0, 0.165, r"$\frac{\ln 10}{20}(1-s^2)\,\sigma_D$" + "\n" + rf"$\sigma_D={sdD:.2f}$ dB", ha="center", va="bottom")
d.set_xlim(-1.05, 1.05); d.set_ylim(0, 0.42); d.set_xlabel(r"Pose mean $s$"); d.set_ylabel(r"Per-transaction $\sigma_s$")
d.set_title(r"Power noise sets $\sigma_s$")
# (e) heading error versus sensitivity
nrp = pose[pose.dx.abs() < 1.5].copy(); edges = np.linspace(0, 1, 9); nrp["bin"] = pd.cut(nrp.sens, edges, include_lowest=True)
bm = nrp.groupby("bin", observed=True).agg(x=("sens", "median"), y=("err", lambda v: v.abs().median()))
xs = np.linspace(0.12, 1, 200); k0 = 0.674*np.rad2deg((nrp.rms/(2*nrp.eta)).median())
e.plot(nrp.sens, nrp.err.abs(), "o", ms=1.5, color=GREEN, alpha=0.25, mew=0)
e.plot(xs, k0/xs, color="k", lw=1.0); e.plot(bm.x, bm.y, "o-", ms=3.6, lw=0.9, color=GREEN, mec="k", mew=0.4)
e.text(0.30, 23.5, "linear\nprediction (5)", ha="left", va="center"); e.text(0.60, 1.2, "binned median", color=GREEN, ha="left", va="bottom")
e.set_xlim(0, 1.03); e.set_ylim(0, 30); e.set_xlabel(r"Sensitivity $|\sin 2\Delta|$"); e.set_ylabel("|Heading error| (deg)")
e.set_title("Error matches (5) at high sensitivity")
# (f) psi0 versus position
f.axhline(0, color="k", lw=0.9); f.plot(fits.dx, fits.psi0, "o", ms=3.2, color=GREEN)
f.text(3.3, 2.5, "normal-incidence value", ha="right", va="bottom")
f.set_xlim(-3.6, 3.4); f.set_ylim(-32, 32); f.set_xlabel("Offset from below anchor (m)"); f.set_ylabel(r"Fitted $\psi_0$ (deg)")
f.set_title(r"$\psi_0$ shifts with position")
for ax, L in zip(axs.ravel(), "abcdef"):
    ax.grid(True, color="0.88", lw=0.4); ax.set_axisbelow(True); panel_letter(ax, L, dx=-0.22, dy=1.04)
fig.tight_layout(w_pad=1.0, h_pad=1.0)
fig.savefig("Fig_eq_verification_station_sweep.png")
print(render_check(fig, final_width_in=7.2, min_pt=7)); print("k0 (deg at sens=1):", round(k0, 2), " bins:", bm.round(2).to_dict("list"))
plt.close(fig)

