import json, glob, numpy as np, pandas as pd
rows = []
for f in glob.glob("/home/claude/v1/out_center/B0/seed*/*.json"):
    seed = int(f.split("seed")[-1].split("/")[0]); r = f.split("/")[-1][:-5]
    for a, v in json.load(open(f)).items():
        s = np.array(v["sums"]); n = v["n"]
        rows.append(dict(route=r, arm=a, seed=seed, head=np.sqrt(s[0] / n), xy=np.sqrt(s[1] / n), pose95=s[3] / n, head95=s[5] / n, mirror=v["mirror"]))
D = pd.DataFrame(rows)
V = pd.read_csv("/mnt/user-data/uploads/SLAM_bot/V1_PAPER1_20261123/PAPER1_DATASET/variants/VARIANT_PERSEED.csv")
V = V[V.arm.isin(["H0", "H1S", "H2S-SWB"]) & V.seed.between(10, 29)]
D = pd.concat([D, V[D.columns]], ignore_index=True); D.to_csv("/home/claude/v1/CENTER_PERSEED.csv", index=False)
ORD = ["H0", "H1S", "H2S-SWB", "SWB-RAW", "RAW-C"]; RT = ["N1", "N2", "N4", "N5", "N3", "N6", "R2", "R4", "R5"]
M = D.groupby(["route", "arm"]).agg(head=("head", "median"), xy=("xy", "median"), pose95=("pose95", "median"), mirror=("mirror", lambda m: int((m > 0).sum())), n=("seed", "nunique"))
out = []
for r in RT:
    for a in ORD:
        if (r, a) in M.index: m = M.loc[(r, a)]; out.append(dict(route=r, arm=a, head=round(m["head"], 2), xy=round(m["xy"], 1), pose95=round(m["pose95"], 2), mirror=m["mirror"], n=m["n"]))
S = pd.DataFrame(out); S.to_csv("/home/claude/v1/CENTER_SUMMARY.csv", index=False)
print(S.pivot(index="route", columns="arm", values=["head", "xy", "mirror"]).reindex(RT).to_string())
G = {"Paper 1 (N1+N2+N4+N5)": ["N1", "N2", "N4", "N5"], "9 routes": RT}
for g, rs in G.items():
    d = D[D.route.isin(rs)]; print("\n", g)
    print(d.groupby("arm").agg(head=("head", "median"), xy=("xy", "median"), pose95=("pose95", "median"), mirror_seeds=("mirror", lambda m: int((m > 0).sum()))).reindex(ORD).round(3).to_string())
rng = np.random.default_rng(1); print("\nseed-paired ratio RAW-C / SWB-RAW: median (bootstrap 95% CI)")
for r in RT:
    P = D[D.route == r].pivot(index="seed", columns="arm"); o = []
    for m in ("xy", "head"):
        x = (P[m]["RAW-C"] / P[m]["SWB-RAW"]).values; b = np.median(x[rng.integers(0, len(x), (10000, len(x)))], 1)
        o.append(f"{m} {np.median(x):.2f} [{np.quantile(b, .025):.2f}, {np.quantile(b, .975):.2f}]")
    print(r, " | ".join(o))
