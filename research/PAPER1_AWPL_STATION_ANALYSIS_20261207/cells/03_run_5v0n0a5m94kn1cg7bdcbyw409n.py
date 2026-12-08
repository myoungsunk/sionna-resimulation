# cell 03 | run run_5v0n0a5m94kn1cg7bdcbyw409n | status succeeded | admitted 2026-12-07T06:29:27.056Z
# 패널 (b)의 station 연결선을 빼고 같은 경로로 다시 저장
# group: Fig. 3 측정 응답: station별 3-parameter fit, simulation 이동 겹치기
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

fig, (a, b) = plt.subplots(2, 1, figsize=(3.5, 3.7), gridspec_kw=dict(height_ratios=[1.0, 0.9], hspace=0.42))
a.plot(pp, s0 + eta * np.cos(2 * np.radians(pp - p0)), "-", color="k", lw=0.9, label="Eq. (4)", zorder=1)
a.plot(np.r_[ga.grid_deg.values, 360], np.r_[s_of(ga.D.values), s_of(ga.D.values[:1])], "D", ms=3.0, mfc=GREEN, mec=GREEN, mew=0.5, label="Measured", zorder=3, clip_on=False)
a.axhline(0, color="0.5", lw=0.4, ls=":")
a.set(xlim=(0, 360), ylim=(-1.08, 1.08), xticks=range(0, 361, 90), yticks=[-1, -0.5, 0, 0.5, 1], xlabel=r"Robot heading $\psi$ (deg)", ylabel=r"Normalized power difference $s$")
a.grid(True); a.text(0.0, 1.03, "(a)", transform=a.transAxes, va="bottom", ha="left")
a.legend(loc="lower center", bbox_to_anchor=(0.56, 1.0), ncol=2, frameon=False, handlelength=1.6, columnspacing=1.0, handletextpad=0.4, borderaxespad=0.1)
b.plot([-9.2, 9.2], [0, 0], "-", color="0.45", lw=0.9, label="Ludwig-3 elements")
b.plot(T.off, T['shift'], "D", ms=3.0, mfc=GREEN, mec=GREEN, mew=0.5, label="Measured")
b.set(xlim=(-9.2, 9.2), ylim=(-50, 40), xticks=range(-8, 9, 4), yticks=range(-45, 31, 15), xlabel="Horizontal offset from nadir (m)", ylabel=r"Shift $\psi_0-\psi_0(0)$ (deg)")
b.grid(True); b.text(0.0, 1.03, "(b)", transform=b.transAxes, va="bottom", ha="left")
b.legend(loc="upper center", ncol=2, frameon=False, handlelength=1.8, columnspacing=1.0, handletextpad=0.4)
# Methods:
# 1. Input: fused per-station yaw curves (yaw_curves_fused.csv, default end-wall grouping, 4 cm, chip fp metric); only 10-degree grid values flagged FIT are used.
# 2. The fused A-B power difference in dB is converted to s = (PA-PB)/(PA+PB) in linear power.
# 3. Per station with at least 27 FIT grid angles, s is fitted by least squares to s0 + eta*cos 2(psi-psi0) (Eq. 4).
# 4. The nadir is not in the records; it is estimated at x = 5.4 m from the centre of the received-power peak, and panel (a) shows the station closest to it.
# 5. Panel (b) plots each station's fitted psi0 minus the mean psi0 of the stations within 0.35 m of the estimated nadir, against x minus 5.4 m.
# 6. Axes, limits and sizes are those of the simulation figure; the grey line is the position-independent response of ideal Ludwig-3 elements.
fig.savefig("Fig03_meas_response.png", bbox_inches="tight", pad_inches=0.02)
found = render_check(fig, final_width_in=3.5, min_pt=7); print({k: v for k, v in found.items() if v} or "nothing found")
plt.close(fig)
T.round(4).to_csv("Fig03_meas_station_fits.csv", index=False)
import shutil; print(os.path.abspath("Fig03_meas_response.png"))
# early-metric counterpart numbers for the text
rec2=[]
for sid, g in fz[fz.metric == 'early'].groupby('station_id'):
    g = g[(g.flag_D == 'FIT') & g.D.notna()]
    if len(g) >= MIN_N: rec2.append((xmap[sid], *fit3(g.grid_deg.values, s_of(g.D.values))))
E=pd.DataFrame(rec2,columns=['x','s0','eta','psi0','rms']); en=E[(E.x-X_NADIR_EST).abs()<0.35]
print("early metric, 3 near-nadir stations: eta %.2f..%.2f, psi0 %.1f..%.1f" % (en.eta.min(), en.eta.max(), en.psi0.min(), en.psi0.max()))
print("fp metric, 3 near-nadir stations: eta %.2f..%.2f, psi0 %.1f..%.1f" % (near.eta.min(), near.eta.max(), near.psi0.min(), near.psi0.max()))
print("measured s range at panel (a) station: %.2f .. %.2f" % (s_of(ga.D.values).min(), s_of(ga.D.values).max()))

