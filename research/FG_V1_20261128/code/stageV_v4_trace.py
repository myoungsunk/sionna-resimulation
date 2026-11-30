"""VERIFY-HC-001 v2 V4 descriptive trace comparison. No estimator replays."""
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from common import FGV1, OUT, TRACE, env
from fgx import wrap

RESULTS = Path(OUT)
DATA = RESULTS / "corr_check/N_HFFD.csv.gz"
MODEL = RESULTS / "STAGEU_MODEL.json"
V23 = RESULTS / "STAGEV_SUMMARY_V23.json"
MIRROR = RESULTS / "STAGEV_MIRROR.json"
OUT_V4 = RESULTS / "STAGEV_V4_MECHANISM.json"
DERIVATIVE_MIN = 1e-8
MIN_PAIRS = 30
n = 400


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text())


def correlations(heading, delta, max_lag):
    """Positive lag compares the s-derived error to a later heading error."""
    candidates = []
    for lag in range(-max_lag, max_lag + 1):
        x, y = (delta[:-lag], heading[lag:]) if lag > 0 else (
            (delta[-lag:], heading[:lag]) if lag < 0 else (delta, heading))
        keep = np.isfinite(x) & np.isfinite(y)
        x, y = x[keep], y[keep]
        if len(x) < MIN_PAIRS or np.ptp(x) == 0 or np.ptp(y) == 0:
            continue
        r = float(np.corrcoef(x, y)[0, 1])
        if np.isfinite(r):
            candidates.append(dict(lag_pkt=lag, r=r, pairs=len(x)))
    zero = next((result for result in candidates if result["lag_pkt"] == 0), None)
    peak = max(candidates, key=lambda row: (abs(row["r"]), -abs(row["lag_pkt"])), default=None)
    return zero, peak


def smooth_delta(delta, lo):
    finite = np.isfinite(delta)
    vals = np.r_[0., np.cumsum(np.where(finite, delta, 0.))]
    cnt = np.r_[0, np.cumsum(finite)]
    end = np.arange(len(delta)) + 1
    counts = cnt[end] - cnt[lo]
    return np.divide(vals[end] - vals[lo], counts,
                     out=np.full_like(delta, np.nan), where=counts > 0)


