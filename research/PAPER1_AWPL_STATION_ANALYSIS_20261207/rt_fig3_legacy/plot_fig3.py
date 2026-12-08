"""Fig. 3 (RT-based): dual-LP response from the BLOCK_C centerline sweep.
Input: obs.npz produced by analyze.py (project first-path chain on H_LoS / H_full, tx column 0).
"""
import numpy as np, matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

mpl.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "axes.linewidth": 0.6,
    "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "grid.color": "0.85", "grid.linewidth": 0.4, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 600,
})
BLUE, ORANGE = "#0072B2", "#D55E00"
AX, DZ = 10.0, 2.65 - 0.45          # anchor x, anchor-tag height difference (m)
X_NADIR = 10.2                      # station closest to the nadir (theta = 5.2 deg)
GAMMA, BETA_B = np.radians(135.0), np.radians(45.0)   # conventions reproducing psi0 = 90 deg at the nadir

d = np.load("obs.npz"); x, yaw = d["x"], d["yaw"]
s_dir, s_cor = d["H_LoS_tx0_s"], d["H_full_tx0_s"]

def fit(psi_deg, s):
    p = np.radians(psi_deg); A = np.c_[np.ones_like(p), np.cos(2 * p), np.sin(2 * p)]
    c, *_ = np.linalg.lstsq(A, s, rcond=None)
    return c[0], np.hypot(c[1], c[2]), 0.5 * np.degrees(np.arctan2(c[2], c[1]))

fig, (a, b) = plt.subplots(2, 1, figsize=(3.5, 3.7), gridspec_kw=dict(height_ratios=[1.0, 0.9], hspace=0.42))

# (a) response at the near-nadir station
m = np.isclose(x, X_NADIR); o = np.argsort(yaw[m])
psi = np.r_[yaw[m][o] % 360, 360.0]; k = np.argsort(psi[:-1])
wrap = lambda v: np.r_[v[m][o][k], v[m][o][k][0]]
psi = np.r_[np.sort(psi[:-1]), 360.0]
s0, eta, p0 = fit(yaw[m], s_dir[m])
pp = np.linspace(0, 360, 721)
a.plot(pp, s0 + eta * np.cos(2 * np.radians(pp - p0)), "-", color="k", lw=0.9, label="Eq. (4)", zorder=1)
a.plot(psi, wrap(s_dir), "o", ms=3.6, mfc="w", mec=BLUE, mew=0.9, label="RT, direct path", zorder=3)
a.plot(psi, wrap(s_cor), "s", ms=2.0, mfc=ORANGE, mec=ORANGE, mew=0.5, label="RT, corridor", zorder=4)
a.axhline(0, color="0.5", lw=0.4, ls=":")
a.set(xlim=(0, 360), ylim=(-1.08, 1.08), xticks=range(0, 361, 90), yticks=[-1, -0.5, 0, 0.5, 1],
      xlabel=r"Robot heading $\psi$ (deg)", ylabel=r"Normalized power difference $s$")
a.grid(True); a.text(0.0, 1.03, "(a)", transform=a.transAxes, va="bottom", ha="left")
a.legend(loc="lower center", bbox_to_anchor=(0.56, 1.0), ncol=3, frameon=False, handlelength=1.6, columnspacing=1.0, handletextpad=0.4, borderaxespad=0.1)

# (b) identified angular shift along the line beneath the anchor
xs = np.unique(x); off = xs - AX
dpsi = lambda arr: np.array([(fit(yaw[np.isclose(x, xi)], arr[np.isclose(x, xi)])[2] - 90 + 90) % 180 - 90 for xi in xs])
xx = np.linspace(off.min(), off.max(), 801); th = np.arctan2(np.abs(xx), DZ); phi = np.where(xx < 0, np.pi, 0.0)
dip = np.degrees(phi + np.arctan2(np.sin(GAMMA - phi), np.cos(th) ** 2 * np.cos(GAMMA - phi)) - BETA_B)
dip = (dip - 90 + 90) % 180 - 90
b.plot(xx, dip, "--", color="k", lw=0.9, label="Dipole elements, (6)")
b.plot(xx, 0 * xx, "-", color="0.45", lw=0.9, label="Ludwig-3 elements")
b.plot(off, dpsi(s_dir), "o-", ms=3.0, mfc="w", mec=BLUE, mew=0.8, color=BLUE, lw=0.7, label="RT, direct path")
b.plot(off, dpsi(s_cor), "s", ms=2.0, mfc=ORANGE, mec=ORANGE, mew=0.5, label="RT, corridor")
b.set(xlim=(-9.2, 9.2), ylim=(-50, 40), xticks=range(-8, 9, 4), yticks=range(-45, 31, 15),
      xlabel="Horizontal offset from nadir (m)", ylabel=r"Shift $\psi_0-\psi_0(0)$ (deg)")
b.grid(True); b.text(0.0, 1.03, "(b)", transform=b.transAxes, va="bottom", ha="left")
b.legend(loc="upper center", ncol=2, frameon=False, handlelength=1.8, columnspacing=1.0, handletextpad=0.4, borderpad=0.2)

fig.savefig("Fig03_rt_response.pdf", bbox_inches="tight", pad_inches=0.02)
fig.savefig("Fig03_rt_response.png", bbox_inches="tight", pad_inches=0.02)
print("nadir fit: s0=%.3f eta=%.3f psi0=%.1f" % (s0, eta, p0))
print("direct-path shift range: %.1f .. %.1f deg" % (dpsi(s_dir).min(), dpsi(s_dir).max()))
print("corridor shift range: %.1f .. %.1f deg" % (dpsi(s_cor).min(), dpsi(s_cor).max()))
print("max |s_cor - s_dir| at nadir station: %.3f" % np.abs(s_cor[m] - s_dir[m]).max())
