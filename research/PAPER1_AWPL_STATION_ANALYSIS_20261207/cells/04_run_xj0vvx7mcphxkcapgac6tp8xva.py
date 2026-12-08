# cell 04 | run run_xj0vvx7mcphxkcapgac6tp8xva | status succeeded | admitted 2026-12-07T06:33:42.185Z
# 패널 (b)에 시뮬레이션의 ψ0 이동(direct path, corridor)을 추가해 같은 경로로 다시 저장
# group: Fig. 3 측정 응답: station별 3-parameter fit, simulation 이동 겹치기
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import glob as _glob, os, pathlib, hashlib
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
print("figure id:", hashlib.sha256(b"results/Fig03_meas_response.png").hexdigest()[:8])
apply_figure_style(frame="boxed", sizes=(8, 8, 7))
mpl.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "legend.fontsize": 7, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.linewidth": 0.6, "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "grid.color": "0.85", "grid.linewidth": 0.4, "savefig.dpi": 600, "axes.spines.top": True, "axes.spines.right": True})
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
METRIC, MIN_N, X_NADIR_EST = 'fp', 27, 5.4
GREEN, BLUE, ORANGE = "#009E73", "#0072B2", "#D55E00"
fz = pd.read_csv(U + 'yaw_curves_fused.csv'); xmap = pd.read_csv(U + 'power_extremes.csv').query("metric=='fp'").set_index('station_id').x0_m
def s_of(d): r = 10 ** (np.asarray(d, float) / 10); return (r - 1) / (r + 1)
def fit3(psi_deg, s):
    p = np.radians(psi_deg); A = np.c_[np.ones_like(p), np.cos(2 * p), np.sin(2 * p)]; c, *_ = np.linalg.lstsq(A, s, rcond=None)
    return c[0], np.hypot(c[1], c[2]), 0.5 * np.degrees(np.arctan2(c[2], c[1])), (s - A @ c).std()
rec = []
for sid, g in fz[fz.metric == METRIC].groupby('station_id'):
    g = g[(g.flag_D == 'FIT') & g.D.notna()]
    if len(g) >= MIN_N: rec.append((sid, xmap[sid], len(g), *fit3(g.grid_deg.values, s_of(g.D.values))))
T = pd.DataFrame(rec, columns=['station_id', 'x', 'n', 's0', 'eta', 'psi0', 'rms']).sort_values('x').reset_index(drop=True)
T['off'] = T.x - X_NADIR_EST; psi0_ref = T[T.off.abs() < 0.35].psi0.mean(); T['shift'] = (T.psi0 - psi0_ref + 90) % 180 - 90
sid_a = T.loc[T.off.abs().idxmin(), 'station_id']; ga = fz[(fz.metric == METRIC) & (fz.station_id == sid_a) & (fz.flag_D == 'FIT')].sort_values('grid_deg')
s0, eta, p0, rms = fit3(ga.grid_deg.values, s_of(ga.D.values))
# simulation (BLOCK_C centreline sweep, same chain as the simulation figure): shift relative to its nadir value of 90 deg
d = np.load('/home/claude/fig3/obs.npz'); sx, syaw = d['x'], d['yaw']; sxs = np.unique(sx); soff = sxs - 10.0
sim = lambda arr: np.array([(fit3(syaw[np.isclose(sx, xi)], arr[np.isclose(sx, xi)])[2]) % 180 - 90 for xi in sxs])
sh_dir, sh_cor = sim(d['H_LoS_tx0_s']), sim(d['H_full_tx0_s'])

