import json, glob, numpy as np, pandas as pd
ROUTES = ("N1", "N2", "N4", "N5"); ARMS = ("H0", "H1S", "H2S-RAWC"); pk = []; runs = []
COND = {"B0": "N0", "L2_GYRO_ARW": "N2", "L0_GYRO_BIAS": "L0", "L1_GYRO_BIAS": "L1", "L2_GYRO_BIAS": "L2"}  # run folder -> dataset name
AXIS = {"N0": "noise", "N2": "noise", "L0": "bias", "L1": "bias", "L2": "bias"}

def segs(mask, t):
    out = []; i = 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j + 1 < len(mask) and mask[j + 1]: j += 1
            out.append(t[j] - t[i] + (t[1] - t[0])); i = j + 1
        else: i += 1
    return out
for f in sorted(glob.glob("/home/claude/v1/out_p1rawc/*/seed*.npz") + glob.glob("/home/claude/v1/out_p1bias/*/seed*.npz")):
    cond = COND[f.split("/")[-2]]; seed = int(f.split("seed")[-1][:-4]); Z = np.load(f); P = json.load(open(f.replace(".npz", "_passages.json")))
    for r in ROUTES:
        t = Z[f"{r}/t"]; x0 = Z[f"{r}/x0"]; tr0 = Z[f"{r}/truth0"]
        dpsi0 = float(np.degrees((x0[2] - tr0[2] + np.pi) % (2 * np.pi) - np.pi)); dp0 = float(np.hypot(*(x0[:2] - tr0[:2])))
        for a in ARMS:
            ep = np.abs(Z[f"{r}/{a}/epsi_deg"]); ex = Z[f"{r}/{a}/exy_m"]; m = Z[f"{r}/{a}/mask"]; nis = Z[f"{r}/{a}/nis"]
            ok = (ep <= 2.0) & (ex <= 0.15); w = int(round(10 / (t[1] - t[0]))); tc = np.nan
            for i in range(len(t) - w):
                if ok[i:i + w].all(): tc = t[i] - t[0]; break
            ss = t - t[0] >= 60
            gross = segs(ex > 1.0, t); gross = [g for g in gross if g >= 10]
            mir = P[f"{r}/{a}"]; mdur = [sum(q["end_s"] - q["start_s"] for q in pp["runs"]) for pp in mir]
            runs.append(dict(cond=cond, phase="dev" if seed < 30 else "confirm", seed=seed, route=r, arm=a, dpsi0=dpsi0, dp0=dp0, n=len(t),
                             mirror_fail=sum(pp["fail"] for pp in mir), mirror_time_s=float(sum(mdur)), mirror_longest_s=float(max([pp["longest"] for pp in mir] + [0])),
                             gross_n=len(gross), gross_time_s=float(sum(gross)), t_conv_s=tc, ss_head_rmse=float(np.sqrt(np.mean(ep[ss]**2))), ss_xy_rmse_cm=100 * float(np.sqrt(np.mean(ex[ss]**2))),
                             head_p95=float(np.quantile(ep, .95)), xy_p95_cm=100 * float(np.quantile(ex, .95)), accept=float(np.mean(m)), rf_rate_hz=float(1 / np.median(np.diff(t))),
                             nis_mean=float(np.nanmean(nis))))
            pk.append(pd.DataFrame(dict(cond=cond, phase="dev" if seed < 30 else "confirm", seed=seed, route=r, arm=a, ep=ep.astype(np.float32), ex=ex.astype(np.float32))))
R = pd.DataFrame(runs); R.to_csv("METRICS_RUNS.csv", index=False); K = pd.concat(pk); K.to_csv("METRICS_PACKETS.csv.gz", index=False)
qs = [.5, .9, .95, .99]
Q = K.groupby(["cond", "phase", "route", "arm"]).apply(lambda d: pd.Series({**{f"head_p{int(q*100)}": np.quantile(d.ep, q) for q in qs}, **{f"xy_p{int(q*100)}_cm": 100 * np.quantile(d.ex, q) for q in qs}, "head_max": d.ep.max(), "xy_max_cm": 100 * d.ex.max()}))
QA = K.groupby(["cond", "phase", "arm"]).apply(lambda d: pd.Series({**{f"head_p{int(q*100)}": np.quantile(d.ep, q) for q in qs}, **{f"xy_p{int(q*100)}_cm": 100 * np.quantile(d.ex, q) for q in qs}, "head_max": d.ep.max(), "xy_max_cm": 100 * d.ex.max()}))
QA["route"] = "ALL4"; QA = QA.reset_index().set_index(["cond", "phase", "route", "arm"]); Q = pd.concat([Q, QA]); Q.to_csv("METRICS_QUANTILES.csv")
cdf = K.groupby(["cond", "phase", "arm"]).apply(lambda d: pd.Series({**{f"head_q{p:02d}": np.quantile(d.ep, p / 100) for p in range(1, 101)}, **{f"xy_q{p:02d}_cm": 100 * np.quantile(d.ex, p / 100) for p in range(1, 101)}})); cdf.to_csv("METRICS_CDF_PERCENTILES.csv")
pd.set_option("display.width", 250)
for c in ("N0", "N2", "L0", "L1", "L2"):
    for ph in ("confirm", "dev"):
        print(f"\n===== {c} {ph}  packet-pooled quantiles (heading deg / XY cm)")
        print(Q.loc[(c, ph)].round(2).to_string())
        r = R[(R.cond == c) & (R.phase == ph)]
        g = r.groupby(["route", "arm"]).agg(mirror_seed_frac=("mirror_fail", lambda m: (m > 0).mean()), mirror_time_med=("mirror_time_s", "median"), mirror_time_max=("mirror_time_s", "max"),
                                           mirror_longest_max=("mirror_longest_s", "max"), gross_seed_frac=("gross_n", lambda m: (m > 0).mean()), gross_time_max=("gross_time_s", "max"),
                                           conv_frac=("t_conv_s", lambda x: x.notna().mean()), t_conv_med=("t_conv_s", "median"), ss_head=("ss_head_rmse", "median"), ss_xy=("ss_xy_rmse_cm", "median"),
                                           accept=("accept", "median"), rate=("rf_rate_hz", "median"), nis=("nis_mean", "median"))
        print(g.round(3).to_string())
