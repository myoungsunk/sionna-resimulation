# cell 36 | run run_16fwawkkg3ftda2f61jt9qega6 | status succeeded | admitted 2026-12-07T10:53:35.288Z
# s에 잡음을 주입한 heading 역산과 실제 packet 단위 역산을 감도별로 비교하는 그림
# group: 포트 이득 보정 확인, heading 역산 오차, 잡음 주입, 수정 예측식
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
# 1. Per station attempt within 1.5 m of the point below the anchor, s0 + eta cos 2(psi - psi0) was fitted to the pose-mean s (R5 station sweeps).
# 2. Injected noise: zero-mean Gaussian noise of standard deviation 0, 0.1 or 0.2 was added to each pose-mean s (300 draws per pose) before inverting the fitted model.
# 3. Real packets: each single transaction's s = tanh(D ln10/20), D = A - B first-path power in dB, was inverted with the same fitted parameters.
# 4. Inversion: Delta = arccos(clip((s - s0)/eta, -1, 1))/2; of the four candidate headings the one nearest the recorded heading is taken, and the error is its difference from the recorded heading.
# 5. Errors are grouped in eight bins of |sin 2 Delta| (Delta from the recorded heading); solid lines are the RMS error per bin.
# 6. Dashed lines are the linear prediction sqrt(residual^2 + noise^2)/(2 eta |sin 2 Delta|), with the fit residual of each station.
wd = os.environ.get("CS_WORKDIR", ".") + "/.cache"; pose = pd.read_csv(wd + "/eqcheck_pose.csv"); pose = pose[pose.dx.abs() < 1.5].copy()
def invert(s, s0, eta, psi0, tru):
    dl = np.rad2deg(np.arccos(np.clip((s - s0)/eta, -1, 1)))/2; best = np.full(np.shape(s), np.inf)
    for sg in (1, -1):
        for k in (0, 180):
            e = (psi0 + sg*dl + k - tru + 180) % 360 - 180; best = np.where(np.abs(e) < np.abs(best), e, best)
    return best
edges = np.linspace(0, 1, 9); pose["bin"] = np.clip(np.digitize(pose.sens, edges) - 1, 0, 7)
xc = pose.groupby("bin").sens.median()
rng = np.random.default_rng(1); res = {}
for sg in (0.0, 0.1, 0.2):
    n = rng.normal(0, sg, (300, len(pose))) if sg > 0 else np.zeros((1, len(pose)))
    err = invert(pose.s.values[None, :] + n, pose.s0.values, pose.eta.values, pose.psi0.values, pose.psi_deg.values)
    rms = [np.sqrt((err[:, (pose.bin == b).values]**2).mean()) for b in range(8)]
    med = [np.median(np.abs(err[:, (pose.bin == b).values])) for b in range(8)]
    pred = [np.rad2deg(np.sqrt(np.median(pose.rms[pose.bin == b])**2 + sg**2)/(2*np.median(pose.eta[pose.bin == b])*xc[b])) for b in range(8)]
    res[sg] = (np.array(rms), np.array(med), np.array(pred))
# real single transactions
D = "/mnt/user-data/uploads/DATA_FUSION_20261206/"; p = pd.read_csv(D + "rf_probes_r5.csv", low_memory=False); p = p[(p.txn_ok == 1) & (p.probe != "POLL")]
pw = p.groupby(["new_name", "rf_dir", "txn", "route"]).fp_dbm.mean().unstack("route").dropna().reset_index()
pw["s1"] = np.tanh((pw.A - pw.B)*np.log(10)/20)
t = pw.merge(pose[["new_name", "rf_dir", "s0", "eta", "psi0", "psi_deg", "bin", "rms", "sd_s"]], on=["new_name", "rf_dir"])
t["err"] = invert(t.s1.values, t.s0.values, t.eta.values, t.psi0.values, t.psi_deg.values)
rr = t.groupby("bin").err.agg(rms=lambda v: np.sqrt((v**2).mean()), med=lambda v: v.abs().median())
rp = [np.rad2deg(np.sqrt(np.median(pose.rms[pose.bin == b])**2 + np.median(pose.sd_s[pose.bin == b])**2)/(2*np.median(pose.eta[pose.bin == b])*xc[b])) for b in range(8)]
tab = pd.DataFrame({"sens": xc.round(2), "rms_0": res[0.0][0], "pred_0": res[0.0][2], "rms_0.1": res[0.1][0], "pred_0.1": res[0.1][2], "rms_0.2": res[0.2][0], "pred_0.2": res[0.2][2], "rms_real": rr.rms, "pred_real": rp, "med_real": rr["med"]})
print(tab.round(1).to_string(index=False)); print("poses", len(pose), "real transactions", len(t), "median per-transaction sigma_s", round(pose.sd_s.median(), 3))
BL = {0.0: "#9ecae1", 0.1: "#4292c6", 0.2: "#08519c"}; GREEN = "#009E73"
fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.0), sharey=True)
for sg in (0.0, 0.1, 0.2):
    a.plot(xc, res[sg][2], color=BL[sg], ls="--", lw=0.9); a.plot(xc, res[sg][0], "o-", color=BL[sg], ms=3.2, lw=1.1, label=rf"injected $\sigma_n={sg:g}$")
a.plot([], [], color="0.3", ls="--", lw=0.9, label="linear prediction (5)")
a.set_title(r"Injected noise: error stays bounded at low sensitivity"); a.set_ylabel("RMS heading error (deg)")
a.legend(loc="upper right", handlelength=2.0, labelspacing=0.25)
b.plot(xc, rp, color=GREEN, ls="--", lw=0.9, label="linear prediction (5)"); b.plot(xc, rr.rms, "o-", color=GREEN, ms=3.2, lw=1.1, label="single transactions (measured)")
b.set_title("Real packets: same behaviour"); b.legend(loc="upper right", handlelength=2.0, labelspacing=0.25)
for ax, L in zip((a, b), "ab"):
    ax.set_xlim(0, 1.03); ax.set_ylim(0, 62); ax.set_xlabel(r"Sensitivity $|\sin 2\Delta|$"); ax.grid(True, color="0.88", lw=0.4); panel_letter(ax, L, dx=-0.1, dy=1.04)
fig.tight_layout(w_pad=1.2)
fig.savefig("Fig_heading_error_noise_injection.png"); print(render_check(fig, final_width_in=7.2, min_pt=7)); plt.close(fig)