fig, (a, b) = plt.subplots(2, 1, figsize=(3.5, 3.7), gridspec_kw=dict(height_ratios=[1.0, 0.9], hspace=0.42))
pp = np.linspace(0, 360, 721)
a.plot(pp, s0 + eta * np.cos(2 * np.radians(pp - p0)), "-", color="k", lw=0.9, label="Eq. (4)", zorder=1)
a.plot(np.r_[ga.grid_deg.values, 360], np.r_[s_of(ga.D.values), s_of(ga.D.values[:1])], "D", ms=3.0, mfc=GREEN, mec=GREEN, mew=0.5, label="Measured", zorder=3, clip_on=False)
a.axhline(0, color="0.5", lw=0.4, ls=":")
a.set(xlim=(0, 360), ylim=(-1.08, 1.08), xticks=range(0, 361, 90), yticks=[-1, -0.5, 0, 0.5, 1], xlabel=r"Robot heading $\psi$ (deg)", ylabel=r"Normalized power difference $s$")
a.grid(True); a.text(0.0, 1.03, "(a)", transform=a.transAxes, va="bottom", ha="left")
a.legend(loc="lower center", bbox_to_anchor=(0.56, 1.0), ncol=2, frameon=False, handlelength=1.6, columnspacing=1.0, handletextpad=0.4, borderaxespad=0.1)
b.plot([-9.2, 9.2], [0, 0], "-", color="0.45", lw=0.9, label="Ludwig-3 elements")
b.plot(soff, sh_dir, "o-", ms=3.0, mfc="w", mec=BLUE, mew=0.8, color=BLUE, lw=0.7, label="RT, direct path")
b.plot(soff, sh_cor, "s", ms=2.0, mfc=ORANGE, mec=ORANGE, mew=0.5, label="RT, corridor")
b.plot(T.off, T['shift'], "D", ms=3.0, mfc=GREEN, mec=GREEN, mew=0.5, label="Measured", zorder=5)
b.set(xlim=(-9.2, 9.2), ylim=(-50, 40), xticks=range(-8, 9, 4), yticks=range(-45, 31, 15), xlabel="Horizontal offset from nadir (m)", ylabel=r"Shift $\psi_0-\psi_0(0)$ (deg)")
b.grid(True); b.text(0.0, 1.03, "(b)", transform=b.transAxes, va="bottom", ha="left")
b.legend(loc="upper center", ncol=2, frameon=False, handlelength=1.8, columnspacing=1.0, handletextpad=0.4)
# Methods:
# 1. Measured input: fused per-station yaw curves (yaw_curves_fused.csv, default end-wall grouping, 4 cm, chip fp metric); only 10-degree grid values flagged FIT are used.
# 2. The fused A-B power difference in dB is converted to s = (PA-PB)/(PA+PB) in linear power.
# 3. Per station with at least 27 FIT grid angles, s is fitted by least squares to s0 + eta*cos 2(psi-psi0) (Eq. 4).
# 4. The measured nadir is not in the records; it is estimated at x = 5.4 m from the centre of the received-power peak, and panel (a) shows the station closest to it.
# 5. Panel (b), measured: each station's fitted psi0 minus the mean psi0 of the stations within 0.35 m of the estimated nadir, against x minus 5.4 m.
# 6. Panel (b), simulation: the same fit on the ray-traced BLOCK_C centreline sweep (direct-path and full corridor channels), psi0 minus its nadir value of 90 degrees, against x minus the anchor x of 10 m.
# 7. Simulated and measured offsets are overlaid with their x axes in the same direction as recorded; that the two directions agree was not verified.
# 8. The grey line is the position-independent response of ideal Ludwig-3 elements.
fig.savefig("Fig03_meas_response.png", bbox_inches="tight", pad_inches=0.02)
found = render_check(fig, final_width_in=3.5, min_pt=7); print({k: v for k, v in found.items() if v} or "nothing found")
plt.close(fig)
# comparison inside the measured span
m = (soff >= T.off.min() - 0.01) & (soff <= T.off.max() + 0.01)
print("sim direct, within measured span (%.1f..%.1f m): %.1f .. %.1f deg" % (T.off.min(), T.off.max(), sh_dir[m].min(), sh_dir[m].max()))
print("sim corridor, same span: %.1f .. %.1f deg" % (sh_cor[m].min(), sh_cor[m].max()))
print("measured: %.1f .. %.1f deg" % (T['shift'].min(), T['shift'].max()))
mi = np.interp(T.off, soff, sh_dir)
print("corr(measured, sim direct) as recorded: %.2f ; with measured x mirrored: %.2f" % (np.corrcoef(T['shift'], mi)[0, 1], np.corrcoef(T['shift'], np.interp(-T.off, soff, sh_dir))[0, 1]))
print("median |measured - sim direct|: %.1f deg; for |offset|<=1.5 m: %.1f deg; for offset<-1.5 m: %.1f deg" % (np.median(abs(T['shift'] - mi)), np.median(abs(T['shift'] - mi)[T.off.abs() <= 1.5]), np.median(abs(T['shift'] - mi)[T.off < -1.5])))

