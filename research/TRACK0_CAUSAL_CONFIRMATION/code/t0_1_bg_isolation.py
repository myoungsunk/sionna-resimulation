#!/usr/bin/env python3
"""B017 replay with a common archived gate and two gyro-bias interventions."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timezone

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import pandas as pd
import scipy

B017 = "8a0269e55ab7f27e792a5323e698a03fcd9eced6"
ARCHIVED = "a4a0b60af00757f1f02817ea59c0362fb6d4d961"
RUNTIME = "c141839093d1a2e4a76f91eea632cb6467163e28"
RUNTIME_PATH = "research/FP_SC_RECOVERY_R0_R5_20261107/R45_sources/"
DISTANCE_PER_TAP_M = 299792458.0 / (4 * 257 * 1950000.0)
N = {"R2": 979, "R4": 742, "R5": 1415}
Z95 = 1.959963984540054
PARITY_FIELDS = ("x", "P", "prior", "Pprior", "h", "H", "K", "nu", "S", "Rbase", "mask")


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def npz(path):
    with np.load(path, allow_pickle=False) as f:
        return dict(f)


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_rows(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        out = csv.DictWriter(stream, list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def verify_runtime(runtime, listing):
    used = {}
    for line in listing.read_text(encoding="utf-8-sig").splitlines():
        mode, kind, rest = line.split(" ", 2)
        oid, repo_path = rest.split("\t", 1)
        relative = repo_path.removeprefix(RUNTIME_PATH)
        if kind != "blob" or not relative.endswith(".py"):
            continue
        source = runtime / relative
        raw = source.read_bytes()
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        if oid != blob:
            raise ValueError(f"{source}: blob {blob}, expected {oid}")
        used[relative] = {"sha256": sha256(source), "git_blob": oid}
    if len(used) != 12:
        raise ValueError(f"Expected 12 pinned runtime Python files, got {len(used)}")
    return used


def bind_input(inputs, case, name, hashes):
    path = inputs / case / name
    candidates = [v["sha256"] for k, v in hashes.items() if k.endswith(f"/{case}/{name}")]
    digest = sha256(path)
    if candidates != [digest]:
        raise ValueError(f"{path}: SHA256 {digest}, expected {candidates}")
    return path, digest


def packet_observation(on, cir_batch, first_path_batch):
    # Same B detector on the archived Full channel. The smaller crossing index
    # comes from the two ports' own 30% peak thresholds.
    cir = cir_batch(on["Hrf"])
    amp = np.abs(cir)
    tap = np.argmax(amp >= 0.30 * amp.max(axis=1, keepdims=True), axis=1).min(axis=1)
    native = first_path_batch(cir, 1950000)
    np.testing.assert_allclose(on["z"][:, 0], native["index"] * DISTANCE_PER_TAP_M, rtol=0, atol=1e-9)
    np.testing.assert_allclose(on["z"][:, 1], native["s"], rtol=0, atol=1e-10)
    p = amp[np.arange(len(tap)), tap] ** 2
    return np.column_stack((tap * DISTANCE_PER_TAP_M, (p[:, 0] - p[:, 1]) / p.sum(axis=1)))


def replay(on, z, mask, core, online, model, spec, mode):
    x, P = on["x0"].copy(), on["P0"].copy()
    if mode == "C1":
        x[3] = 0.0
        P[3, :] = 0.0
        P[:, 3] = 0.0
    trace = {name: [] for name in PARITY_FIELDS if name != "mask"}
    for k, obs in enumerate(z):
        rho = np.linalg.norm(x[:2] - np.asarray(spec["anchor"])[:2])
        sigma = np.interp(rho, [0., 1.5, 3., 6., 10.], [.011, .020, .050, .120, .240])
        xp, pp = online.predict(core, x, P, k, on)
        h, H = model.batch(xp[None, :], spec)
        h, H = h[0], H[0]
        R = on["R"][k].copy()
        R[1, 1] += sigma**2
        nu = obs - h - on["muMB"][k]
        if mode != "C2" or not mask[k]:
            x, P, K, S = online.joseph(xp, pp, H, nu, R, bool(mask[k]), 1.)
        else:
            S = H @ pp @ H.T + R
            S = (S + S.T) / 2
            K = np.linalg.solve(S, H @ pp).T
            K[3, 1] = 0.
            x = xp + K @ nu
            x[2] = core.wrap(x[2])
            a = np.eye(4) - K @ H
            P = a @ pp @ a.T + K @ R @ K.T
            P = (P + P.T) / 2
        values = (x, P, xp, pp, h, H, K, nu, S, R)
        for field, value in zip(trace, values, strict=True):
            trace[field].append(value.copy())
    return {name: np.asarray(values) for name, values in trace.items()} | {"mask": mask.copy()}


def parity(replayed, archived):
    errors = {}
    for field in PARITY_FIELDS:
        a = replayed[field].astype(float)
        b = archived[field].astype(float)
        if a.shape != b.shape:
            raise ValueError(f"Shape mismatch for {field}: {a.shape}, {b.shape}")
        errors[field] = float(np.max(np.abs(a - b) / np.maximum(1, np.abs(b))))
    if max(errors.values()) > 1e-10 or errors["mask"] != 0:
        raise ValueError(f"C0 failed archived internal-state parity: {errors}")
    return errors


def score(case, trace, truth, wrap, mode):
    x, P = trace["x"], trace["P"]
    prior, Pprior = trace["prior"], trace["Pprior"]
    e_prior = wrap(prior[:, 2] - truth[:, 2])
    e_post = wrap(x[:, 2] - truth[:, 2])
    xy = x[:, :2] - truth[:, :2]
    covered = np.abs(e_prior) <= Z95 * np.sqrt(Pprior[:, 2, 2])
    sigma = np.degrees(np.sqrt(P[-1, 3, 3]))
    b = np.degrees(x[-1, 3])
    return {
        "case": case, "bias": "B0", "seed": 10, "mode": mode,
        "H_rmse_deg": float(np.sqrt(np.mean(np.degrees(e_post)**2))),
        "XY_rmse_cm": float(100 * np.sqrt(np.mean(np.sum(xy**2, axis=1)))),
        "final_bg_dps": float(b), "final_bg_std_dps": float(sigma),
        "bg_zscore": float(b / sigma) if sigma else None,
        "cov95_all": float(covered.mean()),
        "cov95_last245": float(covered[-245:].mean()),
    }


def checks(trace, mode):
    for key in PARITY_FIELDS:
        if not np.isfinite(trace[key]).all():
            raise ValueError(f"Nonfinite {mode}/{key}")
    P = trace["P"]
    np.testing.assert_allclose(P, P.swapaxes(-1, -2), atol=1e-14, rtol=0)
    assert float(np.linalg.eigvalsh(P).min()) >= -1e-12
    assert not trace["K"][~trace["mask"]].any()
    db = trace["x"][:, 3] - trace["prior"][:, 3]
    db_part = trace["K"][:, 3, :] * trace["nu"]
    np.testing.assert_allclose(db, db_part.sum(axis=1), atol=1e-12, rtol=0)
    if mode == "C1":
        for field in ("x", "prior"):
            assert not trace[field][:, 3].any()
        for field in ("P", "Pprior"):
            assert not trace[field][:, 3, :].any() and not trace[field][:, :, 3].any()
        assert not trace["K"][:, 3, :].any()
    elif mode == "C2":
        assert not trace["K"][:, 3, 1].any()
        assert trace["K"][:, 3, 0].any()


def main():
    argp = argparse.ArgumentParser(description=__doc__)
    for path in ("runtime", "runtime_tree", "inputs", "references", "out"):
        argp.add_argument("--" + path.replace("_", "-"), required=True, type=Path)
    a = argp.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    pins = verify_runtime(a.runtime, a.runtime_tree)
    sys.path.insert(0, str(a.runtime / "src"))
    from qclean_uwb.fp_sc.e0_baseline import SPEC, load_original_model
    from qclean_uwb.drivesim.observation import cir_batch, first_path_batch

    core, online, model, loaded = load_original_model(a.runtime)
    input_hashes = json.loads((a.references / "input_hashes.json").read_text(encoding="utf-8"))["source_hashes"]
    trace_hashes = json.loads((a.references / "trace_hashes.json").read_text(encoding="utf-8"))
    repro, alignment, evidence = {}, {}, {}
    summary, series = [], []
    for route, n in N.items():
        print(f"Load B017 {route}", flush=True)
        case = f"{route}_B0_Full_10"
        on_path, on_sha = bind_input(a.inputs, case, "online.npz", input_hashes)
        ev_path, ev_sha = bind_input(a.inputs, case, "evaluator.npz", input_hashes)
        original_path = a.references / f"{route}_archive.npz"
        original_sha = sha256(original_path)
        expected = trace_hashes[f"{route}/active/B_FROZEN/OFF/{route}_OFF.npz"]
        if original_sha != expected:
            raise ValueError(f"{route}: archived trace SHA mismatch")
        rf_path = a.references / f"{route}_rf.csv"
        rf = pd.read_csv(rf_path).sort_values("k").reset_index(drop=True)
        on, ev, original = npz(on_path), npz(ev_path), npz(original_path)
        t = on["t"]
        assert len(t) == n and np.all(np.diff(t) > 0)
        np.testing.assert_array_equal(rf["k"], np.arange(n))
        for source in (ev["pose_id"], original["pose_id"], rf["pose_id"]):
            np.testing.assert_array_equal(on["pose_id"], source)
        time_diff = {key: float(np.max(np.abs(t - source))) for key, source in
                     {"GT_t": ev["t"], "RF_gallery_t": rf["t_s"], "W0_archived_t": original["t"]}.items()}
        time_diff["DR_increments_dt"] = float(np.max(np.abs(np.diff(t) - on["dt"][1:])))
        assert max(time_diff.values()) <= 1e-3
        np.testing.assert_allclose(ev["truth"], rf[["x_true", "y_true", "yaw_true_rad"]].to_numpy(),
                                   atol=1e-11, rtol=0)
        z = packet_observation(on, cir_batch, first_path_batch)
        np.testing.assert_allclose(z, original["nu"] + original["h"] + original["mu"], atol=1e-10, rtol=0)
        np.testing.assert_allclose(z[:, 0], rf["B_F"] * DISTANCE_PER_TAP_M, atol=1e-9, rtol=0)
        np.testing.assert_allclose(z[:, 1], rf["s_F"], atol=1e-10, rtol=0)
        alignment[route] = {"packets": n, "max_abs_s": time_diff, "pose_id_exact": True,
                            "direct_observation_parity": True}
        evidence[route] = {str(on_path): on_sha, str(ev_path): ev_sha, str(original_path): original_sha,
                           str(rf_path): sha256(rf_path)}
        modes = {}
        for mode in ("C0", "C1", "C2"):
            trace = replay(on, z, original["mask"], core, online, model, SPEC, mode)
            checks(trace, mode)
            row = score(route, trace, ev["truth"], core.wrap, mode)
            if mode == "C0":
                repro[route] = {"fixed_mask_accepted": int(trace["mask"].sum()),
                                "internal_parity": parity(trace, original),
                                "final_bg_dps": row["final_bg_dps"], "cov95_last245": row["cov95_last245"]}
                if route == "R2":
                    assert abs(row["final_bg_dps"] - 0.01216) <= 1e-5 and row["cov95_last245"] == 0
            modes[mode] = row
            print(route, mode, json.dumps(row), flush=True)
            kbs = trace["K"][:, 3, 1]
            nus = trace["nu"][:, 1]
            drift = np.degrees(kbs * nus)
            series.extend({"case": route, "bias": "B0", "seed": 10, "mode": mode,
                           "frame_idx": k, "t_sec": float(time), "accepted": bool(trace["mask"][k]),
                           "K_bg_s_radps_per_s_unit": float(kbs[k]), "nu_s": float(nus[k]),
                           "delta_bg_pol_dps": float(drift[k]), "cumulative_bg_pol_dps": float(total),
                           "bg_posterior_dps": float(bg)}
                          for k, (time, total, bg) in enumerate(zip(t, np.cumsum(drift),
                                                                    np.degrees(trace["x"][:, 3]), strict=True)))
        ref = modes["C0"]["H_rmse_deg"]
        eta_bg = (ref - modes["C1"]["H_rmse_deg"]) / ref
        eta_s = (ref - modes["C2"]["H_rmse_deg"]) / ref
        for row in modes.values():
            summary.append(row | {"eta_bg": eta_bg, "eta_s_to_bg": eta_s})
    write_rows(a.out / "t0_1_bg_isolation.csv", summary)
    write_rows(a.out / "t0_1_bg_timeseries.csv", series)
    dump(a.out / "t0_1_receipt.json", {
        "status": "PASS", "question": "T0-1", "role": "IMPLEMENTER_SELF_CHECK",
        "B017": B017, "trace_commit": ARCHIVED, "runtime_commit": RUNTIME,
        "runtime_tree_sha256": sha256(a.runtime_tree), "runtime_files": pins, "model_hashes": loaded,
        "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
        "argv": sys.argv, "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
        "script_sha256": sha256(Path(__file__)), "reproduction": repro, "alignment": alignment,
        "input_sha256": evidence, "input_hash_lock_sha256": sha256(a.references / "input_hashes.json"),
        "trace_hash_lock_sha256": sha256(a.references / "trace_hashes.json"),
        "output_sha256": {path.name: sha256(path) for path in a.out.glob("*.csv")},
        "score": {"rmse": "posterior, all archived frames", "coverage": "prior, all or last 245, fraction",
                  "C1_bias_zscore": "undefined (0/0)"},
        "anchor_scope": "Only B017's archived SPEC (anchor [10,0,2.65], mount 0); B_FROZEN is detector label",
    })


if __name__ == "__main__":
    main()

