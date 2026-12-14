"""Antenna figures for Paper 1 (AWPL): S-parameters of the dual-LP antenna (#1-#8) and 6.5 GHz radiation patterns.
usage: python -I make_ant_figs.py <raw dir: s2p/, pattern/, ffd/ (.ffd or .ffd.xz)> <out dir>
Chamber labels: port 1 = A = +45 deg, port 2 = B = -45 deg. HFSS LP_+45 <-> A, LP_-45 <-> B.
Patterns are normalized to the measured (or HFSS) boresight co-pol value; absolute gain is not used.
LP_45_PORT2_PH=0_X (same horn angle as the co-pol file) is left out."""
import sys, json
from pathlib import Path
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

RAW, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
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
RED, BLUE, GREY, LGREY = "#C00000", "#1F4E9A", "#7F7F7F", "#BFBFBF"
DASH = (0, (4.5, 1.8))
BAND = (6.24, 6.74)
F0 = 6.5


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf"); fig.savefig(OUT / f"{name}.png", dpi=600); plt.close(fig)


# ---------------- S-parameters ----------------
def read_s2p(f):
    rows = []; fmt = None
    for l in open(f, errors="replace"):
        l = l.strip()
        if not l or l.startswith("!"):
            continue
        if l.startswith("#"):
            fmt = l.upper().split(); continue
        rows.append([float(x) for x in l.split()])
    assert fmt is not None and "RI" in fmt and "HZ" in fmt
    A = np.array(rows); S = A[:, 1::2] + 1j * A[:, 2::2]
    return A[:, 0] / 1e9, 20 * np.log10(np.abs(S))          # S11, S21, S12, S22


SP = {i: read_s2p(RAW / "s2p" / f"LP_{i}.s2p") for i in range(1, 9)}
f = SP[1][0]; assert all(np.allclose(SP[i][0], f) for i in SP)
inb = (f >= BAND[0]) & (f <= BAND[1])
st = {}
for i, (_, d) in SP.items():
    st[i] = dict(S11_worst=d[inb, 0].max(), S22_worst=d[inb, 3].max(), iso_worst=-d[inb, 1].max(), iso_best=-d[inb, 1].min())
# representative sample: closest to the across-sample median of the three band worst values
med = {k: np.median([st[i][k] for i in st]) for k in ("S11_worst", "S22_worst", "iso_worst")}
rep = min(st, key=lambda i: sum((st[i][k] - med[k]) ** 2 for k in med))

fig, ax = plt.subplots(figsize=(COL1, 2.2))
w = (f >= 6.0) & (f <= 7.0)
ax.axvspan(*BAND, color="#f2f2f2", lw=0, zorder=0)
for i in SP:
    if i == rep:
        continue
    d = SP[i][1]
    ax.plot(f[w], d[w, 0], color=RED, lw=0.4, alpha=0.35)
    ax.plot(f[w], d[w, 3], color=BLUE, lw=0.4, alpha=0.35)
    ax.plot(f[w], d[w, 1], color=GREY, lw=0.4, alpha=0.45)
d = SP[rep][1]
ax.plot(f[w], d[w, 0], color=RED, lw=1.2, label=r"$|S_{11}|$ (port A, $+45^\circ$)")
ax.plot(f[w], d[w, 3], color=BLUE, lw=1.2, ls=DASH, label=r"$|S_{22}|$ (port B, $-45^\circ$)")
ax.plot(f[w], d[w, 1], color="k", lw=1.2, label=r"$|S_{21}|$")
ax.axhline(-10, color=GREY, lw=0.5, ls=":")
ax.set_xlim(6.0, 7.0); ax.set_ylim(-30, 0)
ax.set_xlabel("Frequency (GHz)"); ax.set_ylabel("Magnitude (dB)")
ax.legend(loc="lower center", ncol=2, fontsize=6.8, columnspacing=1.0, handlelength=1.8, bbox_to_anchor=(0.5, -0.02))
save(fig, "fig_ant_sparam")

# ---------------- measured patterns ----------------
def read_pat(name):
    R = []
    for l in open(RAW / "pattern" / name, errors="replace"):
        p = [x.strip() for x in l.split(",")]
        if len(p) == 5:
            try:
                R.append([float(x) for x in p])
            except ValueError:
                pass
    A = np.array(R); fr = np.unique(A[:, 0]); th = np.unique(A[:, 2])
    M = np.full((len(fr), len(th)), np.nan)
    for r in A:
        M[np.searchsorted(fr, r[0]), np.searchsorted(th, r[2])] = r[3]
    return fr, th, M


