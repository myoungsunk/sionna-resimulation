"""S-all EKF screen: U1A structure with the 200-station means and the refitted variances / lengths (STAGES_ALL_MODEL.json).
Arms: S-all (s by E, as U1A) and S-all-Ad (s as a GM state, fgv); with --arms U1A+krig: U1A exactly (STAGEU_MODEL /
STAGEU1_RANGE_BIAS variances and lengths) with only the mean replaced by the 200-station kriging. N1-N6 x seeds (default 10-19) x B0, LORO folds.
usage: stageS_screen.py TAG --routes N1,N2 [--seeds 10-19]   -> results/stageS/ekf_screen_<TAG>.json (never overwritten)"""
import sys, os, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import *
import fgu, fgv
kw = {sys.argv[i][2:]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1) if sys.argv[i].startswith("--")}; TAG = sys.argv[1]
routes = kw.get("routes", "N1,N2,N3,N4,N5,N6").split(","); s0, s1 = (int(v) for v in kw.get("seeds", "10-19").split("-"))
fo = f"{OUT}/stageS/ekf_screen_{TAG}.json"; os.makedirs(os.path.dirname(fo), exist_ok=True); assert not os.path.exists(fo)
an = np.array(env()["spec"]["anchor"], float); M = json.load(open(OUT + "/STAGES_ALL_MODEL.json"))
o = pd.read_csv(I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz", usecols=["route", "pose_id", "log_fp_power"])
arms = kw.get("arms", "S-all,S-all-Ad").split(","); MU = json.load(open(OUT + "/STAGEU_MODEL.json")); RBU = json.load(open(OUT + "/STAGEU1_RANGE_BIAS.json"))
res = []; t0 = time.time()
for rt in routes:
    f = M["folds"][rt]; rb = dict(station_loso=dict(sigma_b=f["rbias"]["sigma_b"])); T = np.load(str(FGV1 / f"packets_n/truth/{rt}.npz"))["truth"]
    for seed in range(s0, s1 + 1):
        pk = dict(np.load(str(FGV1 / f"packets_n/B0/seed{seed}/{rt}_partial.npz"))); pk["P0"] = pk["P0"].copy(); pk["P0"][2, 2] = math.radians(5) ** 2
        pn, _ = fgu.regime_pnlos(pk["z"][:, 0], o[o.route == rt].set_index("pose_id").loc[pk["pose_id"]].log_fp_power.to_numpy(), M["power_baseline"])
        for arm in arms:
            if arm == "U1A+krig":
                pr = fgu.UProv("U1A", MU, MU["folds"][rt], pn, rbias=RBU, rbias_fold=RBU["folds"][rt]); pr.o["mean"] = "krig"; r = fgu.ekf(pk, ffd_h, pr, .015, an, "rtm")
            elif arm == "S-all": pr = fgu.UProv("U1A", M, f, pn, rbias=rb, rbias_fold=f["rbias"]); pr.o["mean"] = "krig"; r = fgu.ekf(pk, ffd_h, pr, .015, an, "rtm")
            else: pr = fgv.SProv("S-Ad", M, f, pn, rb, f["rbias"]); pr.o["mean"] = "krig"; r = fgv.ekf(pk, ffd_h, pr, .015, an, "rtm")
            res.append(dict(route=rt, seed=seed, arm=arm, **fgv.metrics(r["x"], r["P"], T, an, float((MU if arm == "U1A+krig" else M)["sigma_alpha0"]["rad"]))))
        print(rt, seed, round(time.time() - t0), flush=True)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
json.dump(dict(manifest=dict(argv=sys.argv, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0,
                             sha256={p.split("/")[-1]: sha(p) for p in [__file__, fgu.__file__, fgv.__file__, OUT + "/STAGES_ALL_MODEL.json"]}), runs=res), open(fo, "x"))