model = read(MODEL)
source = pd.read_csv(DATA)
run_summary = read(V23)["H7"]
theta = read(MIRROR)["routes"]
native = env()
an = np.asarray(native["spec"]["anchor"])
DZ = float(model["dz"])
tab = np.asarray(model["mu_table"]["rows"])
sig_alpha0 = float(model["sigma_alpha0"]["rad"])
rows = []
route_meta = {}
inputs = {str(p.relative_to(FGV1)): sha(p) for p in (DATA, MODEL, V23, MIRROR)}
for rt in sorted({row["route"] for row in run_summary["runs"]}):
    tp = FGV1 / f"packets_n/truth/{rt}.npz"
    T = np.load(tp)["truth"]
    h, jac = native["model"].batch(np.c_[T[:n], np.zeros(n)], native["spec"])
    j = jac[:, 1, 2]
    rho = np.linalg.norm(T[:, :2] - an[:2], axis=1)
    a0, a2, b2 = [np.interp(rho, tab[:, 0], tab[:, i]) for i in (1, 2, 3)]
    mu = a0 + a2 * np.cos(2 * T[:, 2]) + b2 * np.sin(2 * T[:, 2])
    fold = model["folds"][rt]
    knots = np.asarray(fold["elev_knots_deg"])[::-1]
    logs2 = np.asarray(fold["log_sigma2_s_at_elev_knots"])[::-1]
    sigma = np.sqrt(np.exp(np.interp(np.rad2deg(np.arctan2(DZ, rho)), knots, logs2)))
    step = np.r_[0., np.linalg.norm(np.diff(T[:n, :2], axis=0), axis=1)]
    s = np.cumsum(step * rho[:n] / np.hypot(rho[:n], DZ))
    length = float(fold["L_s0_scaled"]["L"])
    lo = np.searchsorted(s, s - length)
    max_lag = int(np.ceil(length / np.median(np.diff(s)[np.diff(s) > 0])))
    htab = source[source.route == rt].set_index("pose_id")
    inputs[str(tp.relative_to(FGV1))] = sha(tp)
    residuals = {}
    discrepancies = []
    for result in run_summary["runs"]:
        if result["route"] != rt:
            continue
        rp = RESULTS / "stageV/neval" / result["file"]
        d = read(rp)
        seed = d["seed"]
        if seed not in residuals:
            pp = FGV1 / f"packets_n/{d['cond']}/seed{seed}/{rt}_partial.npz"
            with np.load(pp) as packet:
                h_ref = htab.loc[packet["pose_id"]].h_s.to_numpy()
                residuals[seed] = packet["z"][:, 1] - h_ref - mu
            discrepancies.append(float(np.max(np.abs(h_ref[:n] - h[:, 1]))))
            inputs[str(pp.relative_to(FGV1))] = sha(pp)
        e = residuals[seed]
        mode = d["zmode"]
        if mode in ("no_s", "no_both"):
            e = np.zeros_like(e)
        elif mode == "flip_s":
            e = -e
        elif mode == "perm":
            B = d["B"]
            rng = np.random.default_rng([7704, int(rt[1:]), seed, B, d["rep"]])
            blocks = np.split(e / sigma, np.arange(B, len(e), B))
            e = np.concatenate([blocks[i] for i in rng.permutation(len(blocks))]) * sigma
        else:
            assert mode in ("orig", "no_r")
        delta = np.divide(e[:n], j, out=np.full(n, np.nan), where=np.abs(j) >= DERIVATIVE_MIN)
        smooth = smooth_delta(delta, lo)
        tr = Path(TRACE) / ("stageV_neval_" + rp.stem + ".npz")
        with np.load(tr) as trajectory:
            err = wrap(trajectory["x"][:, 2] - T[:n, 2])
            mask = err ** 2 / (trajectory["P"][:, 2, 2] + sig_alpha0 ** 2) > 10.827566170662733
        changes = np.flatnonzero(np.diff(np.r_[False, mask, False]))
        i, k = max(zip(changes[::2], changes[1::2]), key=lambda pair: pair[1] - pair[0])
        assert k - i == d["floor"]["nh_lock1083_max"] >= 50
        zero, peak = correlations(err[i:k], smooth[i:k], min(max_lag, k - i - MIN_PAIRS))
        rows.append(dict(
            file=result["file"], route=rt, seed=seed, arm=d["arm"], zmode=mode,
            h7_mirror=result["mirror"], capture_start_pkt=int(i), capture_stop_exclusive_pkt=int(k),
            correlation_at_zero_lag=zero, peak_abs_correlation=peak, trace_sha256=sha(tr),
        ))
    assert max(discrepancies) < 1e-9
    route_meta[rt] = dict(
        L_s0_m=length, lag_limit_pkt=max_lag, masked_small_derivative_packets=int(np.sum(np.abs(j) < DERIVATIVE_MIN)),
        h_s_max_abs_difference=max(discrepancies), mirror_geometry=theta[rt],
    )
assert len(rows) == run_summary["n_failing_runs"]
result = dict(
    question="VERIFY-HC-001", phase="V4", descriptive_only=True,
    source_commit="4b100b56c7a79b8b3bc13a8ed03ba98c7b0351c2",
    utc=dt.datetime.now(dt.timezone.utc).isoformat(), code_sha256=sha(__file__),
    inputs_sha256=inputs,
    method=dict(
        delta="actual (including V2/V3 interventions) truth e_s divided by FFD s Jacobian w.r.t. yaw at truth",
        smoothing="trailing mean within one frozen L_s0 of effective travel (step times true rho / hypot(rho,DZ))",
        capture="longest contiguous floor heading NEES above the pinned threshold, first on tie",
        lag="Pearson r at zero and greatest abs(r) within one L_s0 in median moving packets; positive if heading follows",
        minimum_overlap=MIN_PAIRS, derivative_min_abs=DERIVATIVE_MIN, null="insufficient overlap or degenerate correlation",
    ),
    h7_source="results/STAGEV_SUMMARY_V23.json", routes=route_meta,
    n_runs=len(rows), rows=sorted(rows, key=lambda d: d["file"]),
)
with OUT_V4.open("x") as f:
    json.dump(result, f, indent=2, allow_nan=False)
    f.write("\n")
print(f"V4 mechanism comparison: {len(rows)} failing FG traces; H7 is unchanged.")