# chamber: port1 = A (+45), port2 = B (-45). rotation 45 / 315 = antenna rotation angle.
# MSK 2026-12-14: file-name rotation labels 45 and 315 are swapped; LP_45_* files are rotation 315 and vice versa
MEAS = {
    ("A", "315"): ("LP_45_PORT1_PH=90_CO.txt", "LP_45_PORT1_PH=0_X.txt"),
    ("A", "45"): ("LP_315_PORT1_PH=0_CO.txt", "LP_315_PORT1_PH=90.txt"),
    ("B", "315"): ("LP_45_PORT2_PH=0_CO2.txt", "LP_45_PORT2_PH=90_X.txt"),
    ("B", "45"): ("LP_315_PORT2_PH=90_CO.txt", "LP_315_PORT2_PH=0_X.txt"),
}
fr, th, _ = read_pat(MEAS[("A", "315")][0]); k0 = int(np.argmin(np.abs(fr - F0))); i0 = int(np.where(th == 0)[0][0])
assert abs(fr[k0] - F0) < 1e-6
meas = {}
for key, (cf, xf) in MEAS.items():
    _, thc, C = read_pat(cf); _, thx, X = read_pat(xf); assert np.array_equal(thc, th) and np.array_equal(thx, th)
    ref = C[k0, i0]
    meas[key] = (C[k0] - ref, X[k0] - ref, C, X)

# ---------------- HFSS ffd ----------------
def read_ffd(path):
    path = Path(path)
    if not path.exists() and path.with_name(path.name + ".xz").exists():
        import lzma; txt = lzma.open(path.with_name(path.name + ".xz"), "rt").read()
    else:
        txt = open(path).read()
    L = txt.split("\n"); t0, t1, nt = map(float, L[0].split()); p0, p1, npp = map(float, L[1].split())
    nt, npp = int(nt), int(npp); nf = int(L[2].split()[1]); i = 3; F = []; E = []
    for _ in range(nf):
        F.append(float(L[i].split()[1]) / 1e9); i += 1
        E.append(np.loadtxt(L[i:i + nt * npp])); i += nt * npp
    return np.array(F), np.linspace(t0, t1, nt), np.linspace(p0, p1, npp), E


def ffd_cuts(path, sign):
    F, tht, ph, E = read_ffd(path); k = int(np.argmin(np.abs(F - F0))); A = E[k]
    Et = (A[:, 0] + 1j * A[:, 1]).reshape(len(tht), len(ph)); Ep = (A[:, 2] + 1j * A[:, 3]).reshape(len(tht), len(ph))
    P = np.deg2rad(ph)[None, :]; Ex = Et * np.cos(P) - Ep * np.sin(P); Ey = Et * np.sin(P) + Ep * np.cos(P)
    co = (Ex + sign * Ey) / np.sqrt(2); x = (Ex - sign * Ey) / np.sqrt(2)
    ref = 20 * np.log10(np.abs(co[0, 0])); out = {}
    for pc in (45, 135):
        i1 = int(np.argmin(np.abs(ph - pc))); i2 = int(np.argmin(np.abs(ph - (pc - 180))))
        t = np.r_[-tht[::-1][:-1], tht]
        c = np.r_[np.abs(co[::-1, i2])[:-1], np.abs(co[:, i1])]; xx = np.r_[np.abs(x[::-1, i2])[:-1], np.abs(x[:, i1])]
        m = np.abs(t) <= 90
        out[pc] = (t[m], 20 * np.log10(c[m]) - ref, 20 * np.log10(xx[m]) - ref)
    return F[k], out


fA, HA = ffd_cuts(RAW / "ffd" / "LP_p45.ffd", +1)
fB, HB = ffd_cuts(RAW / "ffd" / "LP_m45.ffd", -1)
assert abs(fA - F0) < 1e-6 and abs(fB - F0) < 1e-6
HF = {"A": HA, "B": HB}

