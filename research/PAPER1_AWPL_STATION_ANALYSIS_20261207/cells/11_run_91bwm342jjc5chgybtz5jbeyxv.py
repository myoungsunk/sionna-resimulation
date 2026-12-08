# cell 11 | run run_91bwm342jjc5chgybtz5jbeyxv | status succeeded | admitted 2026-12-07T07:57:25.103Z
# 시뮬레이션을 좌우 거울상으로 두고 측정과 겹친 그림을 같은 경로로 다시 저장
# group: 수식 검증 1차 (harmonic, pose 통계)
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
    "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "legend.fontsize": 7, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.linewidth": 0.6, "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "grid.color": "0.85", "grid.linewidth": 0.4, "savefig.dpi": 600, "axes.spines.top": True, "axes.spines.right": True})
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
METRIC, SID_NADIR = 'fp', 'x5.359_y+1.6cm'
GREEN, BLUE, ORANGE = "#009E73", "#0072B2", "#D55E00"
fz = pd.read_csv(U + 'yaw_curves_fused.csv'); T = pd.read_csv('Fig03_meas_station_fits.csv')
def s_of(d): r = 10 ** (np.asarray(d, float) / 10); return (r - 1) / (r + 1)
def fit3(psi_deg, s):
    p = np.radians(psi_deg); A = np.c_[np.ones_like(p), np.cos(2 * p), np.sin(2 * p)]; c, *_ = np.linalg.lstsq(A, s, rcond=None)
    return 0.5 * np.degrees(np.arctan2(c[2], c[1]))
w90 = lambda v: (np.asarray(v) + 90) % 180 - 90
ga = fz[(fz.metric == METRIC) & (fz.station_id == SID_NADIR) & (fz.flag_D == 'FIT')].sort_values('grid_deg')
# simulation, co-polarized anchor column, mirrored left-right (psi -> -psi) to the measurement's handedness
d = np.load('/home/claude/fig3/obs.npz'); sx, syaw = d['x'], -d['yaw']; sxs = np.unique(sx); soff = sxs - 10.0
sim = lambda arr: np.array([w90(fit3(syaw[np.isclose(sx, xi)], arr[np.isclose(sx, xi)])) for xi in sxs])
sh_dir, sh_cor = sim(d['H_LoS_tx1_s']), sim(d['H_full_tx1_s'])
mn = np.isclose(sx, 10.2); on = np.argsort(syaw[mn] % 360); sim_psi = np.r_[(syaw[mn] % 360)[on], 360.]; sim_s = d['H_LoS_tx1_s'][mn][on]; sim_s = np.r_[sim_s, sim_s[0]]

fig, (a, b) = plt.subplots(2, 1, figsize=(3.5, 3.95), gridspec_kw=dict(height_ratios=[1.0, 0.9], hspace=0.62))
pp = np.linspace(0, 360, 721)
a.plot(pp, np.cos(2 * np.radians(pp)), "-", color="k", lw=0.9, label=r"$\cos 2\psi$", zorder=1)
a.plot(sim_psi, sim_s, "o", ms=3.4, mfc="w", mec=BLUE, mew=0.8, label="RT, direct path", zorder=2, clip_on=False)
a.plot(np.r_[ga.grid_deg.values, 360], np.r_[s_of(ga.D.values), s_of(ga.D.values[:1])], "D", ms=2.8, mfc=GREEN, mec=GREEN, mew=0.5, label="Measured", zorder=3, clip_on=False)
a.axhline(0, color="0.5", lw=0.4, ls=":")
a.set(xlim=(0, 360), ylim=(-1.08, 1.08), xticks=range(0, 361, 90), yticks=[-1, -0.5, 0, 0.5, 1], xlabel=r"Robot heading $\psi$ (deg)", ylabel=r"Normalized power difference $s$")
a.grid(True); a.text(0.0, 1.03, "(a)", transform=a.transAxes, va="bottom", ha="left")
a.legend(loc="lower center", bbox_to_anchor=(0.56, 1.0), ncol=3, frameon=False, handlelength=1.4, columnspacing=0.8, handletextpad=0.4, borderaxespad=0.1)
b.plot([-9.2, 9.2], [0, 0], "-", color="0.45", lw=0.9, label="Ludwig-3 elements")
b.plot(soff, sh_dir, "o-", ms=3.0, mfc="w", mec=BLUE, mew=0.8, color=BLUE, lw=0.7, label="RT, direct path")
b.plot(soff, sh_cor, "s", ms=2.0, mfc=ORANGE, mec=ORANGE, mew=0.5, label="RT, corridor")
b.plot(T.off, T.psi0, "D", ms=3.0, mfc=GREEN, mec=GREEN, mew=0.5, label="Measured", zorder=5)
b.set(xlim=(-9.2, 9.2), ylim=(-50, 40), xticks=range(-8, 9, 4), yticks=range(-45, 31, 15), xlabel="Horizontal offset from nadir (m)", ylabel=r"Angular shift $\psi_0$ (deg)")
b.grid(True); b.text(0.0, 1.03, "(b)", transform=b.transAxes, va="bottom", ha="left")
b.legend(loc="lower center", bbox_to_anchor=(0.56, 1.0), ncol=2, frameon=False, handlelength=1.8, columnspacing=1.0, handletextpad=0.4, labelspacing=0.2, borderaxespad=0.1)
# Methods:
# 1. Measured input: fused per-station yaw curves (yaw_curves_fused.csv, default end-wall grouping, 4 cm, chip fp metric); only 10-degree grid values flagged FIT are used.
# 2. Port A is the port co-polarized with the anchor (both +45 degrees, toward +y from +x at zero heading) and B the -45 degree port, as stated by the user; s = (PA-PB)/(PA+PB) from the fused A-B difference in dB.
# 3. The nadir is station P012 (x5.359_y+1.6cm), as stated by the user; panel (a) shows that station and offsets in panel (b) are x minus its x.
# 4. Per station with at least 27 FIT grid angles, s is fitted by least squares to s0 + eta*cos 2(psi-psi0); panel (b) plots psi0, whose predicted value gamma - beta_b is 0.
# 5. Simulation: ray-traced BLOCK_C centreline sweep with the anchor column co-polarized with tag port 0, direct-path and full corridor channels, same first-path chain and same fit; offsets are x minus the anchor x of 10 m; panel (a) uses the station 0.2 m from the nadir.
# 6. The simulation is mirrored left-right (heading sign reversed) to the measurement's handedness, as decided by the user; this was not checked against the simulation's code.
# 7. The black curve in panel (a) is the ideal response cos 2 psi; the grey line in panel (b) is the position-independent response of ideal Ludwig-3 elements.
fig.savefig("Fig03_meas_response.png", bbox_inches="tight", pad_inches=0.02)
found = render_check(fig, final_width_in=3.5, min_pt=7); print({k: v for k, v in found.items() if v} or "nothing found")
plt.close(fig)
mi = np.interp(T.off, soff, sh_dir); dd = np.abs(T.psi0 - mi)
print("corr %.2f | median |meas - RT direct| all %.1f deg, |off|<=1.5 m %.1f deg" % (np.corrcoef(T.psi0, mi)[0, 1], np.median(dd), np.median(dd[T.off.abs() <= 1.5])))

