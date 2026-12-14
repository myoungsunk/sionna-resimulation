"""Paper 1 (AWPL) figures and tables, IEEE single-column format, with Origin-ready CSVs.

    python3 -I make_figs.py <sources_dir> <out_dir>

Inputs: the CSVs in sources/ (file name suffix = commit of sionna-resimulation they were copied from; see README.md).
Outputs per figure/table folder: wide CSV(s) (one header line, units in column names, UTF-8),
PNG (600 dpi), PDF (Type 42 fonts) and SVG at 3.5 in width; tables as CSV + LaTeX (booktabs).
Also writes check_numbers.txt: the numbers of the 2026-12-11 interim PDF recomputed from the CSVs.
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
mpl.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 7,
    "axes.linewidth": 0.6, "lines.linewidth": 1.0,
    "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 3, "ytick.major.size": 3,
    "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.4,
    "legend.frameon": False, "legend.handlelength": 2.0,
    "svg.fonttype": "path", "pdf.fonttype": 42, "ps.fonttype": 42,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
})
COL1 = 3.5
RED, GREY, LGREY, DGREY, WALL = "#C00000", "#7F7F7F", "#BFBFBF", "#404040", "#BFBFBF"
BLUE = "#1F4E9A"
DASH = (0, (4.5, 1.8))
H_TAG = 1.568                      # anchor - tag antenna height difference (m), v4
P01_TO_MAP = (2.0477, 0.0057)      # drive (P01) frame -> corridor/map frame
ANCHOR_X, ANCHOR_Y = 5.3586, 0.0156
WALL_Y = 0.98
CHECK = []


def src(name):
    hits = sorted(SRC.glob(name + "__*.csv"))
    assert len(hits) == 1, (name, hits)
    return pd.read_csv(hits[0])


def folder(name):
    p = OUT / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def save(fig, d, name):
    for ext in ("pdf", "svg"):
        fig.savefig(d / f"{name}.{ext}")
    fig.savefig(d / f"{name}.png", dpi=600)
    plt.close(fig)


def csv(df, d, name):
    df.to_csv(d / f"{name}.csv", index=False, encoding="utf-8", float_format="%.6g")


def tag(ax, s, x=0.015, y=0.97):
    ax.text(x, y, s, transform=ax.transAxes, ha="left", va="top", bbox=dict(fc="white", ec="none", pad=0.6))


def eq4(psi_deg, s0, eta, psi0_deg):
    return s0 + eta * np.cos(2 * np.deg2rad(psi_deg - psi0_deg))


def check(label, got, pdf_value, tol):
    txt = repr(pdf_value)
    dec = len(txt.split(".")[1]) if "." in txt else 0
    tol = max(tol, 0.5 * 10 ** (-dec) + 1e-9)  # PDF value is the CSV value rounded to its printed decimals
    ok = abs(got - pdf_value) <= tol
    CHECK.append(f"{'OK ' if ok else 'DIFF'} {label}: CSV {got:.3f} | PDF {pdf_value} (tol {tol})")


# ---------------------------------------------------------------- Fig. 3: s vs heading below the anchor
NADIR = "R5/campaign_p012/P001"     # d = 0 m station (directly below the anchor)
IDEAL_RHO, IDEAL_PSI_A = 1.0, 0.0   # ideal model (3): X -> infinity, psi_a = gamma - 45 deg = 0 deg


def fig3():
    d = folder("fig03_s_vs_heading")
    pts, fits = src("station_sweep_points"), src("station_fits")
    p = pts[pts.station == NADIR].sort_values("psi_deg")
    fm = fits[(fits.station == NADIR) & (fits.source == "meas")].iloc[0]
    fs = fits[(fits.station == NADIR) & (fits.source == "sim")].iloc[0]
    psi = np.arange(0, 360.5, 1.0)
    curves = pd.DataFrame({
        "psi_deg": psi,
        "s_ideal_eq3": IDEAL_RHO * np.cos(2 * np.deg2rad(psi - IDEAL_PSI_A)),
        "s_practical_eq4_eq5_measured": eq4(psi, fm.eq5_s0, fm.eq5_eta, fm.eq5_psi0_deg),
        "s_practical_eq4_eq5_raytracing": eq4(psi, fs.eq5_s0, fs.eq5_eta, fs.eq5_psi0_deg),
    })
    points = pd.DataFrame({"psi_deg": p.psi_deg.values, "s_measured": p.s_meas.values, "s_raytracing": p.s_sim.values})
    params = pd.DataFrame({"source": ["measured", "raytracing"],
                           "s0": [fm.eq5_s0, fs.eq5_s0], "eta": [fm.eq5_eta, fs.eq5_eta],
                           "psi0_deg": [fm.eq5_psi0_deg, fs.eq5_psi0_deg], "fit_rms": [fm.eq5_rms, fs.eq5_rms],
                           "g": [fm.g, fs.g], "rho_plus": [fm.rho_plus, fs.rho_plus], "rho_minus": [fm.rho_minus, fs.rho_minus]})
    csv(curves, d, "fig03_curves"); csv(points, d, "fig03_points"); csv(params, d, "fig03_eq5_parameters")

    fig, ax = plt.subplots(figsize=(COL1, 2.1))
    ax.plot(psi, curves.s_ideal_eq3, color="k", lw=0.9, ls=DASH, label="Ideal (3)")
    ax.plot(psi, curves.s_practical_eq4_eq5_measured, color=RED, lw=1.2, label="Practical (4)–(5)")
    ax.plot(points.psi_deg, points.s_raytracing, "o", ms=3.0, mfc="white", mec=BLUE, mew=0.8, label="Ray tracing")
    ax.plot(points.psi_deg, points.s_measured, "D", ms=2.6, color=RED, mew=0, label="Measurement")
    ax.set_xlim(0, 360); ax.set_xticks(range(0, 361, 45)); ax.set_ylim(-1.15, 1.15); ax.set_yticks([-1, -0.5, 0, 0.5, 1])
    ax.set_xlabel(r"Robot heading $\psi$ (deg)"); ax.set_ylabel(r"Normalized power difference $s$")
    ax.legend(loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.17), handlelength=1.6, columnspacing=0.9, handletextpad=0.4)
    save(fig, d, "fig03_s_vs_heading")


# ---------------------------------------------------------------- Fig. 4: eta and psi0 vs horizontal offset (RT)
def fig4():
    d = folder("fig04_params_vs_offset")
    t = src("closed_vs_fit_vs_meas_by_distance").sort_values("dx")
    out = pd.DataFrame({
        "d_m": t.dx.values,
        "eta_closed_form_eq5_LoS": t.cL_eta.values, "eta_fit_LoS": t.fL_eta.values,
        "eta_fit_allpaths_firstpath": t.fFp_eta.values, "eta_fit_allpaths_totalpower": t.fF_eta.values,
        "eta_measured_fit": t.M_eta.values,
        "psi0_closed_form_eq5_LoS_deg": t.cL_psi.values, "psi0_fit_LoS_deg": t.fL_psi.values,
        "psi0_fit_allpaths_firstpath_deg": t.fFp_psi.values, "psi0_fit_allpaths_totalpower_deg": t.fF_psi.values,
        "psi0_measured_fit_deg": t.M_psi.values,
        "theta_deg": np.rad2deg(np.arctan2(np.abs(t.dx.values), H_TAG)),
    })
    csv(out, d, "fig04_params_vs_offset")
    fig, axs = plt.subplots(2, 1, figsize=(COL1, 3.6), sharex=True)
    for ax, k, unit in zip(axs, ["eta", "psi0"], ["", "_deg"]):
        ax.plot(out.d_m, out[f"{k}_closed_form_eq5_LoS{unit}"], color="k", lw=1.1, label="Closed form (5), LoS")
        ax.plot(out.d_m, out[f"{k}_fit_LoS{unit}"], "o", ms=3.0, mfc="white", mec=BLUE, mew=0.8, label="Fit (4), LoS")
        ax.plot(out.d_m, out[f"{k}_fit_allpaths_firstpath{unit}"], "^", ms=3.0, color=GREY, mec="none", label="Fit (4), all paths, first path")
        ax.plot(out.d_m, out[f"{k}_fit_allpaths_totalpower{unit}"], "s", ms=2.7, color=RED, mec="none", label="Fit (4), all paths, total power")
        ax.axvline(0, color="0.6", lw=0.5, ls=":")
    axs[0].set_ylabel(r"Contrast $\eta$"); axs[0].set_ylim(0.5, 1.1); axs[0].set_yticks([0.6, 0.8, 1.0])
    axs[1].set_ylabel(r"Alignment heading $\psi_0$ (deg)"); axs[1].set_ylim(-14, 24); axs[1].set_yticks([-10, 0, 10, 20])
    axs[1].set_xlabel(r"Horizontal offset $d$ (m)"); axs[1].set_xlim(-3.6, 3.4); axs[1].set_xticks(range(-3, 4))
    tag(axs[0], "(a)", y=0.12); tag(axs[1], "(b)", y=0.97)
    axs[0].legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, handlelength=1.5, columnspacing=0.9, handletextpad=0.4)
    fig.subplots_adjust(hspace=0.10)
    save(fig, d, "fig04_params_vs_offset")


# ---------------------------------------------------------------- Fig. 5: corridor plan with B and C2 paths
def fig5():
    d = folder("fig05_tracks")
    st = src("station_positions")
    csv(pd.DataFrame({"x_m": st.x_m, "y_m": st.y_m, "d_m": st.dx_m}), d, "fig05_stations")
    csv(pd.DataFrame({"x_m": [ANCHOR_X], "y_m": [ANCHOR_Y], "height_above_tag_m": [H_TAG]}), d, "fig05_anchor")
    paths = {}
    for run in ["B", "C2"]:
        r = src(f"rf_points_{run}"); r = r[r.ok == 1]
        paths[run] = pd.DataFrame({"x_m": r.x.values + P01_TO_MAP[0], "y_m": r.y.values + P01_TO_MAP[1]})
        csv(paths[run], d, f"fig05_path_{run}")
    fig, axs = plt.subplots(2, 1, figsize=(COL1, 2.35), sharex=True)
    for ax, run, lab in zip(axs, ["B", "C2"], ["(a) Track B, rectangular loop", "(b) Track C2, zigzag"]):
        for w in (-WALL_Y, WALL_Y):
            ax.axhline(w, color=WALL, lw=2.2, zorder=1)
        ax.plot(st.x_m, st.y_m, "|", color=DGREY, ms=3.5, mew=0.6, zorder=2)
        ax.plot(paths[run].x_m, paths[run].y_m, color=RED, lw=0.7, zorder=3)
        ax.plot(ANCHOR_X, ANCHOR_Y, marker="^", color="k", ms=5, ls="none", zorder=4)
        ax.set_aspect("equal"); ax.set_xlim(1.6, 8.8); ax.set_ylim(-1.15, 1.15)
        ax.set_yticks([-1, 0, 1]); ax.set_ylabel("$y$ (m)"); ax.grid(False)
        ax.text(1.72, 0.72, lab, ha="left", va="center")
    axs[1].set_xlabel("$x$ along corridor (m)")
    h = [Line2D([], [], color=RED, lw=0.9), Line2D([], [], marker="^", color="k", ls="none", ms=5),
         Line2D([], [], marker="|", color=DGREY, ls="none", ms=5, mew=0.7), Line2D([], [], color=WALL, lw=2.2)]
    fig.legend(h, ["Robot path", "Anchor", "Sweep stations", "Corridor wall"], loc="upper center",
               ncol=4, bbox_to_anchor=(0.53, 0.995), handlelength=1.3, columnspacing=1.0)
    fig.subplots_adjust(hspace=0.12, top=0.90)
    save(fig, d, "fig05_tracks")


# ---------------------------------------------------------------- Table II data + Fig. 6 bar chart
def rmse_table():
    rt = src("SWBC_EKF_SUMMARY"); rt = rt[rt.cond == "B0"].set_index(["route", "arm"])
    v2 = src("ekf_v2_summary")
    v4 = src("ekf_v4_summary"); v4 = v4[(v4.seg == "full") & (v4.rbias == "elev")]
    def m(run, arm, model):
        q = v4[(v4.run == run) & (v4.arm == arm) & (v4.model == model) & (v4.s_noise == ("-" if arm == "H1" else "kappa_s"))]
        assert len(q) == 1; return q.iloc[0]
    rows = []
    for run, lab, h2model in [("B", "B (loop)", "M5"), ("C2", "C2 (zigzag)", "M4")]:
        h0 = v2[(v2.run == run) & (v2.seg == "full") & (v2.arm == "H0")].iloc[0]
        h1, h2, h2m5 = m(run, "H1", "M4"), m(run, "H2", h2model), m(run, "H2", "M5")
        r = dict(route=lab,
                 RT_H0_heading_deg=rt.loc[(run, "H0")].head_deg, RT_H1_heading_deg=rt.loc[(run, "H1")].head_deg,
                 RT_H2_heading_deg=rt.loc[(run, "H2")].head_deg,
                 Meas_H0_heading_deg=h0.head_rmse_deg, Meas_H1_heading_deg=h1.head_rmse_deg, Meas_H2_heading_deg=h2.head_rmse_deg,
                 Meas_H2_M5_heading_deg=h2m5.head_rmse_deg,
                 RT_H0_xy_cm=rt.loc[(run, "H0")].xy_cm, RT_H1_xy_cm=rt.loc[(run, "H1")].xy_cm, RT_H2_xy_cm=rt.loc[(run, "H2")].xy_cm,
                 Meas_H0_xy_cm=h0.xy_rmse_cm, Meas_H1_xy_cm=h1.xy_rmse_cm, Meas_H2_xy_cm=h2.xy_rmse_cm,
                 RT_H1_mirror_seeds=rt.loc[(run, "H1")].mirror_seeds, Meas_H1_mirror_seeds=h1.mirror_seeds,
                 Meas_H2_model=h2model, Meas_duration_s=h0.dur_s)
        for k in ("RT", "Meas"):
            r[f"{k}_improve_vs_H0_pct"] = 100 * (r[f"{k}_H0_heading_deg"] - r[f"{k}_H2_heading_deg"]) / r[f"{k}_H0_heading_deg"]
            r[f"{k}_improve_vs_H1_pct"] = 100 * (r[f"{k}_H1_heading_deg"] - r[f"{k}_H2_heading_deg"]) / r[f"{k}_H1_heading_deg"]
        rows.append(r)
    return pd.DataFrame(rows)


def fig6_table2():
    T = rmse_table()
    dt = folder("table2_heading_rmse"); csv(T, dt, "table2_heading_rmse")
    # checks against the PDF, page 1
    pdf = {("B (loop)", "RT_H0_heading_deg"): 8.14, ("B (loop)", "RT_H1_heading_deg"): 38.3, ("B (loop)", "RT_H2_heading_deg"): 4.83,
           ("B (loop)", "Meas_H0_heading_deg"): 5.86, ("B (loop)", "Meas_H1_heading_deg"): 30.8, ("B (loop)", "Meas_H2_heading_deg"): 3.88,
           ("C2 (zigzag)", "RT_H0_heading_deg"): 10.03, ("C2 (zigzag)", "RT_H1_heading_deg"): 5.52, ("C2 (zigzag)", "RT_H2_heading_deg"): 1.48,
           ("C2 (zigzag)", "Meas_H0_heading_deg"): 7.73, ("C2 (zigzag)", "Meas_H1_heading_deg"): 5.14, ("C2 (zigzag)", "Meas_H2_heading_deg"): 3.33,
           ("C2 (zigzag)", "Meas_H2_M5_heading_deg"): 3.51,
           ("B (loop)", "RT_improve_vs_H0_pct"): 41, ("B (loop)", "Meas_improve_vs_H0_pct"): 34,
           ("C2 (zigzag)", "RT_improve_vs_H0_pct"): 85, ("C2 (zigzag)", "Meas_improve_vs_H0_pct"): 57,
           ("B (loop)", "RT_improve_vs_H1_pct"): 87, ("B (loop)", "Meas_improve_vs_H1_pct"): 87,
           ("C2 (zigzag)", "RT_improve_vs_H1_pct"): 73, ("C2 (zigzag)", "Meas_improve_vs_H1_pct"): 35,
           ("B (loop)", "Meas_H0_xy_cm"): 28.4, ("B (loop)", "Meas_H2_xy_cm"): 14.5,
           ("C2 (zigzag)", "Meas_H0_xy_cm"): 33.0, ("C2 (zigzag)", "Meas_H2_xy_cm"): 16.5}
    Ti = T.set_index("route")
    for (route, col), v in pdf.items():
        check(f"Table 1 {route} {col}", Ti.loc[route, col], v, 0.5 if "pct" in col else 0.006 if "deg" in col else 0.06)
    tex = [r"\begin{table}[!t]", r"\caption{Heading RMSE (deg) of DR (H0), range-aided DR (H1) and the proposed fusion (H2)}",
           r"\label{tab:heading_rmse}", r"\centering", r"\begin{tabular}{lcccccc}", r"\toprule",
           r" & \multicolumn{3}{c}{Ray tracing} & \multicolumn{3}{c}{Measured} \\", r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}",
           r"Track & H0 & H1 & H2 & H0 & H1 & H2 \\", r"\midrule"]
    for _, r in T.iterrows():
        dag = lambda k: r"$^\dagger$" if r[f"{k}_H1_mirror_seeds"] >= 20 else ""
        h1f = lambda k: f"{r[f'{k}_H1_heading_deg']:.1f}" if dag(k) else f"{r[f'{k}_H1_heading_deg']:.2f}"
        tex.append(f"{r.route} & {r.RT_H0_heading_deg:.2f} & {h1f('RT')}{dag('RT')} & \\textbf{{{r.RT_H2_heading_deg:.2f}}} & "
                   f"{r.Meas_H0_heading_deg:.2f} & {h1f('Meas')}{dag('Meas')} & \\textbf{{{r.Meas_H2_heading_deg:.2f}}} \\\\")
    tex += [r"\midrule", r"\multicolumn{7}{l}{Reduction of H2 against H0 / H1 (\%)} \\"]
    for _, r in T.iterrows():
        tex.append(f"{r.route} & \\multicolumn{{3}}{{c}}{{{r.RT_improve_vs_H0_pct:.0f} / {r.RT_improve_vs_H1_pct:.0f}}} & "
                   f"\\multicolumn{{3}}{{c}}{{{r.Meas_improve_vs_H0_pct:.0f} / {r.Meas_improve_vs_H1_pct:.0f}}} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}", r"\\[2pt]",
            r"\footnotesize $^\dagger$All 20 seeds converge to the mirror solution. Median of 20 seeds.", r"\end{table}"]
    (dt / "table2_heading_rmse.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")

    d = folder("fig06_heading_rmse_bar")
    wide = pd.DataFrame({"track": ["B (loop)", "C2 (zigzag)"],
                         "RT_DR_H0_deg": T.RT_H0_heading_deg, "RT_RangeOnly_H1_deg": T.RT_H1_heading_deg, "RT_RangePlusS_H2_deg": T.RT_H2_heading_deg,
                         "Meas_DR_H0_deg": T.Meas_H0_heading_deg, "Meas_RangeOnly_H1_deg": T.Meas_H1_heading_deg, "Meas_RangePlusS_H2_deg": T.Meas_H2_heading_deg})
    csv(wide, d, "fig06_heading_rmse_bar")
    YMAX = 12.0
    fig, axs = plt.subplots(1, 2, figsize=(COL1, 1.95), sharey=True)
    x = np.arange(2); w = 0.27
    for ax, k, lab in zip(axs, ["RT", "Meas"], ["(a) Ray tracing", "(b) Measured"]):
        for j, (col, fc, hatch) in enumerate([("DR_H0", GREY, None), ("RangeOnly_H1", LGREY, "////"), ("RangePlusS_H2", RED, None)]):
            v = wide[f"{k}_{col}_deg"].values
            ax.bar(x + (j - 1) * w, np.minimum(v, YMAX), w, color=fc, hatch=hatch, edgecolor="k" if hatch else "white", lw=0.3, zorder=3)
            for xi, vi in zip(x + (j - 1) * w, v):
                txt = f"{vi:.1f}" + (r"$^\dagger$" if vi > YMAX else "")
                ax.text(xi, min(vi, YMAX) + 0.25, txt, ha="center", va="bottom", fontsize=6.3, color=RED if col == "RangePlusS_H2" else "k")
        ax.set_xticks(x); ax.set_xticklabels(["B", "C2"]); ax.set_ylim(0, YMAX + 1.8); ax.set_yticks([0, 5, 10])
        ax.grid(axis="x", visible=False); ax.set_title(lab, pad=2)
        ax.tick_params(axis="x", top=False)
    axs[0].set_ylabel("Heading RMSE (deg)"); axs[0].set_xlabel("Track"); axs[1].set_xlabel("Track")
    h = [Patch(fc=GREY, ec="white"), Patch(fc=LGREY, ec="k", hatch="////", lw=0.3), Patch(fc=RED, ec="white")]
    fig.legend(h, ["DR (H0)", "Range only (H1)", "Range + $s$ (H2)"], loc="upper center", ncol=3, bbox_to_anchor=(0.53, 1.07),
               handlelength=1.4, columnspacing=1.2)
    fig.subplots_adjust(wspace=0.06)
    save(fig, d, "fig06_heading_rmse_bar")


# ---------------------------------------------------------------- Fig. 7: heading error vs time
def fig7():
    d = folder("fig07_heading_err_vs_time")
    s = src("exp_series_median_abs_heading_err")
    for run in ["C2", "B"]:
        a = s[(s.run == run) & (s.init_err_deg == 0)].reset_index(drop=True)
        b = s[(s.run == run) & (s.init_err_deg == 30)].reset_index(drop=True)
        assert np.allclose(a.t_s, b.t_s)
        csv(pd.DataFrame({"t_s": a.t_s, "DR_init0_deg": a.H0_deg, "DualLP_range_init0_deg": a.H2_M5_kappa_s_deg,
                          "DR_init30_deg": b.H0_deg, "DualLP_range_init30_deg": b.H2_M5_kappa_s_deg}), d, f"fig07_{run}")
    fig, axs = plt.subplots(2, 1, figsize=(COL1, 3.0))
    for ax, run, lab in zip(axs, ["C2", "B"], ["(a) Track C2 (426 s)", "(b) Track B (835 s)"]):
        for init, ls in [(0, "-"), (30, DASH)]:
            g = s[(s.run == run) & (s.init_err_deg == init)]
            ax.plot(g.t_s, g.H0_deg, color=GREY, lw=0.9, ls=ls)
            ax.plot(g.t_s, g.H2_M5_kappa_s_deg, color=RED, lw=1.1, ls=ls)
        ax.set_xlim(0, s[s.run == run].t_s.max()); ax.set_ylim(0, 40); ax.set_yticks([0, 10, 20, 30, 40])
        ax.set_ylabel("Heading error (deg)"); tag(ax, lab)
    axs[1].set_xlabel("Time (s)")
    h = [Line2D([], [], color=GREY, lw=0.9), Line2D([], [], color=RED, lw=1.1),
         Line2D([], [], color="k", lw=0.9), Line2D([], [], color="k", lw=0.9, ls=DASH)]
    fig.legend(h, ["DR", "Dual-LP + range", r"Initial error 0$^\circ$", r"Initial error 30$^\circ$"],
               loc="upper center", ncol=2, bbox_to_anchor=(0.54, 0.995), columnspacing=1.4)
    fig.subplots_adjust(hspace=0.32, top=0.86)
    save(fig, d, "fig07_heading_err_vs_time")
    # drift rates quoted in the PDF caption (DR, init 0): slope of a line fit
    for run, v in [("C2", 1.43), ("B", 0.77)]:
        g = s[(s.run == run) & (s.init_err_deg == 0)]
        check(f"Fig. 2 caption DR drift {run} (deg/min; here line fit of the 20-seed median |error|, init 0; PDF definition unknown)",
              60 * np.polyfit(g.t_s, g.H0_deg, 1)[0], v, 0.0)


# ---------------------------------------------------------------- Table I: incidence-angle zones
def table1():
    d = folder("table1_zones")
    z = src("zone_table"); rg = src("range_geometry_v4")
    rr = [float(v) for v in rg[rg["mode"] == "elev"].loso_Rrr_zone_m.iloc[0].strip("[]").split(",")]
    edges = [(0.0, 0.8), (0.8, 2.0), (2.0, None)]
    th = lambda v: np.rad2deg(np.arctan2(v, H_TAG))
    rows = []
    for i, zn in enumerate(["near", "mid", "far"]):
        a, b = edges[i]
        m4 = z[(z.model == "M4") & (z.zone == zn)].iloc[0]; m5 = z[(z.model == "M5") & (z.zone == zn)].iloc[0]
        rows.append(dict(zone=zn, d_min_m=a, d_max_m=b if b else np.nan, theta_min_deg=th(a), theta_max_deg=th(b) if b else np.nan,
                         s_loso_rms_M4=m4.loso_s_rms, R_ss_M4=m4.R_ss, s_loso_rms_M5=m5.loso_s_rms, R_ss_M5=m5.R_ss,
                         r_loso_rms_elev_m=rr[i], R_rr_elev_m2=rr[i] ** 2))
    T = pd.DataFrame(rows); csv(T, d, "table1_zones")
    tex = [r"\begin{table}[!t]", r"\caption{Measurement noise of $s$ and range in three incidence-angle zones (station sweep)}",
           r"\label{tab:zones}", r"\centering", r"\begin{tabular}{lccccc}", r"\toprule",
           r"Zone & $|d|$ (m) & $\theta$ (deg) & $R_{ss}$ (M4 / M5) & RMS$_s$ (M5) & $\sqrt{R_{rr}}$ (m) \\", r"\midrule"]
    for _, r in T.iterrows():
        dr = f"{r.d_min_m:.1f}--{r.d_max_m:.1f}" if r.d_max_m == r.d_max_m else f"$\\ge${r.d_min_m:.1f}"
        tr = f"{r.theta_min_deg:.0f}--{r.theta_max_deg:.0f}" if r.theta_max_deg == r.theta_max_deg else f"$\\ge${r.theta_min_deg:.0f}"
        tex.append(f"{r.zone.capitalize()} & {dr} & {tr} & {r.R_ss_M4:.3f} / {r.R_ss_M5:.3f} & {r.s_loso_rms_M5:.3f} & {r.r_loso_rms_elev_m:.3f} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (d / "table1_zones.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- Table III: other baselines (PDF page 2, Table 2)
def table3():
    d = folder("table3_comparisons")
    e = src("exp1_init_heading"); e = e[e.zupt == True]
    def g(run, seg, init, arm):
        q = e[(e.run == run) & (e.seg == seg) & (e.init_err_deg == init) & (e.arm == arm)]; assert len(q) == 1; return q.iloc[0]
    z = src("ZUPT_COMPARE_SUMMARY"); zi = z[z.cond == "I10"].groupby("arm")[["head_late_deg", "xy_late_cm"]].mean()
    b = src("HEADING_BOUND_PER_PACKET"); b8 = b[np.isclose(b.rho_m, 0.8)].iloc[0]
    imu = src("exp4_imu_grade_semisynthetic_summary"); imu = imu[(imu.zupt == True) & (imu.run == "B") & (imu.seg == "full")]
    rows = []
    for run, seg, lab in [("C2", "full", "C2"), ("B", "lap1", "B lap 1")]:
        h0, h2 = g(run, seg, 30, "H0"), g(run, seg, 30, "H2 M5 kappa")
        rows.append(dict(condition="Unknown initial heading 30 deg, last 60 s (measured, ZUPT)", case=lab, short=f"Initial error 30$^\\circ$, {lab}",
                         baseline="DR", baseline_deg=h0.last60_rmse_deg, proposed_deg=h2.last60_rmse_deg,
                         proposed_seeds_within_10deg=h2.seeds_conv10, proposed_time_to_10deg_s=h2.conv10_s_median))
    for arm, lab in [("H0+Z", "DR + ZUPT"), ("H1+Z", "Range + ZUPT")]:
        rows.append(dict(condition="ZUPT, initial error 10 deg, late segment (RT, 6-track mean)", case="6 tracks", short="ZUPT, RT 6-track mean", baseline=lab,
                         baseline_deg=zi.loc[arm].head_late_deg, proposed_deg=zi.loc["H2"].head_late_deg,
                         baseline_xy_cm=zi.loc[arm].xy_late_cm, proposed_xy_cm=zi.loc["H2"].xy_late_cm))
    for col, lab in [("tagPDoA_AoA2.4_pos10cm", r"Tag PDoA ($\sigma_{\mathrm{AoA}}=2.4^\circ$)"), ("twoTag_L0.16", "Two tags ($L=0.16$ m)")]:
        rows.append(dict(condition="Per-packet heading bound at horizontal distance 0.8 m (analytic, 0.1 m position error)", case="rho 0.8 m", short="Per-packet bound, $\\rho=0.8$ m",
                         baseline=lab, baseline_deg=b8[col], proposed_deg=b8.dualLP_pos10cm))
    for name in ["BMI088", "ICM-20948", "MPU-6050"]:
        q0 = imu[(imu.imu == f"{name} cal") & (imu.arm == "H0")].iloc[0]; q2 = imu[(imu.imu == f"{name} cal") & (imu.arm == "H2 M5 kappa")].iloc[0]
        rows.append(dict(condition="Low-cost IMU after calibration, B full (semi-synthetic, ZUPT)", case=name, short=f"IMU {name}, B", baseline="DR",
                         baseline_deg=q0.head_med, proposed_deg=q2.head_med))
    T = pd.DataFrame(rows); csv(T, d, "table3_comparisons")
    pdfv = [30.3, 1.7, 30.3, 5.3, 9.97, 1.71, 3.53, 1.71, 8.9, 4.9, 78, 4.9, 8.8, 4.9, 15.7, 5.2, 44.8, 5.3]
    got = []
    for _, r in T.iterrows():
        got += [r.baseline_deg, r.proposed_deg]
    for i, (gv, pv) in enumerate(zip(got, pdfv)):
        check(f"Table 2 row {i // 2 + 1} {'baseline' if i % 2 == 0 else 'proposed'}", gv, pv, 0.06)
    for r, (n, t) in zip(T.iloc[:2].itertuples(), [(20, 67), (18, 39)]):
        check(f"Table 2 {r.case} seeds within 10 deg", r.proposed_seeds_within_10deg, n, 0)
        check(f"Table 2 {r.case} median time to 10 deg (s)", r.proposed_time_to_10deg_s, t, 0.6)
    check("Table 2 ZUPT row proposed xy (cm)", T.iloc[2].proposed_xy_cm, 11.7, 0.06)
    check("Table 2 ZUPT row DR+ZUPT xy (cm)", T.iloc[2].baseline_xy_cm, 78.1, 0.06)
    check("Table 2 ZUPT row Range+ZUPT xy (cm)", T.iloc[3].baseline_xy_cm, 18.5, 0.06)
    f = lambda v: f"{v:.1f}"
    tex = [r"\begin{table}[!t]", r"\caption{Heading error (deg) against other baselines}", r"\label{tab:baselines}", r"\centering",
           r"\begin{tabular}{llcc}", r"\toprule", r"Condition & Baseline & Baseline & H2 \\", r"\midrule"]
    for _, r in T.iterrows():
        extra = f" ({int(r.proposed_seeds_within_10deg)}/20, {r.proposed_time_to_10deg_s:.0f} s)" if r.proposed_seeds_within_10deg == r.proposed_seeds_within_10deg else ""
        tex.append(f"{r.short} & {r.baseline} & {f(r.baseline_deg)} & \\textbf{{{f(r.proposed_deg)}}}{extra} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (d / "table3_comparisons.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- Supplementary: init heading recovery and heading bound
def figS1():
    d = folder("figS1_init_heading_recovery")
    e = src("exp1_init_heading"); e = e[(e.zupt == True) & (e.seg == "full")]
    rows = []
    for run in ["C2", "B"]:
        q = e[e.run == run]
        for init in [0, 10, 30, 90]:
            a = q[(q.init_err_deg == init) & (q.arm == "H0")].iloc[0]; b = q[(q.init_err_deg == init) & (q.arm == "H2 M5 kappa")].iloc[0]
            rows.append(dict(track=run, init_err_deg=init, DR_last60_deg=a.last60_rmse_deg, DualLP_range_last60_deg=b.last60_rmse_deg,
                             DualLP_seeds_within_10deg=b.seeds_conv10))
    T = pd.DataFrame(rows)
    wide = T.pivot(index="init_err_deg", columns="track").sort_index()
    wide.columns = [f"{c[1]}_{c[0]}" for c in wide.columns]; wide = wide.reset_index()
    csv(wide, d, "figS1_init_heading_recovery")
    fig, axs = plt.subplots(1, 2, figsize=(COL1, 1.9), sharey=True)
    for ax, run, lab in zip(axs, ["C2", "B"], ["(a) Track C2", "(b) Track B"]):
        q = T[T.track == run]
        ax.plot(range(4), q.DR_last60_deg, marker="s", ms=3.6, color=GREY, mfc="white", lw=1.0)
        ax.plot(range(4), q.DualLP_range_last60_deg, marker="o", ms=3.6, color=RED, lw=1.0)
        for i, (v, n) in enumerate(zip(q.DualLP_range_last60_deg, q.DualLP_seeds_within_10deg)):
            off, ha = ((-5, -2), "right") if v > 50 else ((0, -10), "center")
            ax.annotate(f"{int(n)}/20", (i, v), off, textcoords="offset points", ha=ha, va="center", fontsize=6.5, color=RED)
        ax.set_xticks(range(4)); ax.set_xticklabels(["0", "10", "30", "90"]); ax.set_xlim(-0.45, 3.35)
        ax.set_ylim(-14, 100); ax.set_yticks([0, 30, 60, 90]); ax.set_xlabel("Initial heading error (deg)")
        ax.grid(axis="x", visible=False); tag(ax, lab)
    axs[0].set_ylabel("Heading RMSE, last 60 s (deg)")
    h = [Line2D([], [], color=GREY, marker="s", mfc="white", ms=3.6, lw=1.0), Line2D([], [], color=RED, marker="o", ms=3.6, lw=1.0)]
    fig.legend(h, ["DR", "Dual-LP + range ($n$/20: seeds within 10$^\\circ$)"], loc="upper center", ncol=2, bbox_to_anchor=(0.53, 0.995))
    fig.subplots_adjust(wspace=0.08, top=0.86)
    save(fig, d, "figS1_init_heading_recovery")


def figS2():
    d = folder("figS2_heading_bound")
    b = src("HEADING_BOUND_PER_PACKET"); b = b[(b.rho_m > 0) & (b.rho_m <= 3.0)]
    out = pd.DataFrame({"rho_m": b.rho_m, "theta_deg": b.theta_deg, "DualLP_pos10cm_deg": b.dualLP_pos10cm,
                        "DualLP_Delta22p5_deg": b.dualLP_delta22p5, "TagPDoA_AoA2p4_pos10cm_deg": b["tagPDoA_AoA2.4_pos10cm"],
                        "TagPDoA_AoA5_pos10cm_deg": b["tagPDoA_AoA5.0_pos10cm"], "TwoTags_L0p16_deg": b["twoTag_L0.16"],
                        "TwoTags_L0p30_deg": b["twoTag_L0.30"]})
    csv(out, d, "figS2_heading_bound")
    fig, ax = plt.subplots(figsize=(COL1, 2.1))
    ax.plot(out.rho_m, out.DualLP_pos10cm_deg, "-o", ms=3, color=RED, label="Dual-LP (this work)")
    ax.plot(out.rho_m, out.TagPDoA_AoA2p4_pos10cm_deg, "-^", ms=3, color=DGREY, label=r"Tag PDoA, $\sigma_{\mathrm{AoA}}=2.4^\circ$")
    ax.plot(out.rho_m, out.TwoTags_L0p16_deg, "-s", ms=3, color=GREY, label="Two tags, $L=0.16$ m")
    ax.set_yscale("log"); ax.set_ylim(1, 300); ax.set_xlim(0.2, 3.05)
    ax.set_xlabel(r"Horizontal distance to the anchor $\rho$ (m)"); ax.set_ylabel("Heading bound (deg)")
    ax.legend(loc="upper right", ncol=1, fontsize=6.5)
    save(fig, d, "figS2_heading_bound")


for fn in (fig3, fig4, fig5, fig6_table2, fig7, table1, table3, figS1, figS2):
    fn(); print("wrote", fn.__name__)
(OUT / "check_numbers.txt").write_text(
    "Numbers of dualLP_heading_interim_20261211_ko_2p.pdf recomputed from sources/ (OK = within tolerance)\n" + "\n".join(CHECK) + "\n",
    encoding="utf-8")
print("\n".join(CHECK))
