# cell 02 | run run_rkaqp33bxcqsshxrmvj55qc3y2 | status succeeded | admitted 2026-12-07T06:29:07.500Z
# 측정 station sweep으로 시뮬레이션 Fig. 3과 같은 형식의 2-패널 그림 작성 및 배치 점검
# group: Fig. 3 측정 응답: station별 3-parameter fit, simulation 이동 겹치기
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
from PIL import Image
apply_figure_style(frame="boxed", sizes=(8, 8, 7))
# same look as the simulation figure (plot_fig3.py)
mpl.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "legend.fontsize": 7, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.linewidth": 0.6, "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "grid.color": "0.85", "grid.linewidth": 0.4, "savefig.dpi": 600, "axes.spines.top": True, "axes.spines.right": True})

U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
METRIC, MIN_N = 'fp', 27
X_NADIR_EST = 5.4          # estimate: centre of the symmetric received-power peak (anchor x is not in the records)
GREEN = "#009E73"
fz = pd.read_csv(U + 'yaw_curves_fused.csv'); pe_ = pd.read_csv(U + 'power_extremes.csv')
xmap = pe_[pe_.metric == 'fp'].set_index('station_id').x0_m
def s_of(d): r = 10 ** (np.asarray(d, float) / 10); return (r - 1) / (r + 1)
def fit3(psi_deg, s):
    p = np.radians(psi_deg); A = np.c_[np.ones_like(p), np.cos(2 * p), np.sin(2 * p)]; c, *_ = np.linalg.lstsq(A, s, rcond=None)
    return c[0], np.hypot(c[1], c[2]), 0.5 * np.degrees(np.arctan2(c[2], c[1])), (s - A @ c).std()
rec = []
for sid, g in fz[fz.metric == METRIC].groupby('station_id'):
    g = g[(g.flag_D == 'FIT') & g.D.notna()]
    if len(g) >= MIN_N: rec.append((sid, xmap[sid], len(g), *fit3(g.grid_deg.values, s_of(g.D.values))))
T = pd.DataFrame(rec, columns=['station_id', 'x', 'n', 's0', 'eta', 'psi0', 'rms']).sort_values('x').reset_index(drop=True)
T['off'] = T.x - X_NADIR_EST
near = T[T.off.abs() < 0.35]; psi0_ref = near.psi0.mean()
T['shift'] = (T.psi0 - psi0_ref + 90) % 180 - 90
sid_a = T.loc[T.off.abs().idxmin(), 'station_id']; ga = fz[(fz.metric == METRIC) & (fz.station_id == sid_a) & (fz.flag_D == 'FIT')].sort_values('grid_deg')
s0, eta, p0, rms = fit3(ga.grid_deg.values, s_of(ga.D.values))

fig, (a, b) = plt.subplots(2, 1, figsize=(3.5, 3.7), gridspec_kw=dict(height_ratios=[1.0, 0.9], hspace=0.42))
pp = np.linspace(0, 360, 721)
a.plot(pp, s0 + eta * np.cos(2 * np.radians(pp - p0)), "-", color="k", lw=0.9, label="Eq. (4)", zorder=1)
a.plot(np.r_[ga.grid_deg.values, 360], np.r_[s_of(ga.D.values), s_of(ga.D.values[:1])], "D", ms=3.0, mfc=GREEN, mec=GREEN, mew=0.5, label="Measured", zorder=3, clip_on=False)
a.axhline(0, color="0.5", lw=0.4, ls=":")
a.set(xlim=(0, 360), ylim=(-1.08, 1.08), xticks=range(0, 361, 90), yticks=[-1, -0.5, 0, 0.5, 1], xlabel=r"Robot heading $\psi$ (deg)", ylabel=r"Normalized power difference $s$")
a.grid(True); a.text(0.0, 1.03, "(a)", transform=a.transAxes, va="bottom", ha="left")
a.legend(loc="lower center", bbox_to_anchor=(0.56, 1.0), ncol=2, frameon=False, handlelength=1.6, columnspacing=1.0, handletextpad=0.4, borderaxespad=0.1)
b.plot([-9.2, 9.2], [0, 0], "-", color="0.45", lw=0.9, label="Ludwig-3 elements")
b.plot(T.off, T['shift'], "D-", ms=3.0, mfc=GREEN, mec=GREEN, mew=0.5, color=GREEN, lw=0.7, label="Measured")
b.set(xlim=(-9.2, 9.2), ylim=(-50, 40), xticks=range(-8, 9, 4), yticks=range(-45, 31, 15), xlabel="Horizontal offset from nadir (m)", ylabel=r"Shift $\psi_0-\psi_0(0)$ (deg)")
b.grid(True); b.text(0.0, 1.03, "(b)", transform=b.transAxes, va="bottom", ha="left")
b.legend(loc="upper center", ncol=2, frameon=False, handlelength=1.8, columnspacing=1.0, handletextpad=0.4)

# Methods:
# 1. Input: fused per-station yaw curves (yaw_curves_fused.csv, default end-wall grouping, 4 cm, chip fp metric); only 10-degree grid values flagged FIT are used.
# 2. The fused A-B power difference in dB is converted to s = (PA-PB)/(PA+PB) in linear power.
# 3. Per station with at least 27 FIT grid angles, s is fitted by least squares to s0 + eta*cos 2(psi-psi0) (Eq. 4).
# 4. The nadir is not in the records; it is estimated at x = 5.4 m from the centre of the received-power peak, and panel (a) shows the station closest to it.
# 5. Panel (b) plots each station's fitted psi0 minus the mean psi0 of the stations within 0.35 m of the estimated nadir, against x minus 5.4 m.
# 6. Axes, limits and sizes are those of the simulation figure; the grey line is the position-independent response of ideal Ludwig-3 elements.
fig.savefig("Fig03_meas_response.png", bbox_inches="tight", pad_inches=0.02)
found = render_check(fig, final_width_in=3.5, min_pt=7); findings = {k: v for k, v in found.items() if v}
saved_dpi = round(Image.open("Fig03_meas_response.png").info.get("dpi", (0,))[0], 1) or 600
print("layout check:", round(Image.open("Fig03_meas_response.png").size[0] / saved_dpi, 2), "in wide;", findings if findings else "not checked" if () in found.values() else "nothing found")
plt.close(fig)
print("panel (a) station:", sid_a, "| fit s0=%.3f eta=%.3f psi0=%.1f rms=%.3f" % (s0, eta, p0, rms))
print("psi0 reference (mean of %d stations within 0.35 m): %.1f deg" % (len(near), psi0_ref))
print("stations plotted in (b):", len(T), "| offset range %.2f .. %.2f m | shift range %.1f .. %.1f deg" % (T.off.min(), T.off.max(), T['shift'].min(), T['shift'].max()))
print("eta range: %.2f .. %.2f" % (T.eta.min(), T.eta.max()))
print(T[['station_id', 'off', 'n', 'eta', 'shift', 'rms']].round(2).to_string(index=False))

