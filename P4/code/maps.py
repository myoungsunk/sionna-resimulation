"""B2: ds = s_L5 - s_L4 and equivalent heading error for every existing RT pose."""
from io import BytesIO
from zipfile import ZipFile
import json
import numpy as np, pandas as pd
import p4lib as P
R = P.P4 / "runs"; A = P.REPO / "artifacts"; MT = A / "F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212"; PL = A / "F6_RF_PACKAGE_20261210"
A_MIN = 1.0      # 1/rad; below this ds/a is not formed
bk = P.bank(); out = []


def add(name, d, HL, HF, anchor):
    d = d.rename(columns={"x_map_m": "x_m", "y_map_m": "y_m"})[["x_m", "y_m", "yaw_deg"]].copy(); d.insert(0, "set", name); d.insert(1, "idx", np.arange(len(d)))
    d["s_L4"], d["s_L5"] = P.L3.s_le(np.asarray(HL)), P.L3.s_le(np.asarray(HF))
    st = np.column_stack((d.x_m, d.y_m, np.deg2rad(d.yaw_deg))); e = np.deg2rad([0, 0, 1.0])
    s = [bk.q_map(st + k * e, anchor) for k in (0, -1, 1)]      # q_map already returns s (TX0_swapped)
    d["s_L3"], d["a_psi"] = s[0], (s[2] - s[1]) / np.deg2rad(2); out.append(d)
    assert abs(d.s_L3 - d.s_L4).max() < 1e-3, name
    print(name, len(d), "L3-L4 max", abs(d.s_L3 - d.s_L4).max(), "rms ds", np.sqrt(((d.s_L5 - d.s_L4)**2).mean()))


z = ZipFile(P.ZIP); g = "02_simulation/results/"; H = {k: np.load(BytesIO(z.read(g + f"H_{k}.npy")))[..., 0] for k in ("LoS", "full")}
add("CENTER", pd.read_csv(BytesIO(z.read(g + "POWER.csv"))), H["LoS"], H["full"], P.RT_ANCHOR)
for k, root in [("MEAS_B", MT / "B"), ("MEAS_C2", MT / "C2")] + [(f"PLAN_{t}", PL / t) for t in ("B", "C2", "C", "D")]:
    add(k, pd.read_csv(root / "POSES.csv"), np.load(root / "H_LoS.npy")[..., 0], np.load(root / "H_full.npy")[..., 0], P.RT_ANCHOR)
for k in ("A1_R19B", "A2_R19B", "A2_R20", "C2S_R20", "S1_R18", "S2_R18"):
    f = P.P4 / f"server_raw_h/dynamic_{k}"; add(k, pd.read_csv(f / "POSES.csv"), np.load(f / "H_LoS.npy", mmap_mode="r")[0, ..., 0], np.load(f / "H_full.npy", mmap_mode="r")[0, ..., 0], P.V4_ANCHOR)
d = pd.concat(out, ignore_index=True); d["ds"] = d.s_L5 - d.s_L4; d["r_m"] = np.hypot(d.x_m - P.RT_ANCHOR[0], d.y_m); d["used"] = abs(d.a_psi) >= A_MIN
d["head_err_deg"] = np.rad2deg(d.ds / d.a_psi).where(d.used); d.to_csv(R / "pose_distortion.csv.gz", index=False, float_format="%.8g")
rms = lambda v: float(np.sqrt((v**2).mean())); row = []
for n, q in list(d.groupby("set", sort=False)) + [("ALL_OFFLINE", d[d.set != "CENTER"])]:
    e, e5 = abs(q.head_err_deg.dropna()), abs(np.rad2deg(q.ds / q.a_psi)[abs(q.a_psi) >= 0.5])
    row.append(dict(set=n, n=len(q), abs_y_max=abs(q.y_m).max(), r_max=q.r_m.max(), ds_rms=rms(q.ds), ds_med=abs(q.ds).median(), ds_p95=abs(q.ds).quantile(.95), ds_max=abs(q.ds).max(), kept_pct=100 * q.used.mean(), he_med=e.median(), he_rms=rms(e), he_p95=e.quantile(.95), he_max=e.max(),
                    kept05_pct=100 * (abs(q.a_psi) >= 0.5).mean(), he05_med=e5.median(), he05_p95=e5.quantile(.95)))
s = pd.DataFrame(row); s.to_csv(R / "map_summary.csv", index=False, float_format="%.5g"); print(s.round(4).to_string())
b = d.assign(rbin=pd.cut(d.r_m, [0, 1, 2, 3, 4, 6]), ybin=pd.cut(abs(d.y_m), [-.001, .05, .2, .4, .7]))[d.set != "CENTER"]
t = b.groupby(["rbin", "ybin"], observed=True).agg(n=("ds", "size"), ds_rms=("ds", rms), kept=("used", "mean"), he_med=("head_err_deg", lambda v: abs(v).median()), he_p95=("head_err_deg", lambda v: abs(v).quantile(.95))).reset_index()
t.to_csv(R / "map_by_position.csv", index=False, float_format="%.5g"); print(t.round(4).to_string())
