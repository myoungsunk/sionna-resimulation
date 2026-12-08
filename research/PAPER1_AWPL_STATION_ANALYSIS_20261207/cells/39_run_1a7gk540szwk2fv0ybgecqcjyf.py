# cell 39 | run run_1a7gk540szwk2fv0ybgecqcjyf | status succeeded | admitted 2026-12-07T11:46:22.788Z
# 실제 트랙·anchor 둘레로 회전한 트랙·DR 트랙에 대한 range와 s 비교 그림 (station sweep 측정 기반)
# group: 회전 불변성 그림(range vs s), 2/3-변수 fit 잔차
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
# 1. The true track is the planned zigzag (Track 2) read off the layout drawing: vertices at (-2.88,-0.48), (-0.95,0.48), (1.03,-0.50), (2.96,0.46) m relative to the anchor, leg headings about +/-26 deg.
# 2. The rotated track is the true track turned 20 deg about the anchor's vertical axis (positions and heading).
# 3. The DR-only track starts at the true start and integrates the true motion with an assumed 10 deg initial heading error plus 0.1 deg/s gyro bias at 0.1 m/s.
# 4. Range along each track is the geometric distance to the anchor, antenna height difference 1.568 m; the band is the measured range spread of the station sweep (within-capture and heading-to-heading standard deviations combined, interpolated over stations).
# 5. s along each track is read from the measured station sweep (R5): pose-mean s interpolated over heading at the two nearest stations and then over the along-corridor position x; the lateral offset y is ignored. The band is the measured per-transaction standard deviation of s, interpolated the same way.
wd = os.environ.get("CS_WORKDIR", ".") + "/.cache"; pose = pd.read_csv(wd + "/eqcheck_pose.csv")
st = []
for nm, g in pose.groupby("new_name"):
    if len(g) < 24: continue
    g = g.sort_values("psi_deg"); st.append((g.dx.median(), g.psi_deg.values, g.s.values, g.sd_s.values))
st.sort(key=lambda t: t[0]); sx = np.array([t[0] for t in st])
def look(x, psi, k):
    out = np.empty(len(x))
    for i, (xi, pi) in enumerate(zip(x, psi)):
        j = int(np.clip(np.searchsorted(sx, xi), 1, len(sx) - 1)); a, b = st[j - 1], st[j]
        w = np.clip((xi - a[0])/(b[0] - a[0]), 0, 1) if b[0] > a[0] else 0.0
        out[i] = (1 - w)*np.interp(pi % 360, a[1], a[k], period=360) + w*np.interp(pi % 360, b[1], b[k], period=360)
    return out
try:
    cb = pd.read_csv(wd + "/capture_bias.csv"); cb = cb[~cb.rf_dir.str.contains("_R")]
    rs = cb.groupby("x").agg(w=("sd", "median"), h=("b", "std")).reset_index(); rs["tot"] = np.hypot(rs.w, rs.h); rs["dx"] = rs.x - 5.3586
    sig_r = lambda x: np.interp(x, rs.dx.values, rs.tot.values); print("range sigma along stations: median %.3f m (min %.3f, max %.3f)" % (rs.tot.median(), rs.tot.min(), rs.tot.max()))
except Exception as ex:
    print("range spread table not found, using 0.12 m:", ex); sig_r = lambda x: np.full(np.shape(x), 0.12)
