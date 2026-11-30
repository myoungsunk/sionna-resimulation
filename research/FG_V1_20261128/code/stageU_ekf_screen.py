"""Stage U EKF screen (local, cheap): every arm as EKF on N1-N6 (neval, FFD h, LORO folds) for the given seeds and
conditions, in one process. Same code path as stageU_run.py (fgu providers, fgu.ekf, fgu.metrics); used to see the U0
picture before spending FG compute. Output: results/stageU/ekf_screen_<TAG>.json (never overwritten), with manifest.

usage: stageU_ekf_screen.py TAG --arms T1,U0,... --conds B0 --seeds 10-19 [--routes N1,...]
"""
import sys, os, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import *
import fgx, fgu

kw = {sys.argv[i][2:]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1) if sys.argv[i].startswith("--")}; TAG = sys.argv[1]
arms = kw.get("arms", "T1,U0,U-kr,U-near,U-reg,U+dpsi,U+krig").split(","); conds = kw.get("conds", "B0").split(",")
s0, s1 = (int(v) for v in kw.get("seeds", "10-19").split("-")); routes = kw.get("routes", "N1,N2,N3,N4,N5,N6").split(",")
fout = f"{OUT}/stageU/ekf_screen_{TAG}.json"; os.makedirs(os.path.dirname(fout), exist_ok=True)
if os.path.exists(fout): print("exists:", fout); sys.exit(0)
an = np.array(env()["spec"]["anchor"], float); MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); RB = json.load(open(OUT + "/STAGEU1_RANGE_BIAS.json"))
C = json.load(open(OUT + "/STAGE2_CORR.json")); RM = json.load(open(OUT + "/STAGE3_RANGE_MODEL.json"))
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"
o = pd.read_csv(FEAT, usecols=["route", "pose_id", "log_fp_power"]); res = []; t0 = time.time()
for rt in routes:
    prm = C["candidates"]["C0s"]["folds"][rt]["params"]; fr = dict(theta=prm["theta"], L_m=prm["L_m_by_bin"][0], Lpsi_deg=prm["Lpsi_deg_by_bin"][0])
    T = np.load(str(FGV1 / f"packets_n/truth/{rt}.npz"))["truth"]
    for cond in conds:
        for seed in range(s0, s1 + 1):
            pk = dict(np.load(str(FGV1 / f"packets_n/{cond}/seed{seed}/{rt}_partial.npz"))); pk["P0"] = pk["P0"].copy(); pk["P0"][2, 2] = math.radians(5) ** 2
            logP = o[o.route == rt].set_index("pose_id").loc[pk["pose_id"]].log_fp_power.to_numpy()
            pn, _ = fgu.regime_pnlos(pk["z"][:, 0], logP, MOD["power_baseline"])
            for arm in arms:
                prov = fgu.T1Prov(fr, RM) if arm == "T1" else fgu.UProv(arm, MOD, MOD["folds"][rt], pn, rbias=RB, rbias_fold=RB["folds"][rt])
                r = fgu.ekf(pk, ffd_h, prov, {"B0": .015, "L2_GYRO_ARW": .060}[cond], an, "rtm")
                res.append(dict(route=rt, cond=cond, seed=seed, arm=arm, **fgu.metrics(r["x"], r["P"], T, an, float(MOD["sigma_alpha0"]["rad"]))))
            print(rt, cond, seed, round(time.time() - t0), flush=True)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
man = dict(argv=sys.argv, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0,
           sha256={p: sha(p) for p in [__file__, fgu.__file__, fgx.__file__, OUT + "/STAGEU_MODEL.json", OUT + "/STAGEU1_RANGE_BIAS.json"]})
with open(fout, "x") as fh: json.dump(dict(manifest=man, runs=res), fh)
