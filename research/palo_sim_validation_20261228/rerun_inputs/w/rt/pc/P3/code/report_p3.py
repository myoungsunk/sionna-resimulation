"""Summary tables (a)-(e) and figures from distortion_all.csv.gz."""
import sys
import numpy as np, pandas as pd, matplotlib
sys.stdout.reconfigure(encoding="utf-8")
matplotlib.use("Agg"); import matplotlib.pyplot as plt
import p3lib as L
RUNS, FIG = L.P3 / "runs", L.P3 / "figures"
C = dict(metal="#257de0", concrete="#f47230", plasterboard="#00b894"); INK, INK2 = "#191919", "#666666"
KO = dict(metal="금속", concrete="콘크리트", plasterboard="석고보드", floor="바닥형", wall="벽형")
plt.rcParams.update({"font.family": "Malgun Gothic", "axes.unicode_minus": False, "font.size": 10, "axes.edgecolor": "#c2c2c2",
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "axes.grid": True, "grid.color": "#e7e7e7",
    "grid.linewidth": .8, "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2, "legend.frameon": False, "axes.titlelocation": "left"})
d = pd.read_csv(RUNS / "distortion_all.csv.gz")
d["stable"] = (d.eta >= .1) & (d.eta_los >= .1)
rms = lambda x: float(np.sqrt(np.mean(np.square(x)))) if len(x) else np.nan


def collapse(g):
    """One condition over the 16 synthesized phases."""
    ok = g[g.stable]
    e = np.array([(g.db**2).mean(), (g.dC**2).mean() / 2, (g.dT**2).mean() / 2, (g.du_rms**2).mean()])
    v = "대비" if e[1] > 2 * e[2] else "위상" if e[2] > 2 * e[1] else "비슷함"
    return pd.Series(dict(db_rms=rms(g.db), deta_mean=g.deta.mean(), deta_rms=rms(g.deta), dpsi_mean=ok.dpsi0.mean(), dpsi_rms=rms(ok.dpsi0),
        dpsi_max=ok.dpsi0.abs().max(), deta_max=g.deta.abs().max(), db_max=g.db.abs().max(), du_rms=rms(g.du_rms), ds_rms=rms(g.ds_rms), ds_max=g.ds_rms.max(),
        n_unstable=int((~g.stable).sum()), late=g.late_frac.mean(), mid_dpsi_rms=rms(g[g.mid_eta >= .1].mid_dpsi0), mid_deta_rms=rms(g.mid_deta), mid_ds_rms=rms(g.mid_ds_rms),
        inc_dpsi_rms=rms(g.inc_dpsi0), inc_ds_rms=rms(g.inc_ds_rms), share_b=e[0] / e.sum(), share_C=e[1] / e.sum(), share_T=e[2] / e.sum(), share_u=e[3] / e.sum(), verdict=v))


ID = ["cond", "group", "geom", "material", "r", "phi", "tau_ns", "rho_nat", "eta_los", "psi0_los", "eta_refl", "dpsi_refl"]
c = d[d.kind.isin(["nat", "rho0.3", "sweep"])].groupby(ID + ["kind", "rho"], dropna=False)[list(d.columns)].apply(collapse).reset_index()
c.to_csv(RUNS / "condition_summary.csv", index=False, float_format="%.6g")
main = c[c.group == "main"]; nat, eq, sw = (main[main.kind == k] for k in ("nat", "rho0.3", "sweep"))
Q = lambda x: x.quantile([.25, .5, .75]).to_numpy()
save = lambda t, n: (t.to_csv(RUNS / n, index=False, float_format="%.4g"), print("\n##", n, "\n", t.to_string(index=False, float_format=lambda v: "%.3g" % v)))
med = ["dpsi_rms", "dpsi_max", "deta_rms", "deta_mean", "db_rms", "du_rms", "ds_rms"]
# (a)
a = sw.groupby(["geom", "material", "tau_ns", "rho"])[med + ["late"]].median().reset_index()
a["n_unstable"] = sw.groupby(["geom", "material", "tau_ns", "rho"]).n_unstable.sum().to_numpy(); a["n_total"] = 256
a.to_csv(RUNS / "table_a_ratio.csv", index=False, float_format="%.4g")
print(a[(a.material == "metal") & a.tau_ns.isin([.4, 1.2, 2, 6])].to_string(index=False, float_format=lambda v: "%.3g" % v))
# (b)
b = pd.concat([x.assign(level=k).groupby(["level", "geom", "material", "tau_ns"])[med + ["rho_nat", "mid_dpsi_rms", "mid_ds_rms", "inc_ds_rms", "late"]].median().reset_index() for k, x in (("nat", nat), ("rho0.3", eq))])
b.to_csv(RUNS / "table_b_delay.csv", index=False, float_format="%.4g")
print(b[b.material == "metal"].to_string(index=False, float_format=lambda v: "%.3g" % v))
bound = []
for (k, g, m, r, p), x in main[main.kind != "sweep"].sort_values("tau_ns").groupby(["kind", "geom", "material", "r", "phi"]):
    bad = x[x.ds_max >= .01].tau_ns
    after = x[x.tau_ns > (bad.max() if len(bad) else 0)].tau_ns
    bound.append(dict(kind=k, geom=g, material=m, r=r, phi=p, tau_sep_ns=after.min() if len(after) else np.inf))
bound = pd.DataFrame(bound); bound.to_csv(RUNS / "separation_boundary.csv", index=False)
t = bound.groupby(["kind", "geom", "material"]).tau_sep_ns.agg(["min", "median", "max", lambda x: int(np.isinf(x).sum())]).reset_index(); t.columns = [*t.columns[:-1], "n_never"]; save(t, "table_b_boundary.csv")
# (c)
f = d[(d.group == "fine") & (d.kind == "rt")].copy(); f["tau0"] = np.select([f.tau_ns < 1, f.tau_ns < 1.5], [.6, 1.2], 1.8); f = f.sort_values("cond"); f["k"] = f.groupby(["geom", "r", "tau0"]).cumcount()
y = d[(d.group == "fine") & (d.kind == "synth")].copy(); y["tau0"] = y.tau_ns.round(1); y["k"] = (-y.beta / 22.5).round().astype(int)
assert len(f) == len(y) == 384
j = f.merge(y, on=["geom", "r", "tau0", "k"], suffixes=("", "_syn")); assert len(j) == 384
pp = lambda x: (x.max() - x.min()) / 2
cc = j.groupby(["geom", "r", "tau0"]).agg(rho=("rho_nat", "first"), dpsi_amp=("dpsi0", pp), dpsi_amp_syn=("dpsi0_syn", pp), dpsi_mean=("dpsi0", "mean"), deta_amp=("deta", pp), deta_amp_syn=("deta_syn", pp), deta_mean=("deta", "mean"), db_amp=("db", pp), du_max=("du_rms", "max"), unstable=("stable", lambda x: int((~x).sum()))).reset_index(); save(cc, "table_c_phase.csv")
print("synth-vs-RT rms: dpsi", rms(j.dpsi0 - j.dpsi0_syn), "deta", rms(j.deta - j.deta_syn), "max dpsi", (j.dpsi0 - j.dpsi0_syn).abs().max())
# (d)
near = lambda x: x[x.tau_ns <= 1.0]
dd = pd.concat([near(x).assign(level=k).groupby(["level", "geom", "material"])[["rho_nat"] + med + ["share_b", "share_C", "share_T", "share_u"]].median().reset_index() for k, x in (("nat", nat), ("rho0.3", eq))]); save(dd, "table_d_material.csv")
dr = near(eq).groupby(["geom", "material", "r"])[["dpsi_refl", "eta_refl", "dpsi_rms", "deta_rms", "du_rms", "ds_rms"]].median().reset_index(); save(dr, "table_d_material_r.csv")
# (e)
nat = nat.assign(band=pd.cut(nat.tau_ns, [0, 1, 1.5, 10], labels=["≤1.0", "1.1–1.5", ">1.5"]))
nat["sig"] = nat.ds_rms >= .01
e1 = nat[nat.sig].groupby(["geom", "material", "band"], observed=True).agg(n=("cond", "size"), n_contrast=("verdict", lambda x: (x == "대비").sum()), n_phase=("verdict", lambda x: (x == "위상").sum()), n_similar=("verdict", lambda x: (x == "비슷함").sum()), share_b=("share_b", "median"), share_C=("share_C", "median"), share_T=("share_T", "median"), share_u=("share_u", "median")).reset_index(); save(e1, "table_e_type.csv")
e2 = nat[nat.sig & (nat.tau_ns <= 1.5)].groupby(["geom", "r", "phi"]).agg(n=("cond", "size"), n_contrast=("verdict", lambda x: (x == "대비").sum()), n_phase=("verdict", lambda x: (x == "위상").sum()), n_similar=("verdict", lambda x: (x == "비슷함").sum()), share_b=("share_b", "median"), share_C=("share_C", "median"), share_T=("share_T", "median"), share_u=("share_u", "median")).reset_index(); save(e2, "table_e_type_position.csv")
f6 = c[c.group == "f6dim"]; save(f6[["geom", "material", "r", "tau_ns", "rho_nat"] + med + ["n_unstable", "verdict"]], "table_f6dim.csv")
print("unstable phases nat:", int(nat.n_unstable.sum()), "of", 16 * len(nat), "| n sig", int(nat.sig.sum()), "of", len(nat))


def panel(ax, x, y, data, color, label, band=True, ls="-"):
    q = data.groupby(x)[y].quantile([.25, .5, .75]).unstack()
    ax.plot(q.index, q[.5], color=color, label=label, ls=ls)
    if band: ax.fill_between(q.index, q[.25], q[.75], color=color, alpha=.12, lw=0)


def finish(fig, ax, name, title, sub):
    ax.flat[-1 if ax.size == 2 else 0].legend(fontsize=9, loc="center right" if ax.size == 2 else "best"); fig.suptitle(title, x=.01, ha="left", fontsize=13, fontweight="bold"); h = fig.get_figheight(); fig.text(.01, 1 - .56 / h, sub, color=INK2, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 1 - .6 / h)); fig.savefig(FIG / name, dpi=150); plt.close(fig)


COL = ("#257de0", "#f47230", "#00b894", "#f2a600")
fig, ax = plt.subplots(2, 2, figsize=(10.5, 7.5), sharex=True)
for i, g in enumerate(("floor", "wall")):
    for k, tau in enumerate((.4, 1.2, 1.6, 3.0)):
        x = sw[(sw.geom == g) & (sw.material == "metal") & (sw.tau_ns == tau)]
        panel(ax[0, i], "rho", "dpsi_rms", x, COL[k], f"τ = {tau} ns", tau in (.4,)); panel(ax[1, i], "rho", "deta_rms", x, COL[k], f"τ = {tau} ns", tau in (.4,))
    ax[0, i].set_title(KO[g]); ax[1, i].set_xlabel("반사파 상대 크기 ρ"); ax[0, i].set_xscale("log")
    ax[0, i].set_xticks([.05, .1, .3, 1, 3], ["0.05", "0.1", "0.3", "1", "3"]); ax[0, i].minorticks_off()
ax[0, 0].set_ylabel("|δψ0| (°), 위상 16개 RMS"); ax[1, 0].set_ylabel("|δη|, 위상 16개 RMS")
finish(fig, ax, "fig_a_ratio.png", "(a) 반사파 크기와 왜곡", "금속, 위치 16곳의 중앙값. 음영은 τ = 0.4 ns의 사분위 범위. 크기와 위상은 합성")
fig, ax = plt.subplots(2, 2, figsize=(10.5, 7.5), sharex=True)
for i, g in enumerate(("floor", "wall")):
    for m in C:
        x = eq[(eq.geom == g) & (eq.material == m) & (eq.tau_ns <= 4)]
        panel(ax[0, i], "tau_ns", "dpsi_rms", x, C[m], KO[m], m == "metal"); panel(ax[1, i], "tau_ns", "ds_max", x, C[m], KO[m], m == "metal")
    ax[1, i].axhline(.01, color=INK2, lw=1, ls="--"); ax[1, i].set_yscale("log"); ax[1, i].yaxis.set_major_formatter(lambda v, _: "%g" % v); ax[0, i].set_title(KO[g]); ax[1, i].set_xlabel("직접파 대비 지연 차 τ (ns)")
ax[1, 0].text(4, .0105, "분리 기준 0.01", ha="right", va="bottom", fontsize=9, color=INK2)
ax[0, 0].set_ylabel("|δψ0| (°), 위상 16개 RMS"); ax[1, 0].set_ylabel("RMS(Δs), 최악 위상")
finish(fig, ax, "fig_b_delay.png", "(b) 지연 차와 왜곡 (ρ = 0.3으로 고정)", "위치 16곳의 중앙값, 음영은 금속의 사분위 범위. 크기와 위상은 합성")
fig, ax = plt.subplots(2, 2, figsize=(10.5, 7.5), sharex=True)
for i, g in enumerate(("floor", "wall")):
    for k, r in enumerate((.3, 1, 2, 3)):
        x = j[(j.geom == g) & (j.r == r) & (j.tau0 == .6)].sort_values("k")
        for w, n in enumerate(("dpsi0", "deta")):  # lines: synthesized, dots: RT
            ax[w, i].plot(x.k * 22.5, x[n + "_syn"], color=COL[k], label=f"r = {r} m"); ax[w, i].plot(x.k * 22.5, x[n], "o", color=COL[k], ms=6, mec="white", mew=1)
    ax[0, i].set_title(KO[g]); ax[1, i].set_xlabel("지연 미세 변화로 생긴 위상 (°)"); ax[1, i].set_xticks(range(0, 361, 90))
ax[0, 0].set_ylabel("δψ0 (°)"); ax[1, 0].set_ylabel("δη")
finish(fig, ax, "fig_c_phase.png", "(c) 상대 위상 한 바퀴 (금속, φ = 0°, τ 약 0.6 ns)", "점: 평면을 실제로 옮긴 RT, 선: 한 RT 결과에 위상을 합성")
fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.6), sharey=True); lab = ["오프셋 δb", "대비 δC", "위상 δT", "형상 Δu"]
for i, g in enumerate(("floor", "wall")):
    left = np.zeros(3); x = near(nat[nat.geom == g]).groupby("material")[["share_b", "share_C", "share_T", "share_u"]].mean().loc[list(C)]
    for k, n in enumerate(x):
        ax[i].barh([KO[m] for m in C], x[n], left=left, color=COL[k], edgecolor="white", linewidth=2, label=lab[k], height=.55)
        for q, v in enumerate(x[n]):
            if v > .07: ax[i].text(left[q] + v / 2, q, f"{v:.0%}", ha="center", va="center", fontsize=9, color="#0b0b0b" if k == 3 else "white")
        left += x[n].to_numpy()
    ax[i].set_title(KO[g], pad=8); ax[i].grid(False); ax[i].set_xlim(0, 1); ax[i].set_xlabel("Δs 제곱평균에서 차지하는 몫")
