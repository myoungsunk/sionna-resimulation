# cell 08 | run run_5fthmex2xgkjb2k15b3hx2211n | status succeeded | admitted 2026-12-07T06:41:45.036Z
# nadir를 P012로, 포트 A를 anchor와 같은 편파로 두고 측정과 시뮬레이션(같은 편파 조합)을 한 그림에 다시 작성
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
apply_figure_style(frame="boxed", sizes=(8, 8, 7))
mpl.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "legend.fontsize": 7, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.linewidth": 0.6, "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "grid.color": "0.85", "grid.linewidth": 0.4, "savefig.dpi": 600, "axes.spines.top": True, "axes.spines.right": True})
U = '/mnt/user-data/uploads/DATA_FUSION_20261206/'
METRIC, MIN_N, SID_NADIR = 'fp', 27, 'x5.359_y+1.6cm'       # P012 = nadir (stated by the user)
GREEN, BLUE, ORANGE = "#009E73", "#0072B2", "#D55E00"
fz = pd.read_csv(U + 'yaw_curves_fused.csv'); xmap = pd.read_csv(U + 'power_extremes.csv').query("metric=='fp'").set_index('station_id').x0_m
X_NADIR = float(xmap[SID_NADIR])
def s_of(d): r = 10 ** (np.asarray(d, float) / 10); return (r - 1) / (r + 1)
def fit3(psi_deg, s):
    p = np.radians(psi_deg); A = np.c_[np.ones_like(p), np.cos(2 * p), np.sin(2 * p)]; c, *_ = np.linalg.lstsq(A, s, rcond=None)
    return c[0], np.hypot(c[1], c[2]), 0.5 * np.degrees(np.arctan2(c[2], c[1])), (s - A @ c).std()
w90 = lambda v: (np.asarray(v) + 90) % 180 - 90
rec = []
for sid, g in fz[fz.metric == METRIC].groupby('station_id'):
    g = g[(g.flag_D == 'FIT') & g.D.notna()]
    if len(g) >= MIN_N: rec.append((sid, xmap[sid], len(g), *fit3(g.grid_deg.values, s_of(g.D.values))))
T = pd.DataFrame(rec, columns=['station_id', 'x', 'n', 's0', 'eta', 'psi0', 'rms']).sort_values('x').reset_index(drop=True)
T['off'] = T.x - X_NADIR; T['psi0'] = w90(T.psi0)          # predicted psi0 = gamma - beta_b = 0 (anchor and port A both +45 deg)
ga = fz[(fz.metric == METRIC) & (fz.station_id == SID_NADIR) & (fz.flag_D == 'FIT')].sort_values('grid_deg')
s0, eta, p0, rms = fit3(ga.grid_deg.values, s_of(ga.D.values))
# simulation with the co-polarized anchor column (tx index 1: psi0 = 0 at the nadir, as in the measurement)
d = np.load('/home/claude/fig3/obs.npz'); sx, syaw = d['x'], d['yaw']; sxs = np.unique(sx); soff = sxs - 10.0
sim = lambda arr: np.array([w90(fit3(syaw[np.isclose(sx, xi)], arr[np.isclose(sx, xi)])[2]) for xi in sxs])
sh_dir, sh_cor = sim(d['H_LoS_tx1_s']), sim(d['H_full_tx1_s'])
mn = np.isclose(sx, 10.2); on = np.argsort(syaw[mn] % 360); sim_psi = np.r_[(syaw[mn] % 360)[on], 360.]; sim_s = d['H_LoS_tx1_s'][mn][on]; sim_s = np.r_[sim_s, sim_s[0]]
ss0, seta, sp0, srms = fit3(syaw[mn], d['H_LoS_tx1_s'][mn])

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
# 2. Port A is the port co-polarized with the anchor (both +45 degrees) and B the -45 degree port, as stated by the user; s = (PA-PB)/(PA+PB) from the fused A-B difference in dB.
# 3. The nadir is station P012 (x5.359_y+1.6cm), as stated by the user; panel (a) shows that station and offsets in panel (b) are x minus its x.
# 4. Per station with at least 27 FIT grid angles, s is fitted by least squares to s0 + eta*cos 2(psi-psi0); panel (b) plots psi0 itself, whose predicted value gamma - beta_b is 0.
# 5. Simulation: ray-traced BLOCK_C centreline sweep with the anchor column co-polarized with tag port 0, direct-path and full corridor channels, same first-path chain and same fit; offsets are x minus the anchor x of 10 m; panel (a) uses the station 0.2 m from the nadir.
# 6. The black curve in panel (a) is the ideal response cos 2 psi; the grey line in panel (b) is the position-independent response of ideal Ludwig-3 elements.
# 7. Simulated and measured x and heading directions are overlaid as recorded; their agreement was not verified independently.
fig.savefig("Fig03_meas_response.png", bbox_inches="tight", pad_inches=0.02)
found = render_check(fig, final_width_in=3.5, min_pt=7); print({k: v for k, v in found.items() if v} or "nothing found")
plt.close(fig)
T.round(4).to_csv("Fig03_meas_station_fits.csv", index=False)
print("nadir x (P012): %.3f m" % X_NADIR)
print("measured, nadir station: s0=%.3f eta=%.3f psi0=%.1f rms=%.3f" % (s0, eta, w90(p0), rms))
print("RT direct, 0.2 m from nadir: s0=%.3f eta=%.3f psi0=%.1f rms=%.3f" % (ss0, seta, w90(sp0), srms))
near = T[T.off.abs() < 0.35]; print("measured psi0 within 0.35 m of nadir:", near.psi0.round(1).tolist())
mi = np.interp(T.off, soff, sh_dir); mm = np.interp(-T.off, soff, sh_dir)
print("corr(measured psi0, RT direct) as recorded: %.2f ; with x mirrored: %.2f" % (np.corrcoef(T.psi0, mi)[0, 1], np.corrcoef(T.psi0, mm)[0, 1]))
c = T.off.abs() <= 1.5
print("median |meas - RT| as recorded: all %.1f, |off|<=1.5 m %.1f ; x mirrored: all %.1f, |off|<=1.5 m %.1f" % (np.median(abs(T.psi0 - mi)), np.median(abs(T.psi0 - mi)[c]), np.median(abs(T.psi0 - mm)), np.median(abs(T.psi0 - mm)[c])))
print("RT direct psi0 within measured span: %.1f .. %.1f ; measured: %.1f .. %.1f" % (sh_dir[(soff >= T.off.min()) & (soff <= T.off.max())].min(), sh_dir[(soff >= T.off.min()) & (soff <= T.off.max())].max(), T.psi0.min(), T.psi0.max()))
rmsd = lambda u, v: float(np.sqrt(np.mean((u - v) ** 2)))
ms_ = s_of(ga.D.values); print("panel (a): rms(measured - cos2psi)=%.3f ; rms(RT - cos2psi)=%.3f ; rms(measured - RT)=%.3f" % (rmsd(ms_, np.cos(2 * np.radians(ga.grid_deg.values))), rmsd(sim_s[:-1], np.cos(2 * np.radians(sim_psi[:-1]))), rmsd(ms_, np.interp(ga.grid_deg.values, sim_psi, sim_s))))

