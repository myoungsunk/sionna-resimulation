# cell 21 | run run_fcx4386mm62jk0kc726a7dvmna | status succeeded | admitted 2026-12-07T09:33:50.862Z
# nadir에서 A/B 포트 CIR 공통 시간축 overlay 그림
# group: CIR 디코딩과 두 포트 CIR overlay (nadir)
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
import numpy as np, matplotlib as mpl, matplotlib.pyplot as plt
apply_figure_style(frame="boxed", sizes=(8, 8, 7))
mpl.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
                     "mathtext.fontset": "stix", "xtick.direction": "in", "ytick.direction": "in",
                     "xtick.top": True, "ytick.right": True, "savefig.dpi": 600})
# Methods:
# 1. Raw tag CIR captures (992 complex taps, 1.0016 ns/tap) of the nadir station attempt at three headings were decoded from tag_raw.rfb5.
# 2. Each tap was divided by the preamble accumulation count and expressed as 20log10(|h|/N) - 113.77 dB (no high-power correction).
# 3. Each CIR was band-limited-interpolated 16x and placed on a common time axis using the receive timestamps: tap time = (tap - first-path index) x 1.0016 ns, plus the B-minus-A arrival offset.
# 4. The B-minus-A offset uses the A-B-A / B-A-B probe timestamps, with the outer two probes interpolated to the middle probe's transmit time to remove clock drift.
# 5. Time zero is the stronger port's leading-edge detection in each transaction; curves are the power mean over all probes of a port, triangles the median leading-edge detection of each port.
d = np.load(os.environ.get("CS_WORKDIR", ".") + "/.cache/cir_overlay.npz")
tg = d["tg"]; BLUE, ORANGE = "#0072B2", "#D55E00"
heads = [(0, r"$\psi=0^\circ$ (A co-pol)"), (40, r"$\psi=40^\circ$ (similar power)"), (90, r"$\psi=90^\circ$ (B co-pol)")]
fig, axs = plt.subplots(3, 1, figsize=(3.5, 4.6), sharex=True, sharey=True)
for ax, (hd, lab), let in zip(axs, heads, "abc"):
    dBA = np.median(d[f"dBA_{hd}"])
    fpA = np.median([d[f"P{p}_{hd}"].mean(0)[(tg > 1) & (tg < 4)].max() for p in "A"])
    strongA = d[f"PA_{hd}"].mean(0).max() >= d[f"PB_{hd}"].mean(0).max() if hd != 40 else False
    marks = {"A": 0.0 if hd == 0 else -dBA, "B": dBA if hd == 0 else 0.0}
    for p, c, ls in (("A", BLUE, "-"), ("B", ORANGE, "--")):
        db = 10 * np.log10(d[f"P{p}_{hd}"].mean(0)) - 113.77
        ax.plot(tg, db, color=c, ls=ls, lw=1.1, label=f"port {p}")
        ax.plot(marks[p], np.interp(marks[p], tg, db), marker="v", ms=4, color=c, mfc="white", mew=0.9, ls="none", zorder=5)
    ax.text(0.97, 0.90, lab, transform=ax.transAxes, ha="right", va="top")
    ax.grid(True, color="0.85", lw=0.4); ax.set_xlim(-4, 14); ax.set_ylim(-132, -84)
    ax.set_yticks([-130, -120, -110, -100, -90])
    panel_letter(ax, let, dx=-0.17, dy=0.98)
axs[1].set_ylabel("CIR tap power (dBm, uncorrected)")
axs[2].set_xlabel("Time relative to stronger-port leading edge (ns)")
axs[0].legend(loc="lower right", ncol=2, handlelength=2.2, columnspacing=1.0, borderaxespad=0.3)
fig.subplots_adjust(hspace=0.08)
fig.savefig("Fig_cir_overlay_nadir.png")
print(render_check(fig, final_width_in=3.5, min_pt=7))
plt.close(fig)

