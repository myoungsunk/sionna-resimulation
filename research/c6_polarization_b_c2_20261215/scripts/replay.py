"""Replay one C6 window with the archived EKF and compare all six arms to the release."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile

for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
META = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
COLS = META["reference_metric_order"]
SEEDS = np.arange(10, 30)


def check_inputs(root, route):
    """Use a trusted checkout. Check the inputs before importing code or loading pickles."""
    other = "C2" if route == "B" else "B"
    for name, expected in META["input_sha256"].items():
        if f"/inputs/{other}/" in name:
            continue
        path = root / name
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        if digest != expected:
            raise ValueError(f"Input mismatch: {name}. Check Git LFS and line endings.")


def policies(rs, old, cont, out):
    historical, _ = old.station_policies(out, rs)
    coeff = pd.read_csv(out / "station_model_recal.csv").set_index(["calibration", "station"])
    result = {}
    for cal in ("PRIMARY", "CURRENT"):
        # CURRENT keeps the published coefficients at native precision.
        stations = rs.ST.copy(deep=True)
        if cal == "PRIMARY":
            stations[cont.COEFFICIENTS] = coeff.loc[cal].loc[
                stations.station, cont.COEFFICIENTS
            ].to_numpy(float)
        merged = cont.merge_26_to_22_stations(stations)
        if (len(stations), len(merged)) != (26, 22):
            raise ValueError("Unexpected station grid")
        result[cal] = rs.Model4(merged, "M5", "elev"), historical[cal, "M5"][1]
    return result


def replay(root, run, basis, scratch):
    check_inputs(root, run)
    base = root / "awpl_rxlevel_recal_mw_20261213"
    snap = root / "cir_ekf_b_c2_20261215"
    stage, out = snap / "stage", base / "out"
    sys.path[:0] = [str(base), str(snap / "work/cont")]
    import run_recal_ekf as old
    import ekf_v3_model_continuity_test as cont

    rs = old.baseline(stage, scratch)
    ekf, hooks = cont.build_instrumented_ekf(rs)
    cfg = next(c for c in cont.CONFIGS if c["name"] == META["config"]["config"])
    if not (hooks["cont_r_supported"] and hooks["rrr_hooks"] == 1 and cfg["cont_r"]
            and cfg["grid"] == "st22_lin" and cfg["kappa_r"] == 6.98
            and cont.KAPPA_S_BASE == 7.309 and cfg["rss_mode"] == "matched"):
        raise ValueError("C6 configuration mismatch")

    models = policies(rs, old, cont, out)
    u, truth, x, obs = old.drive_input(out, stage, rs, run)
    _, t0, t1, _ = next(
        v for v in old.segment_definitions(rs, run, x, truth) if v[0] == basis
    )
    info = next(d for d in META["runs"] if d["route"] == run and d["basis"] == basis)
    np.testing.assert_allclose([t0, t1], info["window_mono_s"], atol=1e-9, rtol=0)
    np.testing.assert_array_equal(
        [len(x), np.isfinite(obs[:, 0]).sum()],
        [info["pre_window_txn_count"], info["pre_window_valid_s"]],
    )
    ref = pd.read_csv(snap / "outputs/ekf_v3_continuity_out/02_continuity_per_seed.csv")
    ref = ref[(ref.run == run) & (ref.basis == basis) & (ref.model == "M5")
              & (ref.arm == "H2") & (ref.config == cfg["name"])
              & (ref.method == "PRIMARY")].sort_values("seed")
    h0 = pd.read_csv(out / "ekf_recal_summary.csv")
    h0 = h0[(h0.run == run) & (h0.basis == basis) & (h0.model == "M5")
            & (h0.arm == "H0") & (h0.segment == "full")]
    saved = pd.read_csv(HERE / "per_seed.csv")
    stats = pd.read_csv(HERE / "summary.csv")
    times = {}
    results = []
    for arm in ("H2", "H0", "H1"):
        for cal in ("PRIMARY", "CURRENT"):
            model, rss = models[cal]
            per, _, _, tr = ekf(
                U=u, X=x.assign(s=obs[:, old.CALIBRATIONS.index(cal)]), Tr=truth,
                model=model, arm=arm, t0=t0, t1=t1, rss=rss,
                rrr=cfg["kappa_r"] * rs.RR["elev"], dyf=cont.DYF, variant="A",
                kappa_s=cont.KAPPA_S_BASE, zupt=True, s_far_off=False,
                cont_r=True, record_seeds=None,
            )
            diag = tr[-1]
            np.testing.assert_array_equal(per.seed, SEEDS)
            np.testing.assert_array_equal(times.setdefault("eval", tr[0]), tr[0])
            if not all(np.isfinite(v).all() for v in tr[:7]):
                raise ValueError("Non-finite trace")
            for channel, active in (("r", arm != "H0"), ("s", arm == "H2")):
                stamps = diag["nis_t"][channel]
                if (diag["nupd"][channel] > 0) != active:
                    raise ValueError("Unexpected update channel")
                if active:
                    np.testing.assert_array_equal(times.setdefault(channel, stamps), stamps)
            if cal == "PRIMARY":
                previous = tr
            elif arm != "H2":
                for v, w in zip(previous[:7], tr[:7]):
                    np.testing.assert_array_equal(v, w)
                for key in ("nis_r", "nis_s"):
                    np.testing.assert_array_equal(previous[-1][key], diag[key])

            sm, rows = cont.summarize_run(
                run, basis, "full", t0, t1, False, cfg, "M5", arm, cal, tr, per
            )
            actual = pd.DataFrame(rows)[COLS].to_numpy()
            if arm == "H2" and cal == "PRIMARY":
                np.testing.assert_array_equal(ref.seed, SEEDS)
                np.testing.assert_allclose(actual, ref[COLS].to_numpy(), atol=1e-8, rtol=0)
            if arm == "H0":
                old_row = h0.loc[h0.calibration == cal, COLS[:4]].to_numpy()[0]
                np.testing.assert_allclose(np.median(actual, axis=0)[:4], old_row,
                                           atol=1e-8, rtol=0)
            key = dict(run=run, basis=basis, arm=arm, calibration=cal)
            target = saved.loc[(saved[list(key)] == pd.Series(key)).all(axis=1)].sort_values("seed")
            np.testing.assert_array_equal(target.seed, SEEDS)
            np.testing.assert_allclose(actual, target[COLS].to_numpy(), atol=1e-8, rtol=0)
            row = stats.loc[(stats[list(key)] == pd.Series(key)).all(axis=1)].iloc[0]
            np.testing.assert_array_equal(
                [len(tr[0]), len(diag["nis_t"]["r"]), len(diag["nis_t"]["s"]),
                 diag["rej"]["r"], diag["rej"]["s"], sm["mirror_seeds"]],
                [row.n_eval, row.n_range_per_seed, row.n_polarization_per_seed,
                 row.range_rejections_all_seeds, row.polarization_rejections_all_seeds,
                 row.mirror_seeds],
            )
            results.append({**key, **dict(zip(COLS, np.median(actual, axis=0)))})
    return pd.DataFrame(results).sort_values(["arm", "calibration"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", choices=("B", "C2"))
    parser.add_argument("basis", choices=("R2", "box"))
    parser.add_argument("--research-root", type=Path, default=HERE.parent)
    args = parser.parse_args()
    research = args.research_root.resolve()
    with tempfile.TemporaryDirectory(prefix="c6_replay_") as cache:
        with contextlib.chdir(cache), contextlib.redirect_stdout(io.StringIO()):
            table = replay(research, args.route, args.basis, Path(cache))
    print(table.to_string(index=False))
    print("PASS: 120 per-seed rows and archived controls")
