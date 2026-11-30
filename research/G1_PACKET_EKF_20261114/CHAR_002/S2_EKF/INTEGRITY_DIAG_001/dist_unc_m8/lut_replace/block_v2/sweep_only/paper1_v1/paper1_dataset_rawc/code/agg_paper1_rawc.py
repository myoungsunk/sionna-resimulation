"""Aggregate Paper 1 (RAW-C) runs -> PAPER1_PERSEED / SUMMARY / RATIOS (same columns as PAPER1_DATASET)."""
import json, glob, numpy as np, pandas as pd
OUT = "/home/claude/v1/out_p1rawc"; DST = "/home/claude/p1rawc"; ROUTES = ["N1", "N2", "N4", "N5"]; ARMS = ["H0", "H1S", "H2S-RAWC"]; NEW = "H2S-RAWC"
COND = {"B0": "N0", "L2_GYRO_ARW": "N2", "L0_GYRO_BIAS": "L0", "L1_GYRO_BIAS": "L1", "L2_GYRO_BIAS": "L2"}  # run folder -> dataset name
AXIS = {"N0": "noise", "N2": "noise", "L0": "bias", "L1": "bias", "L2": "bias"}
rows = []
for f in sorted(glob.glob(f"{OUT}/*/seed*_RES.json") + glob.glob("/home/claude/v1/out_p1bias/*/seed*_RES.json")):
    cond = COND[f.split("/")[-2]]; seed = int(f.split("seed")[-1].split("_")[0]); X = json.load(open(f)); ph = "dev" if seed < 30 else "confirm"
    for a in ARMS:
        acc = None
        for r in ROUTES + ["ALL4"]:
            if r == "ALL4": n, s, m = acc
            else:
                v = X[r][a]; n, s, m = v["n"], np.array(v["sums"]), v["mirror"]
                acc = (n, s, m) if acc is None else (acc[0] + n, acc[1] + s, acc[2] + m)
            q = s / n
            rows.append(dict(axis=AXIS[cond], condition=cond, phase=ph, seed=seed, route=r, arm=a, n=n, sum_e2_head_deg2=s[0], sum_e2_xy_m2=s[1], heading_rmse_deg=np.sqrt(q[0]),
                             xy_rmse_cm=np.sqrt(q[1]), nees3=q[2], pose95=q[3], xy95=q[4], heading95=q[5], mirror_fail=m))
D = pd.DataFrame(rows).sort_values(["axis", "condition", "phase", "seed", "route", "arm"]); D.to_csv(f"{DST}/PAPER1_PERSEED.csv", index=False)
S = []
for (c, ph, r, a), d in D.groupby(["condition", "phase", "route", "arm"]):
    S.append(dict(axis=AXIS[c], condition=c, phase=ph, route=r, arm=a, seeds=d.seed.nunique(), heading_rmse_deg_median=d.heading_rmse_deg.median(), xy_rmse_cm_median=d.xy_rmse_cm.median(),
                  heading_rmse_deg_pooled=np.sqrt(d.sum_e2_head_deg2.sum() / d.n.sum()), xy_rmse_cm_pooled=np.sqrt(d.sum_e2_xy_m2.sum() / d.n.sum()),
                  pose95_median=d.pose95.median(), heading95_median=d.heading95.median(), xy95_median=d.xy95.median(), nees3_median=d.nees3.median(),
                  mirror_seeds=(np.nan if a == "H0" else int((d.mirror_fail > 0).sum()))))
S = pd.DataFrame(S); S.to_csv(f"{DST}/PAPER1_SUMMARY.csv", index=False)
rng = np.random.default_rng(20261124); R = []
for (c, ph, r), d in D.groupby(["condition", "phase", "route"]):
    P = d.pivot(index="seed", columns="arm")
    for met, col in (("xy", "xy_rmse_cm"), ("heading", "heading_rmse_deg")):
        for ref in ("H0", "H1S"):
            x = (P[col][NEW] / P[col][ref]).values; b = np.median(x[rng.integers(0, len(x), (10000, len(x)))], 1)
            R.append(dict(axis=AXIS[c], condition=c, phase=ph, route=r, metric=met, reference=ref, ratio_median=np.median(x), ratio_ub975=np.quantile(b, .975),
                          improvement_median_pct=100 * (1 - np.median(x)), seeds_rawc_better=int((x < 1).sum())))
R = pd.DataFrame(R); R.to_csv(f"{DST}/PAPER1_RATIOS.csv", index=False)
pd.set_option("display.width", 250)
for c in ("N0", "N2", "L0", "L1", "L2"):
    for ph in ("dev", "confirm"):
        s = S[(S.condition == c) & (S.phase == ph)].set_index(["route", "arm"])[["heading_rmse_deg_median", "xy_rmse_cm_median", "heading_rmse_deg_pooled", "xy_rmse_cm_pooled", "pose95_median", "mirror_seeds"]]
        print(f"\n===== {c} {ph}"); print(s.round(3).to_string())
        rr = R[(R.condition == c) & (R.phase == ph)].set_index(["route", "metric", "reference"])[["ratio_median", "ratio_ub975", "seeds_rawc_better"]]
        print(rr.round(3).unstack(["metric", "reference"]).to_string())
