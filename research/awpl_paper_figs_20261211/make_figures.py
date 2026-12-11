"""Paper 1 (AWPL) figure drafts from measured B / C2 drives. Plain matplotlib, single-column width (3.5 in).

  python make_figures.py            # reads data/, writes figures/

Inputs (data/):
  rf_points_B.csv, rf_points_C2.csv        per-txn robot position (kit LiDAR estimate, P01 frame)
  station_positions.csv                    26 centre-line sweep stations (map frame)
  exp1_init_heading.csv                    Exp 1 summary (unknown initial heading)
  exp_series_median_abs_heading_err.csv    seed-median |heading error| time series (H0, H2 M5 kappa_s)
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
DATA, FIGS = HERE / "data", HERE / "figures"
FIGS.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlelocation": "left", "legend.frameon": False, "xtick.direction": "out", "ytick.direction": "out",
    "savefig.dpi": 400, "savefig.bbox": "tight", "pdf.fonttype": 42,
})
C_DR, C_LP, C_ANCHOR = "#555555", "#1f5fbf", "#c8102e"
ANCHOR_X, ANCHOR_Y = 5.3586, 0.0156      # map frame (x from rear end wall, y from corridor centre line)
P01_TO_MAP = (2.0477, 0.0057)            # x_map = x + 2.0477, y_map = y + 0.0057 (data README)
WALL_Y = 0.98
DASH = (0, (4, 1.6))


def fig5_tracks():
    st = pd.read_csv(DATA / "station_positions.csv")
    fig, axs = plt.subplots(2, 1, figsize=(3.5, 2.5), sharex=True)
    for ax, run, lab in zip(axs, ["B", "C2"], ["Track B: rectangular loop", "Track C2: zigzag"]):
        d = pd.read_csv(DATA / f"rf_points_{run}.csv")
        d = d[d.ok == 1]
        for w in (-WALL_Y, WALL_Y):
            ax.axhline(w, color="0.6", lw=1.2)
        ax.plot(d.x + P01_TO_MAP[0], d.y + P01_TO_MAP[1], color=C_LP, lw=0.8)
        ax.plot(st.x_m, st.y_m, "|", color="0.25", ms=4, mew=0.7)
        ax.plot(ANCHOR_X, ANCHOR_Y, "*", color=C_ANCHOR, ms=8, mec="none")
        ax.set_aspect("equal")
        ax.set_xlim(1.6, 8.8)
        ax.set_ylim(-1.12, 1.12)
        ax.set_yticks([-0.98, 0, 0.98])
        ax.set_yticklabels(["−1", "0", "1"])
        ax.set_title(lab, pad=5, x=0.02)
        ax.set_ylabel("y (m)")
    axs[0].text(ANCHOR_X, -0.72, "anchor", fontsize=7, color=C_ANCHOR, ha="center", va="center")
    axs[1].text(8.0, -0.72, "sweep stations ( | )", fontsize=7, color="0.25", ha="center", va="center")
    axs[1].set_xlabel("x along corridor, from rear wall (m)")
    fig.subplots_adjust(hspace=0.5)
    fig.savefig(FIGS / "fig5_tracks_draft.png")
    return fig


def fig6_heading_error_vs_time():
    s = pd.read_csv(DATA / "exp_series_median_abs_heading_err.csv")
    fig, axs = plt.subplots(2, 1, figsize=(3.5, 3.3))
    for ax, run, lab in zip(axs, ["C2", "B"], ["C2, zigzag", "B, rectangular loop"]):
        for init, ls in [(0, "-"), (30, DASH)]:
            g = s[(s.run == run) & (s.init_err_deg == init)]
            ax.plot(g.t_s, g.H0_deg, color=C_DR, lw=1.0, ls=ls)
            ax.plot(g.t_s, g.H2_M5_kappa_s_deg, color=C_LP, lw=1.3, ls=ls)
        tmax = s[s.run == run].t_s.max()
        ax.set_xlim(-0.02 * tmax, 1.02 * tmax)
        ax.set_ylim(-1.5, 36)
        ax.set_yticks([0, 10, 20, 30])
        ax.set_title(lab, pad=4, x=0.02)
        ax.set_ylabel("|heading error| (°)")
    axs[1].set_xlabel("time (s)")
    axs[0].legend(
        [Line2D([], [], color=C_DR, lw=1.0), Line2D([], [], color=C_LP, lw=1.3),
         Line2D([], [], color="k", lw=1, ls="-"), Line2D([], [], color="k", lw=1, ls=DASH)],
        ["DR", "Dual-LP + range", "initial error 0°", "initial error 30°"],
        ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.62), handlelength=1.8, columnspacing=1.2)
    fig.subplots_adjust(hspace=0.55)
    fig.savefig(FIGS / "fig6_heading_error_vs_time.png")
    return fig


def fig6alt_init_heading():
    e = pd.read_csv(DATA / "exp1_init_heading.csv")
    fig, axs = plt.subplots(1, 2, figsize=(3.5, 2.3), sharey=True)
    for ax, run, lab in zip(axs, ["C2", "B"], ["C2, zigzag", "B, loop"]):
        q = e[(e.run == run) & (e.seg == "full")]
        for arm, c, name, mk in [("H0", C_DR, "DR", "s"), ("H2 M5 kappa", C_LP, "Dual-LP + range", "o")]:
            r = q[q.arm == arm].sort_values("init_err_deg")
            ax.plot(range(len(r)), r.last60_rmse_deg, marker=mk, ms=4, color=c, lw=1.2, label=name)
            if arm != "H0":   # seeds (of 20) that end within 10 deg
                for i, (v, n) in enumerate(zip(r.last60_rmse_deg, r.seeds_conv10)):
                    off, ha = ((-7, -3), "right") if v > 50 else ((0, -11), "center")
                    ax.annotate(f"{int(n)}/20", (i, v), off, textcoords="offset points", ha=ha, fontsize=7, color=c)
        ax.set_xticks(range(4))
        ax.set_xticklabels(["0", "10", "30", "90"])
        ax.set_title(lab, pad=4, x=0.04)
        ax.set_xlim(-0.5, 3.4)
        ax.set_ylim(-14, 100)
        ax.set_yticks([0, 30, 60, 90])
    axs[0].set_ylabel("heading RMSE, last 60 s (°)")
    axs[1].legend(loc="upper left", handlelength=1.2, bbox_to_anchor=(-0.02, 0.9))
    fig.supxlabel("initial heading error (°)", fontsize=9, y=0.0)
    fig.subplots_adjust(wspace=0.08, bottom=0.2)
    fig.savefig(FIGS / "fig6alt_init_heading_draft.png")
    return fig


if __name__ == "__main__":
    for f in (fig5_tracks, fig6_heading_error_vs_time, fig6alt_init_heading):
        f()
        print("wrote", f.__name__)
