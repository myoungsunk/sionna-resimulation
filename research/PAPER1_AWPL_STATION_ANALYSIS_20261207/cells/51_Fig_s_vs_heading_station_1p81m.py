# cell 48 | run run_7q74j2vgh0q99x7njctkf3s826 | status succeeded | admitted 2026-12-07T13:16:31.422Z
# Fig. 4(a): 한 station에서 ideal·practical 모델·simulation·측정을 한 그래프에
# group: 표 vs 3변수 모델 전이 시험, Fig. 4(a) 초안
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
# 1. Station 1.81 m from the point below the anchor (R5 sweep, campaign_p013/P006), the station outside the saturated zone where the fitted parameters of measurement and ray tracing agree best.
# 2. Measured s: mean over the transactions of each heading of s = tanh(D ln10/20), D the first-path power difference of ports A and B in dB.
# 3. Simulated s: ray tracing of the measured corridor at the same poses (TX0, receive ports exchanged), with the same first-path processing as the measurement (Hann window, 4x zero-padded inverse FFT, 30 % leading edge).
# 4. Practical model: s0 + eta cos 2(psi - psi0) fitted by least squares to the measured points.
# 5. Ideal model: cos 2 psi (perfect discrimination, equal gains, + port aligned with the anchor polarization at zero heading).
wd = os.environ.get("CS_WORKDIR", ".") + "/.cache"; m = pd.read_csv(wd + "/rt_meas_matched_fp.csv")
g = m[m.attempt == "R5/campaign_p013/P006"].sort_values("psi_deg"); psi = g.psi_deg.values; sm = g.s_meas.values; ss = g["new RT, first path, full"].values
ph = np.deg2rad(psi); A = np.c_[np.ones_like(ph), np.cos(2*ph), np.sin(2*ph)]; c = np.linalg.lstsq(A, sm, rcond=None)[0]
s0, eta, psi0 = c[0], np.hypot(c[1], c[2]), np.rad2deg(np.arctan2(c[2], c[1]))/2; res = sm - A@c
cs = np.linalg.lstsq(A, ss, rcond=None)[0]
print("station dx %.3f m, n %d; practical fit: s0 %+.3f, eta %.3f, psi0 %+.1f deg, R2 %.3f, residual rms %.3f" % (g.dx.median(), len(g), s0, eta, psi0, 1 - res.var()/sm.var(), res.std()))
print("simulation fit: s0 %+.3f, eta %.3f, psi0 %+.1f deg; rms meas-sim %.3f, meas-ideal %.3f, meas-practical %.3f; corr meas-sim %.3f" % (cs[0], np.hypot(cs[1], cs[2]), np.rad2deg(np.arctan2(cs[2], cs[1]))/2, np.sqrt(((sm-ss)**2).mean()), np.sqrt(((sm-np.cos(2*ph))**2).mean()), np.sqrt((res**2).mean()), np.corrcoef(sm, ss)[0, 1]))
GREEN, BLUE = "#009E73", "#0072B2"; pp = np.linspace(0, 360, 721); pr = np.deg2rad(pp)
fig, ax = plt.subplots(figsize=(3.5, 2.55))
ax.axhline(0, color="0.6", lw=0.5, ls=":")
ax.plot(pp, np.cos(2*pr), color="0.55", ls="--", lw=1.0, label="Ideal, (3)")
ax.plot(pp, s0 + eta*np.cos(2*np.deg2rad(pp - psi0)), color="k", lw=1.2, label="Practical, (4)")
ax.plot(psi, ss, "o", ms=3.0, mfc="white", mec=BLUE, mew=0.9, label="Simulated")
ax.plot(psi, sm, "D", ms=3.2, color=GREEN, mec="none", label="Measured")
ax.set_xlim(0, 360); ax.set_xticks([0, 90, 180, 270, 360]); ax.set_ylim(-1.12, 1.12); ax.set_yticks([-1, -0.5, 0, 0.5, 1])
ax.set_xlabel(r"Robot heading $\psi$ (deg)"); ax.set_ylabel(r"Normalized power difference $s$"); ax.grid(True, color="0.88", lw=0.4)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, handlelength=1.5, columnspacing=0.9, handletextpad=0.4, borderaxespad=0.2)
fig.tight_layout()
fig.savefig("Fig_s_vs_heading_station_1p81m.png"); print(render_check(fig, final_width_in=3.5, min_pt=7)); plt.close(fig)