# the two rotations are orthogonal cut planes: assign (rot45, rot315) -> (phi 45, 135) or (135, 45), one choice for both
# ports, by the smaller summed co+cross RMS difference within |theta| <= 60
# co + cross RMS (dB, floored at -40 dB); co alone is weakly separating, cross-pol shape decides
def _r(a, b, m): return float(np.sqrt(np.nanmean((np.clip(a[m], -40, None) - np.clip(b[m], -40, None)) ** 2)))
RMS = {}
for (p, rot), (co, xp, _, _) in meas.items():
    for pc, (t, hc, hx) in HF[p].items():
        m = np.abs(th) <= 60
        RMS[(p, rot, pc)] = _r(co, np.interp(th, t, hc), m) + _r(xp, np.interp(th, t, hx), m)
opts = {"rot45-phi45": {"45": 45, "315": 135}, "rot45-phi135": {"45": 135, "315": 45}}
tot = {k: sum(RMS[(p, r, v[r])] for p in ("A", "B") for r in ("45", "315")) for k, v in opts.items()}
best = min(tot, key=tot.get)
match = {(p, r): (opts[best][r], {str(pc): round(RMS[(p, r, pc)], 2) for pc in (45, 135)}) for p in ("A", "B") for r in ("45", "315")}
print("plane assignment", best, {k: round(v, 2) for k, v in tot.items()})


def hpbw(t, g):
    ok = g >= np.nanmax(g) - 3
    return float(t[ok].max() - t[ok].min())


fig, axs = plt.subplots(2, 2, figsize=(COL1, 3.2), sharex=True, sharey=True)
summary = {"plane_assignment": best, "plane_rms_total": {k: round(v, 2) for k, v in tot.items()}, "freq_GHz": F0, "rep_sample": rep, "sparam_per_sample": {str(i): {k: round(float(v), 2) for k, v in st[i].items()} for i in st},
           "pattern": {}}
for r, p in enumerate(("A", "B")):
    for c, rot in enumerate(("45", "315")):
        ax = axs[r, c]; co, xp, C, X = meas[(p, rot)]; pc, rms = match[(p, rot)]; t, hc, hx = HF[p][pc]
        ax.plot(th, co, color=RED if p == "A" else BLUE, lw=1.1, label="Meas. co")
        ax.plot(th, xp, color=RED if p == "A" else BLUE, lw=0.7, alpha=0.6, label="Meas. cross")
        ax.plot(t, hc, color="k", lw=0.9, ls=DASH, label="HFSS co")
        ax.plot(t, hx, color=GREY, lw=0.7, ls=DASH, label="HFSS cross")
        ax.set_xlim(-90, 90); ax.set_ylim(-40, 5); ax.set_xticks([-60, -30, 0, 30, 60]); ax.set_yticks([-40, -30, -20, -10, 0])
        sign = "+" if p == "A" else "-"
        ax.set_title(f"Port {p} (${sign}45^\\circ$), rotation {rot}$^\\circ$", fontsize=7, pad=2)
        if r == 1:
            ax.set_xlabel(r"$\theta$ (deg)")
        if c == 0:
            ax.set_ylabel("Normalized (dB)")
        W = np.abs(th) <= 30
        summary["pattern"][f"{p}_rot{rot}"] = dict(
            hfss_plane_phi=pc, rms_vs_hfss_plane=rms,
            xpd_boresight_dB=round(float(co[i0] - xp[i0]), 1), xpd_min_abs_theta_le30_dB=round(float(np.nanmin(co[W] - xp[W])), 1),
            hpbw_meas_deg=hpbw(th, co), hpbw_hfss_deg=hpbw(t, hc),
            xpd_boresight_hfss_dB=round(float(hc[np.argmin(np.abs(t))] - hx[np.argmin(np.abs(t))]), 1))
from matplotlib.lines import Line2D
h = [Line2D([], [], color="#404040", lw=1.1), Line2D([], [], color="#404040", lw=0.7, alpha=0.6),
     Line2D([], [], color="k", lw=0.9, ls=DASH), Line2D([], [], color=GREY, lw=0.7, ls=DASH)]
l = ["Meas. co", "Meas. cross", "HFSS co", "HFSS cross"]
fig.subplots_adjust(hspace=0.28, wspace=0.08, top=0.86)
fig.legend(h, l, loc="upper center", ncol=4, fontsize=6.6, bbox_to_anchor=(0.53, 0.985), handlelength=1.8, columnspacing=0.9)
save(fig, "fig_ant_pattern_6p5GHz")
json.dump(summary, open(OUT / "ant_fig_summary.json", "w"), indent=1)
print(json.dumps(summary, indent=1))
