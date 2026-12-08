# 2026-12-08. Fig. 4 draft: simulated eta and psi0 against the distance from the point below the anchor.
# Input : derived/closed_vs_fit_vs_meas_by_distance.csv (in the session: $CS_WORKDIR/.cache/...)
# Output: figures/Fig04_sim_parameters_vs_distance.png
# In the session the sci-core-figure-style helper block was loaded first (apply_figure_style, panel_letter, render_check);
# the fallbacks below keep the script runnable without it.
import os
import numpy as np, pandas as pd, matplotlib as mpl, matplotlib.pyplot as plt
try:
    apply_figure_style
except NameError:
    apply_figure_style = lambda **k: None
    panel_letter = lambda ax, s, dx=-0.18, dy=1.02, **k: ax.text(dx, dy, s, transform=ax.transAxes, fontweight="bold", fontsize=9)
    render_check = lambda *a, **k: {}
apply_figure_style(frame="boxed", sizes=(8, 8, 7))
mpl.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
                     "mathtext.fontset": "stix", "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True, "savefig.dpi": 600})
# Methods:
# 1. Ray tracing of the measured corridor at the 26 station-sweep stations (about 36 headings each; TX0, receive ports exchanged), with the line-of-sight path alone and with all paths.
# 2. At each station, s(psi) is fitted by least squares with s0 + eta cos 2(psi - psi0); the panels show eta and psi0 against the signed horizontal distance from the point below the anchor.
# 3. "LoS" and "all paths, total power": s from the band power (6.25-6.75 GHz) of each port. "All paths, first path": s from the first-path power (Hann window, 4x zero-padded inverse FFT, 30 % leading edge).
# 4. "Closed form": the gain, discrimination factor and axis of each port are taken from a constant-plus-cos 2 psi fit of that port's LoS power at the station, and eta and psi0 follow from the first-order relations (5).
wd = os.environ.get("CS_WORKDIR", ".") + "/.cache"; t = pd.read_csv(wd + "/closed_vs_fit_vs_meas_by_distance.csv").sort_values("dx")
BLUE, ORANGE = "#0072B2", "#D55E00"
fig, axs = plt.subplots(2, 1, figsize=(3.5, 3.9), sharex=True)
for ax, p in zip(axs, ["eta", "psi"]):
    ax.plot(t.dx, t["cL_" + p], color="k", lw=1.2, label="Closed form (5), LoS")
    ax.plot(t.dx, t["fL_" + p], "o", ms=3.0, mfc="white", mec=BLUE, mew=0.9, label="Fit, LoS")
    ax.plot(t.dx, t["fFp_" + p], "^", ms=3.0, color="0.45", mec="none", label="Fit, all paths, first path")
    ax.plot(t.dx, t["fF_" + p], "s", ms=3.0, color=ORANGE, mec="none", label="Fit, all paths, total power")
    ax.grid(True, color="0.88", lw=0.4); ax.axvline(0, color="0.6", lw=0.5, ls=":")
axs[0].set_ylabel(r"Contrast $\eta$"); axs[0].set_ylim(0.5, 1.12); axs[0].set_yticks([0.6, 0.8, 1.0])
axs[1].set_ylabel(r"Alignment heading $\psi_0$ (deg)"); axs[1].set_ylim(-14, 24); axs[1].set_yticks([-10, 0, 10, 20])
axs[1].set_xlabel("Distance from the point below the anchor (m)"); axs[1].set_xlim(-3.6, 3.4); axs[1].set_xticks([-3, -2, -1, 0, 1, 2, 3])
axs[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, handlelength=1.5, columnspacing=1.0, handletextpad=0.4, borderaxespad=0.2)
panel_letter(axs[0], "a", dx=-0.19, dy=0.98); panel_letter(axs[1], "b", dx=-0.19, dy=0.98)
fig.tight_layout(h_pad=0.6)
fig.savefig("Fig04_sim_parameters_vs_distance.png"); print(render_check(fig, final_width_in=3.5, min_pt=7)); plt.close(fig)
