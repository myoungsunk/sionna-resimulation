"""Confirm-1: EKF 2D NIS gate rejection rate.
(a) real packets (correlated e_s, z as in M7 inputs), h = FFD, R2/R4/R5 x {B0, L2_GYRO_ARW} x seeds 10..29
(b) S-W packets (PRE1, h = surrogate) from results/pre_sw/*.json
Rejection is also split before/after closest approach, since the gate interacts with the mirror valley.
"""
import json, glob, time
import numpy as np
from common import *
import ekf3

LAT = 1e-4
t0 = time.time(); an = env()["spec"]["anchor"]; out = dict(note=__doc__, real={}, sw={})
for rt in ("R2", "R4", "R5"):
    T = truth(rt); kca = int(np.argmin(np.hypot(T[:, 0] - an[0], T[:, 1] - an[1])))
    for cond in ("B0", "L2_GYRO_ARW"):
        rows = []
        for sd in range(10, 30):
            ek = ekf3.replay(packet(cond, sd, rt), ffd_h, cond, nstate=3, anchor=an, lateral=LAT); m = ek["mask"]
            rows.append(dict(seed=sd, rej=float(1 - m.mean()), rej_before_ca=float(1 - m[:kca].mean()), rej_after_ca=float(1 - m[kca:].mean()),
                             max_consecutive_rej=int(max((len(s) for s in "".join("0" if v else "1" for v in m).split("0")), default=0))))
        r = np.array([q["rej"] for q in rows])
        out["real"][f"{cond}_{rt}"] = dict(k_ca=kca, rej_mean=float(r.mean()), rej_min=float(r.min()), rej_max=float(r.max()),
                                          rej_before_ca_mean=float(np.mean([q["rej_before_ca"] for q in rows])),
                                          rej_after_ca_mean=float(np.mean([q["rej_after_ca"] for q in rows])),
                                          max_consecutive_rej_max=int(max(q["max_consecutive_rej"] for q in rows)), per_seed=rows)
        print(cond, rt, round(r.mean(), 4), round(r.max(), 4), flush=True)
for f in sorted(glob.glob(OUT + "/pre_sw/*.json")):
    d = json.load(open(f)); out["sw"].setdefault(d["route"], []).append(dict(seed=d["seed"], rej=1 - d["accepted"]))
out["sw_summary"] = {k: dict(rej_mean=float(np.mean([q["rej"] for q in v])), rej_max=float(np.max([q["rej"] for q in v]))) for k, v in out["sw"].items()}
out["wall_s"] = time.time() - t0
json.dump(out, open(OUT + "/CONFIRM_GATE_REJECTION.json", "w"), indent=1); print(json.dumps(out["sw_summary"]))