ax[0].invert_yaxis(); h, l = ax[0].get_legend_handles_labels(); fig.legend(h, l, loc="upper right", ncol=4, fontsize=9, bbox_to_anchor=(.99, .97))
fig.suptitle("(d)(e) 왜곡의 구성", x=.01, ha="left", fontsize=13, fontweight="bold"); fig.text(.01, .87, "τ ≤ 1.0 ns, 재질 고유 크기(합성 없음), 위상만 16개 합성. 위치 16곳 평균", color=INK2, fontsize=9); fig.tight_layout(rect=(0, 0, 1, .88)); fig.savefig(FIG / "fig_d_shares.png", dpi=150); plt.close(fig)
fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.8), sharey=True)
for i, g in enumerate(("floor", "wall")):
    x = eq[(eq.geom == g) & (eq.material == "metal") & (eq.tau_ns <= 4)]
    for n, col, la in (("ds_rms", COL[0], "광대역 30% LE"), ("mid_ds_rms", COL[1], "단일 주파수, 간섭 항 포함"), ("inc_ds_rms", COL[2], "단일 주파수, 간섭 항 제외")):
        panel(ax[i], "tau_ns", n, x, col, la)
    ax[i].set_title(KO[g]); ax[i].set_xlabel("직접파 대비 지연 차 τ (ns)")
