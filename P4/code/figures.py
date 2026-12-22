"""P4 figures. Every map covers only the driven / planned lines, not the corridor plane."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.ticker import FuncFormatter, NullFormatter
import p4lib as P
R, F = P.P4 / "runs", P.P4 / "figures"
BLUE, ORANGE, GREEN, GRAY, INK2 = "#257de0", "#f47230", "#00b894", "#8a8a8a", "#666666"
plt.rcParams.update({"font.family": ["Malgun Gothic", "DejaVu Sans"], "axes.unicode_minus": False, "font.size": 10, "axes.edgecolor": "#c2c2c2", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": "#e7e7e7", "grid.linewidth": .8, "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2, "legend.frameon": False, "axes.titlelocation": "left", "axes.axisbelow": True, "mathtext.fontset": "dejavusans"})


def plain(fig):   # Malgun Gothic has no U+2212, so decade labels are written as plain numbers
    for a in fig.axes:
        for x in (a.xaxis, a.yaxis):
            if x.get_scale() == "log" and not isinstance(x.get_major_formatter(), matplotlib.ticker.FixedFormatter): x.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}")); x.set_minor_formatter(NullFormatter())


def save(fig, name, note):
    plain(fig)
    fig.text(.01, .005, note + "  |  TX0_swapped, RT 깊이 3·정반사+투과(회절·산란 없음)", fontsize=8, color=INK2); fig.tight_layout(rect=(0, .03, 1, 1)); fig.savefig(F / name, dpi=150); plt.close(fig)


g = pd.read_csv(R / "station_groups.csv"); fig, ax = plt.subplots(2, 2, figsize=(11, 6.4), sharex=True)
for a, (k, t) in zip(ax.flat, (("db", "δb"), ("deta", "δη"), ("dpsi0", "δψ0 (°)"), ("du_rms", "형상 왜곡 RMS(Δu)"))):
    for n, c, l in (("full", BLUE, "보관된 RT"), ("nodup", ORANGE, "중복 벽 경로 제거")):
        q = g[g.group == n].sort_values("dx_m"); a.plot(q.dx_m, q[k], color=c, marker="o", ms=4, lw=1.5, label=l)
    a.set_title(t); a.axhline(0, color="#c2c2c2", lw=1)
for a in ax[1]: a.set_xlabel("앵커로부터 dx (m)")
ax[0, 0].legend(); save(fig, "fig1_station_distortion.png", "중앙선 32위치, ψ 72방향 합성. 중앙선 전용 결과")

m = pd.read_csv(R / "pose_distortion.csv.gz"); m = m[m.set != "CENTER"]; po = pd.read_csv(R / "traj_poses.csv.gz"); LIM = "궤적 선 위의 값만 있다. 선 밖 복도 면은 계산되지 않았다"
fig, ax = plt.subplots(3, 1, figsize=(11, 9), sharex=True, sharey=True)
po["dn"] = abs(po.s_nodup - po.s_direct); po["df"] = abs(po.s_full - po.s_direct); po["he"] = abs(np.rad2deg((po.s_nodup - po.s_direct) / po.a_L4)); h = po[abs(po.a_L4) >= 1]
for a, q, k, t, lim in ((ax[0], po, "df", "|Δs|, 보관된 RT", (1e-3, .5)), (ax[1], po, "dn", "|Δs|, 중복 벽 경로 제거", (1e-3, .5)), (ax[2], h, "he", "등가 헤딩 오차 |Δs/a_ψ| (°), 중복 제거, |a_ψ| ≥ 1 /rad만", (.05, 30))):
    q = q.sort_values(k); s = a.scatter(q.x_map_m, q.y_map_m, c=q[k].clip(*lim), s=5, cmap="Blues", norm=LogNorm(*lim), lw=0); fig.colorbar(s, ax=a, pad=.01); a.plot(*P.V4_ANCHOR[:2], "^", color=ORANGE, ms=9); a.set_title(t); a.set_ylabel("y (m)"); a.set_facecolor("#f6f6f6")
ax[2].set_xlabel("x (m)   (주황 삼각형 = 앵커)"); save(fig, "fig2_trajectory_map.png", LIM)

fig, ax = plt.subplots(2, 2, figsize=(11, 6.4), sharex=True, sharey=True); po["sec"] = (np.round((po.yaw_deg % 180) / 45) % 4).astype(int) * 45
for a, sct in zip(ax.flat, (0, 45, 90, 135)):
    q = po[po.sec == sct].sort_values("dn"); s = a.scatter(q.x_map_m, q.y_map_m, c=q.dn.clip(1e-3, .5), s=6, cmap="Blues", norm=LogNorm(1e-3, .5), lw=0); a.set_facecolor("#f6f6f6"); a.set_title(f"헤딩 {sct}° ± 22.5° (180° 주기), n={len(q)}"); a.plot(*P.V4_ANCHOR[:2], "^", color=ORANGE, ms=8)
fig.colorbar(s, ax=ax, label="|Δs| (중복 제거)", pad=.01); [a.set_xlabel("x (m)") for a in ax[1]]; [a.set_ylabel("y (m)") for a in ax[:, 0]]; plain(fig); fig.text(.12, -.01, LIM + "  |  TX0_swapped", fontsize=8, color=INK2); fig.savefig(F / "fig3_map_by_heading.png", dpi=150, bbox_inches="tight"); plt.close(fig)

st, tj = pd.read_csv(R / "station_paths.csv"), pd.read_csv(R / "traj_paths.csv.gz"); fig, ax = plt.subplots(1, 2, figsize=(12, 5.2), sharey=True)
for a, q, t in ((ax[0], st, "중앙선 32위치"), (ax[1], tj, "실측 궤적 9482위치")):
    q = q[~q.dup]
    a.axvspan(1.7, 2.0, color="#e2e2e2"); a.axvspan(3, 4, color="#f0f0f0")
    for lab, c, l in ((["rear", "curtain", "multi2", "multi3", "transmitted"], GRAY, "끝벽·다중·투과"), (["ceiling"], GREEN, "천장"), (["left", "right"], BLUE, "좌우 벽"), (["floor"], ORANGE, "바닥")):
        k = q[q.label.isin(lab)]; a.scatter(k.tau_ns, k.rho, s=16 if a is ax[0] else 3, color=c, label=l, lw=0, alpha=.8)
    a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(.5, 50); a.set_ylim(1e-3, 3); a.set_title(t); a.set_xlabel("직접파 대비 지연 τ (ns)"); a.set_xticks([.5, 1, 2, 4, 10, 40], ["0.5", "1", "2", "4", "10", "40"])
ax[0].set_ylabel("크기 비 ρ (광대역, P3 정의)"); ax[1].legend(markerscale=3, loc="lower left"); save(fig, "fig4_tau_rho.png", "회색 띠: P3 주엽 분리 1.7~2.0 ns, 완전 분리 3~4 ns")

b = pd.read_csv(R / "p3_vs_corridor_station.csv").sort_values("dx_m"); fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
ax[0].plot(b.dx_m, b.rt_nodup, color=BLUE, marker="o", ms=4, lw=1.5, label="복도 RT (중복 제거)"); ax[0].plot(b.dx_m, b.p3_total, color=ORANGE, marker="s", ms=4, lw=1.5, label="P3 예측 (바닥+벽, 위상 평균)"); ax[0].plot(b.dx_m, b.p3_floor, color=GRAY, lw=1.5, ls="--", label="P3 예측 (바닥만)")
ax[0].set_xlabel("앵커로부터 dx (m)"); ax[0].set_ylabel("RMS(Δs)"); ax[0].legend()
w = pd.read_csv(R / "p3_vs_corridor_paths.csv")
for t, c, l in (("floor", ORANGE, "바닥"), ("wall", BLUE, "좌우 벽")): q = w[w.type == t]; ax[1].scatter(q.p3_ds, q.ph_ds_rms, color=c, s=22, label=l, lw=0)
ax[1].plot([1e-4, .2], [1e-4, .2], color="#c2c2c2", lw=1); ax[1].set_xscale("log"); ax[1].set_yscale("log"); ax[1].set_xlim(1e-4, .2); ax[1].set_ylim(1e-4, .2); ax[1].set_xlabel("P3 예측 RMS(Δs)"); ax[1].set_ylabel("복도 경로 하나 + 직접파, 위상 평균"); ax[1].legend(); save(fig, "fig5_p3_vs_corridor.png", "중앙선 32위치")

n = pd.read_csv(R / "inverse_required_rho.csv"); fig, ax = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
for a, k, t in ((ax[0], "rho_ds_rms", "RMS(Δs) = 0.35에 필요한 ρ"), (ax[1], "rho_he_med", "등가 헤딩 오차 중앙값 5°에 필요한 ρ")):
    for ge, c, l in (("floor", ORANGE, "바닥형"), ("wall", BLUE, "벽형")):
        q = n[n.geom == ge].assign(v=lambda d: d[k].fillna(5.0)).groupby("tau_ns").v.agg(["min", "max", "median"]); a.fill_between(q.index, q["min"], q["max"], color=c, alpha=.15, lw=0); a.plot(q.index, q["median"], color=c, label=l)
    a.set_title(t); a.set_yscale("log"); a.set_xlabel("지연 τ (ns)"); a.set_xlim(0, 6.2); a.set_yticks([.1, .3, 1, 3], ["0.1", "0.3", "1", "3"])
    for lab, c in (("floor", ORANGE), ("left", BLUE), ("right", BLUE)): q = st[(st.label == lab) & ~st.dup]; a.scatter(q.tau_ns, q.rho, color=c, s=9, lw=0)
ax[0].set_ylabel("ρ"); ax[1].legend(); save(fig, "fig6_required_reflection.png", "띠: r 0.3~3 m 범위, φ=0, ρ 5까지 못 미치면 5로 표시. 점: 중앙선 RT 장면의 실제 경로. 가설 생성용")
