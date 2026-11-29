"""Stage 2.0c: N1-N6 partial packets (M7 layout without mu / R / D, which come after stage 2 and the mu decision).

Same frozen sensor modules and laws as m7_inputs.py (native/src/qclean_uwb/drivesim/{sensors,sensor_v2}.py):
  ds, angle = motion_increments(t, truth, "legacy-euler"); controls = generate(t, ds, angle, cfg, seed)
  B0: SensorV2Config(level=1, condition="noise_pair", common_scale=0, bias_rw=0); L2: same with gyro_N = 0.060 deg/sqrt(s)
  x0 = truth[0] + rng(seed, "initial") * [0.1, 0.1, 5 deg], P0 = diag(0.1^2, 0.1^2, (5 deg)^2, (0.1 deg)^2)
Reproduction check (run first): R2/R5 seed10 B0 and seed13 L2 ds, gy, x0 equal the M7 packets (max |diff| <= 1e-12).
N1-N6 motion convention: rotate, then translate along the NEW heading (checked to 1e-9; R routes use legacy-euler).
  ds_k = (p_k - p_{k-1}) . (cos psi_k, sin psi_k), angle_k = wrap(psi_k - psi_{k-1}); noise from the same generate().
  The FG/EKF arc transition differs from this by ds*sin(angle/2) laterally per turning step (open decision for stage 3+).
truth = RT evaluation pose (x_eval, y_eval, yaw_eval_rad) of OBSERVATION_FEATURES, t = 0.2 s grid; z = [range_m, s_fp] (no noise).
Output (gitignored, regenerable): packets_n/{B0,L2_GYRO_ARW}/seed{10..29}/{N1..N6}_partial.npz, packets_n/truth/{N}.npz;
committed: results/stage2/N_PACKETS_MANIFEST.json (SHA-256 of every file).
"""
import sys, json, math, hashlib, importlib.util, types, os, time
from dataclasses import replace
import numpy as np, pandas as pd
from common import *

pre = "_fg_sensor"; pk = types.ModuleType(pre); pk.__path__ = []; sys.modules[pre] = pk
for n in ("sensors", "sensor_v2"):
    s_ = importlib.util.spec_from_file_location(f"{pre}.{n}", str(FGV1 / "native/src/qclean_uwb/drivesim" / f"{n}.py"))
    mod = importlib.util.module_from_spec(s_); sys.modules[s_.name] = mod; s_.loader.exec_module(mod)
S = mod
B0 = S.SensorV2Config(level=1, condition="noise_pair", common_scale=0., bias_rw_rad_s_sqrt_s=0.)
L2 = replace(B0, gyro_N_rad_sqrt_s=math.radians(.060)); CFG = {"B0": B0, "L2_GYRO_ARW": L2}
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


def increments_rtm(t, P, tol=1e-9):
    a = S.wrap(np.diff(P[:, 2])); dp = np.diff(P[:, :2], axis=0); new = P[1:, 2]
    lat = -dp[:, 0] * np.sin(new) + dp[:, 1] * np.cos(new)
    if np.max(np.abs(lat)) > tol: raise ValueError("path is not rotate-then-translate")
    return np.r_[0., dp[:, 0] * np.cos(new) + dp[:, 1] * np.sin(new)], np.r_[0., a], float(np.max(np.abs(np.sin(a / 2) * np.linalg.norm(dp, axis=1))))


def initial(T, seed):
    x0 = T[0] + S.rng(seed, "initial").standard_normal(3) * [.1, .1, math.radians(5.)]; x0[2] = (x0[2] + math.pi) % (2 * math.pi) - math.pi
    return np.r_[x0, 0.], np.diag([.1 ** 2, .1 ** 2, math.radians(5.) ** 2, math.radians(.1) ** 2])


t0 = time.time(); chk = {}
for rt, cond, seed in (("R2", "B0", 10), ("R5", "B0", 10), ("R2", "L2_GYRO_ARW", 13), ("R5", "L2_GYRO_ARW", 13)):
    T = truth(rt); p = packet(cond, seed, rt); ds, ang = S.motion_increments(p["t"], T, convention="legacy-euler")
    c, _ = S.generate(p["t"], ds, ang, CFG[cond], seed); x0, P0 = initial(T, seed)
    e = dict(ds=float(np.max(np.abs(c["ds_odom"] - p["ds"]))), gy=float(np.max(np.abs(c["dtheta_gyro"] - p["gy"]))),
             x0=float(np.max(np.abs(x0 - p["x0"]))), P0=float(np.max(np.abs(P0 - p["P0"]))))
    assert max(e.values()) <= 1e-12, (rt, cond, seed, e); chk[f"{rt}_{cond}_s{seed}"] = e
B = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball"
o = pd.read_csv(B + "/OBSERVATION_FEATURES.csv.gz"); root = FGV1 / "packets_n"; files = {}
for rt, g in o.groupby("route"):
    g = g.sort_values("pose_id"); t = g.t.to_numpy(float); T = g[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy()
    assert np.allclose(np.diff(t), 0.2)
    os.makedirs(root / "truth", exist_ok=True); f = root / "truth" / f"{rt}.npz"
    with open(f, "xb") as fh: np.savez_compressed(fh, t=t, pose_id=g.pose_id.to_numpy(), truth=T, z_eval=g.z_eval.to_numpy())
    files[str(f.relative_to(FGV1))] = sha(f)
    ds, ang, arc_mis = increments_rtm(t, T); z = np.c_[g.range_m.to_numpy(), g.s_fp.to_numpy()]; chk[f"{rt}_max_arc_model_lateral_mismatch_m"] = arc_mis
    for seed in range(10, 30):
        x0, P0 = initial(T, seed)
        for cond, cfg in CFG.items():
            c, lat = S.generate(t, ds, ang, cfg, seed); assert np.all(lat["true_bias_rad_s"] == 0)
            d = root / cond / f"seed{seed}"; os.makedirs(d, exist_ok=True); f = d / f"{rt}_partial.npz"
            with open(f, "xb") as fh:
                np.savez_compressed(fh, t=t, pose_id=g.pose_id.to_numpy(), z=z, ds=c["ds_odom"], gy=c["dtheta_gyro"], dt=c["dt_s"], x0=x0, P0=P0)
            files[str(f.relative_to(FGV1))] = sha(f)
man = dict(note=__doc__, reproduction_check=chk, n_files=len(files), files=files, wall_s=time.time() - t0,
           sensor_sha256={n: sha(FGV1 / "native/src/qclean_uwb/drivesim" / f"{n}.py") for n in ("sensors", "sensor_v2")},
           pending=["mu (s: mu_sweep or decision for R; r: decision)", "R (R_fit from stage 2.1, R_rr decision)", "D"])
with open(OUT + "/stage2/N_PACKETS_MANIFEST.json", "x") as fh: json.dump(man, fh, indent=1)
print("reproduction", chk); print(len(files), "files", round(time.time() - t0, 1), "s")