ax[0].set_ylabel("RMS(Δs), 위상 16개 RMS")
finish(fig, ax, "fig_f_single_freq.png", "단일 주파수 전력식과 광대역 30% LE", "금속, 위치 16곳의 중앙값과 사분위 범위. 크기(ρ = 0.3, 광대역 기준)와 위상은 합성. 단일 주파수는 6.5000 GHz".replace("6.5000", "%.4f" % (L.FREQ[L.MID] / 1e9)))

# Added after seeing the results (not in DESIGN.md): main-lobe minimum, first tap switching, small-shift check of the synthesized phase.
m = eq.groupby(["geom", "material", "tau_ns"]).ds_max.median().reset_index(); mm = []
for (g, k), x in m.groupby(["geom", "material"]):
    v = x.ds_max.to_numpy(); i = next(i for i in range(1, len(v) - 1) if v[i] <= v[i - 1] and v[i] < v[i + 1]) if any(v[1:] > v[:-1]) else -1
    mm.append(dict(geom=g, material=k, first_min_tau_ns=x.tau_ns.iloc[i], ds_max_at_min=v[i], later_peak=v[i:].max(), at_0p2ns=v[0]))
save(pd.DataFrame(mm), "extra_main_lobe.csv")
s = sw[sw.tau_ns == 6].groupby(["geom", "material", "rho"]).late.median().unstack("rho").reset_index(); save(s, "extra_tap_switch_tau6.csv")
j["e"] = j.dpsi0 - j.dpsi0_syn; print(j.groupby("k").e.apply(rms).round(3).to_dict())

# Added after the P3 audit: how the type verdict depends on the post-hoc RMS filter and on the factor of 2.
rows = []
for th in (0, .005, .01, .02, .05):
    for k in (1, 1.5, 2, 3):
        x = nat[nat.ds_rms >= th]; v = np.where(x.share_C > k * x.share_T, "contrast", np.where(x.share_T > k * x.share_C, "phase", "similar"))
        for g, m in (("wall", x.geom == "wall"), ("floor_pm45", (x.geom == "floor") & (x.phi.abs() == 45)), ("floor_0_90", (x.geom == "floor") & x.phi.isin([0, 90]))):
            rows.append(dict(rms_threshold=th, factor=k, group=g, n=int(m.sum())) | {t: float((v[m] == t).mean()) for t in ("contrast", "phase", "similar")})
save(pd.DataFrame(rows), "table_e_sensitivity.csv")
