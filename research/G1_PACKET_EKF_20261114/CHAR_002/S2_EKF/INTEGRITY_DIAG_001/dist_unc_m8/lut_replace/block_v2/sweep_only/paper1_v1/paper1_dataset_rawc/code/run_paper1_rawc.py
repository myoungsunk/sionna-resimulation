"""Paper 1 dataset with the centre-line RAW block (SWB-RAW-C) as the polarization observation function.
Arms: H0 (DR) | H1S (range-only, V1 range channel) | H2S-RAWC (H1S range channel + s with h_s = m_C(x, psi), white G0,
R_ss = centre-line column-out mean-square by prior-rho bin, c1 = 0).  Routes N1/N2/N4/N5; B0 and L2_GYRO_ARW; dev 10-29, confirm 70-89.
Per-packet scorer rows, mask, NIS and branch-metric passages are kept (same layout as PAPER1_DATASET/metrics/code/run_metrics.py).
Parity: H0 and H1S per-run sums must equal the archived Snowball v1_replay RES.json."""
import sys, os, json, time, pickle, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/home/claude/v1"); from v1_common import *
ROOT = "/home/claude/n1n6"; OUT = "/home/claude/v1/out_p1rawc"; ROUTES = ("N1", "N2", "N4", "N5"); ARM = "H2S-RAWC"; _G = {}


def init():
    from common import env, scorers, PARAMS; import h_ref as HR, sw_block_center as BC
    g, Rrr, RssV1 = pickle.load(open("/home/claude/v1/CAL_V1.pkl", "rb")); F = pd.read_csv(f"{ROOT}/cir_features/OBSERVATION_FEATURES.csv.gz")
    Rss = np.array(json.load(open("/home/claude/v1/RSS_CENTER.json"))["Rss"]); e = env(); cases = {}
    for r in ROUTES:
        rf = dict(np.load(f"{ROOT}/v1_h2_inputs/{r}_aB_m0.npz")); ev = dict(np.load(f"{ROOT}/v1_controls/{r}_evaluator.npz"))
        cases[r] = (rf, ev["truth"], F[F.case == f"{r}_aB_m0"].set_index("pose_id").loc[rf["pose_id"]])
    _G.update(g=g, Rrr=np.array(Rrr), RssV1=np.array(RssV1), Rss=Rss, cases=cases, e=e, eC=HR.swap_env(e, BC.SWBC().s_fn()), sc=scorers(), sigma=PARAMS["R2"]["sigma_b"])


def job(key):
    cond, seed = key; f = f"{OUT}/{cond}/seed{seed}.npz"
    if os.path.exists(f): return key, "reuse", 0, 0.
    from common import R7; from run_m8s3 import sweep_packet, ZERO_SB; import m8_replay as M
    ft, swb, bm = _G["sc"]; t0 = time.time(); store = {}; passages = {}; res = {}
    ref = json.load(open(f"{ROOT}/v1_replay/{cond}/seed{seed}/RES.json")); dmax = 0.
    for r in ROUTES:
        rf, truth, rows = _G["cases"][r]; p = dict(np.load(f"{ROOT}/v1_controls/{cond}/seed{seed}/{r}_controls.npz")); p.update({k: rf[k] for k in ("z", "muMB", "muBASE", "R", "D")})
        bh = bin3(rho_hat(p["z"][:, 0])); mu = _G["g"].predict(rows[EXIST]); z0 = np.zeros(len(mu))
        refk = dict(condition=cond, rref_policy="own", sigma_rad=0., sigma_b=_G["sigma"])
        psR = sweep_packet(p, mu, z0, _G["Rrr"][bh], _G["RssV1"][bh])                       # as archived V1 runner
        psC = sweep_packet(p, mu, z0, _G["Rrr"][bh], _G["Rss"][bh])
        tr = {"H0": R7.replay(p, _G["e"], "H0", **refk), "H1S": R7.replay(psR, _G["e"], "H1", **dict(refk, sigma_b=ZERO_SB)),
              ARM: M.replay_m8(psC, _G["eC"], "F0", table=dict(edges=E3.tolist(), c1=[0.] * 3, c0=_G["Rss"].tolist()), sigma_b=ZERO_SB, condition=cond, **M.ARM_MODES["F0"])}
        res[r] = {}
        for a, t in tr.items():
            rw = np.asarray(ft(t, truth)); b = bm(t, truth, p["t"])
            if a in ("H0", "H1S"):
                dmax = max(dmax, float(np.max(np.abs(rw.sum(0) - np.array(ref[r][a]["sums"])))), abs(len(rw) - ref[r][a]["n"]))
            res[r][a] = dict(n=len(rw), sums=rw.sum(0).tolist(), mirror=int(b["mirror_fail_count"]))
            store[f"{r}/{a}/rows"] = rw; store[f"{r}/{a}/mask"] = t["mask"]; store[f"{r}/{a}/nis"] = t["nis"] if "nis" in t else np.full(len(rw), np.nan)
            store[f"{r}/{a}/epsi_deg"] = np.degrees((t["x"][:, 2] - truth[:, 2] + np.pi) % (2 * np.pi) - np.pi)
            store[f"{r}/{a}/exy_m"] = np.hypot(t["x"][:, 0] - truth[:, 0], t["x"][:, 1] - truth[:, 1])
            passages[f"{r}/{a}"] = [dict(t=q["time_s"], fail=bool(q["MIRROR_FAIL"]), longest=q["longest_mirror_duration_s"], runs=q["mirror_runs"]) for q in b["passages"]]
        store[f"{r}/t"] = p["t"]; store[f"{r}/x0"] = p["x0"]; store[f"{r}/truth0"] = truth[0]
    os.makedirs(os.path.dirname(f), exist_ok=True); np.savez_compressed(f, **store)
    json.dump(passages, open(f.replace(".npz", "_passages.json"), "w")); json.dump(res, open(f.replace(".npz", "_RES.json"), "w"))
    return key, "done", time.time() - t0, dmax


if __name__ == "__main__":
    keys = [(c, s) for c in ("B0", "L2_GYRO_ARW") for s in (*range(10, 30), *range(70, 90))]
    if len(sys.argv) > 1: keys = keys[:int(sys.argv[1])]
    with Pool(int(os.environ.get("NP", "2")), initializer=init) as pool:
        for k, st, dt, dm in pool.imap_unordered(job, keys): print(json.dumps(dict(key=k, status=st, sec=round(dt, 1), parity_maxdiff=dm)), flush=True)