H = 1.568; V = np.array([[-2.88, -0.48], [-0.95, 0.48], [1.03, -0.50], [2.96, 0.46]])
seg = np.diff(V, axis=0); L = np.hypot(seg[:, 0], seg[:, 1]); cum = np.r_[0, np.cumsum(L)]; d = np.arange(0, cum[-1], 0.02)
k = np.clip(np.searchsorted(cum, d, side="right") - 1, 0, len(L) - 1); f = (d - cum[k])/L[k]
P = V[k] + f[:, None]*seg[k]; psi = np.rad2deg(np.arctan2(seg[k, 1], seg[k, 0]))
al = np.deg2rad(20); R = np.array([[np.cos(al), -np.sin(al)], [np.sin(al), np.cos(al)]]); Pg = P@R.T; psig = psi + 20
v = 0.1; t = d/v; psid = psi + 10 + 0.1*t; step = np.r_[0, np.diff(d)]
Pd = V[0] + np.cumsum(np.c_[step*np.cos(np.deg2rad(psid)), step*np.sin(np.deg2rad(psid))], axis=0)
rng_ = lambda Q: np.sqrt(H**2 + (Q**2).sum(1))
r0, rg, rd = rng_(P), rng_(Pg), rng_(Pd)
s0, sg, sd = look(P[:, 0], psi, 2), look(Pg[:, 0], psig, 2), look(Pd[:, 0], psid, 2); ss = look(P[:, 0], psi, 3); sr = sig_r(P[:, 0])
print("track length %.2f m; max |range diff| true vs rotated %.4f m; DR vs true: max %.2f m" % (cum[-1], np.abs(r0 - rg).max(), np.abs(r0 - rd).max()))
print("s: mean |true - rotated| %.2f (in units of sigma_s: median %.1f); mean |true - DR| %.2f; sigma_s median %.3f" % (np.abs(s0 - sg).mean(), np.median(np.abs(s0 - sg)/ss), np.abs(s0 - sd).mean(), np.median(ss)))
BLUE, ORANGE, GREY = "#0072B2", "#D55E00", "0.45"
fig = plt.figure(figsize=(7.2, 4.7)); gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.05]); a = fig.add_subplot(gs[0, :]); b = fig.add_subplot(gs[1, 0]); c = fig.add_subplot(gs[1, 1])
xs_ = np.arange(-4.2, 4.21, 0.3); a.plot(xs_, 0*xs_, "-", color="0.6", lw=0.6, zorder=1); a.plot(xs_, 0*xs_, "o", ms=1.8, color="k", zorder=2)
th = np.linspace(0, 2*np.pi, 200); rr = np.hypot(*P[-1]); a.plot(rr*np.cos(th), rr*np.sin(th), color="0.75", ls=":", lw=0.7, zorder=1)
a.plot(Pg[:, 0], Pg[:, 1], color=GREY, ls="--", lw=1.3, label=r"rotated 20$^\circ$ about anchor"); a.plot(Pd[:, 0], Pd[:, 1], color=ORANGE, lw=1.3, label="DR only")
a.plot(P[:, 0], P[:, 1], color=BLUE, lw=1.6, label="true track"); a.plot(0, 0, "s", ms=5, color="#b8802c", zorder=5)
for Q, col in ((P, BLUE), (Pg, GREY), (Pd, ORANGE)): a.plot(*Q[-1], "o", ms=3.5, color=col, zorder=4)
a.plot(*P[0], "o", ms=3.5, color=BLUE, zorder=4); a.plot(*Pg[0], "o", ms=3.5, color=GREY, zorder=4)
a.text(0.08, -0.32, "anchor", ha="left", va="top"); a.text(-4.2, 0.12, "stations", ha="left", va="bottom")
a.set_aspect("equal"); a.set_xlim(-4.5, 4.5); a.set_ylim(-2.1, 2.3); a.set_xlabel(r"$x$ (m)"); a.set_ylabel(r"$y$ (m)")
a.set_title("Three candidate tracks: true, rotated about the anchor, and DR only"); a.legend(loc="upper left", ncol=3, handlelength=2.0, columnspacing=1.2, borderaxespad=0.3)
b.fill_between(d, r0 - sr, r0 + sr, color=BLUE, alpha=0.15, lw=0); b.plot(d, rd, color=ORANGE, lw=1.2); b.plot(d, rg, color=GREY, ls="--", lw=2.4); b.plot(d, r0, color=BLUE, lw=1.0)
b.set_ylabel("Range to anchor (m)"); b.set_title("Range: rotated track is identical to the true one")
c.fill_between(d, s0 - ss, s0 + ss, color=BLUE, alpha=0.15, lw=0); c.plot(d, sd, color=ORANGE, lw=1.2); c.plot(d, sg, color=GREY, ls="--", lw=1.3); c.plot(d, s0, color=BLUE, lw=1.3)
c.set_ylabel(r"$s$"); c.set_ylim(-1.1, 1.1); c.set_title(r"$s$: rotated and DR tracks separate from the true one")
for ax in (b, c): ax.set_xlim(0, cum[-1]); ax.set_xlabel("Distance travelled (m)"); ax.grid(True, color="0.88", lw=0.4)
for ax, Lt, dx_ in ((a, "a", -0.045), (b, "b", -0.12), (c, "c", -0.12)): panel_letter(ax, Lt, dx=dx_, dy=1.04)
fig.tight_layout(h_pad=0.8, w_pad=1.4)
fig.savefig("Fig_range_vs_s_rotation.png"); print(render_check(fig, final_width_in=7.2, min_pt=7)); plt.close(fig)

