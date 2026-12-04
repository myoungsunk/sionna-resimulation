"""First-pulse (PALO Q_s) features for the N1-N6 Full RT channels — run on Snowball where H_full.npy exists.

usage:
  python3 snowball_pulse_n1n6.py RESULTS_DIR --features OBSERVATION_FEATURES.csv.gz --output OUT_DIR [--routes N1,N2,...] [--batch 64]
  RESULTS_DIR is the completed N1-N6 RT results directory used by extract_n1_n6_cir.py:
      RESULTS_DIR/FREQUENCIES_HZ.npy, RESULTS_DIR/cases/<route>_aB_m0/{SAMPLES.json, H_full.npy}  (H: N x 257 x 2 RX x 2 TX, complex128)
  smoke test without the cross-check: --features none --case-dir DIR (a folder with H_full.npy; frequencies from --freq or the default grid)

Definitions (copied from PALO_Qs_FP_tests.zip pulse/pulse_test.py, sha256 in the manifest; do not change without a new name):
  CIR       Hann window on the 257 bins, 1028-point IFFT (x N_F), TX index 0, both RX ports; tap = 1e9 / (1028 * df) ns (0.499 ns)
  native FP the port with the larger whole-CIR peak; first tap >= 30 % of that port's peak  (== V1 frozen extractor fp_tap)
  B FP      each port's own first 30 % crossing; the earlier of the two (RX0 on ties)
  pulse     from the native FP tap to the first local maximum of the detecting port, then while falling and >= 30 % of that
            maximum; at most 16 taps (find_pulse, core_fraction 0.3)
  features  pulse_n, pooled_rms_ns (summed-power-weighted std of tap times in the pulse), xpr_var_db2 (floor 1e-6), s_sd,
            centroid_gap_ns, peak_gap_ns, abs_s_fp, s_fp
  PALO score p = expit(-4.613746666508227 - 2.9062232570782762 |s_FP| + 7.624927742953656 log1p(pooled_rms_ns)),
            tiers low p < 0.17660110202159943, high p > 0.4628646254230177 (corridor-fit, physical/score_parameters.json)
Added here (worst-case check, not part of the PALO score):
  tap_native_minus_B  native FP tap - B FP tap (late first path picked on the wrong port shows +5 .. +16 taps)
  s_at_B_tap          s at the B tap (the earlier port's view of the first path)
  tap_native20, s_native20     strongest port at 20 % (lower threshold only, same port choice)
  tap_joint30/20, s_joint30/20  port-agnostic detector on the summed power |A|^2+|B|^2 (first tap >= 30 % / 20 % of the summed
                      peak amplitude); detector_compare.py showed it removes the corridor late-first-path cases without the B
                      detector's noise sensitivity
Checks: native tap and s_FP must equal OBSERVATION_FEATURES fp_tap / s_fp (exact tap, |ds| < 1e-9); else the run stops.
Outputs (never overwritten): OUT_DIR/N_PULSE_FEATURES.csv.gz, OUT_DIR/N_PULSE_MANIFEST.json
(v2, 2026-12-04: adds native20 and joint30/20 columns; the PALO columns are unchanged — rerun into a new OUT_DIR, e.g. results/pulse_n1n6_v2)
"""
import argparse, gzip, csv, json, hashlib, datetime, platform, sys
from pathlib import Path
import numpy as np

N_F, N_T = 257, 1028
PALO = dict(intercept=-4.613746666508227, coef_abs_s=-2.9062232570782762, coef_log1p_rms=7.624927742953656,
            q25=0.17660110202159943, q75=0.4628646254230177)
ROUTE_COUNTS = dict(N1=953, N2=941, N3=1341, N4=1274, N5=918, N6=962)
COLS = ["route", "pose_id", "tap_native", "tap_B", "tap_native_minus_B", "port_native", "s_fp", "s_at_B_tap", "tap_native20", "s_native20", "tap_joint30", "s_joint30", "tap_joint20", "s_joint20", "abs_s_fp", "pulse_n",
        "pooled_rms_ns", "xpr_var_db2", "s_sd", "centroid_gap_ns", "peak_gap_ns", "palo_p", "palo_tier"]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def cir(channel):                                   # channel: n x 257 x 2 RX
    return np.fft.ifft(channel * np.hanning(N_F)[None, :, None], n=N_T, axis=1) * N_F


def find_pulse(amp, onset, core_fraction=.3):       # verbatim logic of pulse_test.find_pulse
    stop = min(len(amp), onset + 16)
    crest = onset
    while crest + 1 < stop and amp[crest + 1] > amp[crest]:
        crest += 1
    threshold = core_fraction * amp[crest]
    end = crest
    while end + 1 < stop and amp[end + 1] <= amp[end] and amp[end + 1] >= threshold:
        end += 1
    start = onset
    if core_fraction > .3:
        while start < crest and amp[start] < threshold:
            start += 1
    return slice(start, end + 1)


def xpr_var(p, floor_rel=1e-6):
    total = p.sum(axis=1); w = total / total.sum(); floor = max(total.max() * floor_rel, np.finfo(float).tiny)
    r = 10 * np.log10((p[:, 0] + floor) / (p[:, 1] + floor)); return float(np.dot(w, (r - w @ r) ** 2))


def features(power, amp, onset, port, dt_ns):        # same quantities as pulse_test.features
    p = power[find_pulse(amp[:, port], onset)]; n = len(p); total = p.sum(axis=1); w = total / total.sum()
    times = np.arange(n) * dt_ns; s = (p[:, 0] - p[:, 1]) / total; means = times @ p / p.sum(axis=0)
    return dict(pulse_n=n, pooled_rms_ns=float(np.sqrt(w @ (times - w @ times) ** 2)), xpr_var_db2=xpr_var(p), s_sd=float(np.sqrt(w @ (s - w @ s) ** 2)),
                centroid_gap_ns=float(abs(means[1] - means[0])), peak_gap_ns=float(abs(np.diff(np.argmax(p, axis=0))[0]) * dt_ns), abs_s_fp=float(abs(s[0])))


def process(H, dt_ns):
    rec = cir(H[:, :, :, 0]); amp = np.abs(rec); power = amp ** 2; peak = amp.max(axis=1)          # peak: n x 2
    edge = (amp >= .3 * peak[:, None, :]).argmax(axis=1); i = np.arange(len(rec))
    port = peak.argmax(axis=1); tap = edge[i, port]; portB = edge.argmin(axis=1); tapB = edge[i, portB]
    pp = power[i, tap]; s = (pp[:, 0] - pp[:, 1]) / pp.sum(axis=1); pb = power[i, tapB]; sB = (pb[:, 0] - pb[:, 1]) / pb.sum(axis=1)
    e20 = (amp >= .2 * peak[:, None, :]).argmax(axis=1); t20 = e20[i, port]; p20 = power[i, t20]; s20 = (p20[:, 0] - p20[:, 1]) / p20.sum(axis=1)
    ja = np.sqrt(power.sum(axis=2)); tj = {q: (ja >= q * ja.max(axis=1, keepdims=True)).argmax(axis=1) for q in (.3, .2)}
    sj = {q: (power[i, tj[q], 0] - power[i, tj[q], 1]) / power[i, tj[q]].sum(axis=1) for q in tj}
    out = []
    for j in range(len(rec)):
        f = features(power[j], amp[j], int(tap[j]), int(port[j]), dt_ns)
        p_ = 1 / (1 + np.exp(-(PALO["intercept"] + PALO["coef_abs_s"] * f["abs_s_fp"] + PALO["coef_log1p_rms"] * np.log1p(f["pooled_rms_ns"]))))
        out.append(dict(tap_native20=int(t20[j]), s_native20=float(s20[j]), tap_joint30=int(tj[.3][j]), s_joint30=float(sj[.3][j]), tap_joint20=int(tj[.2][j]), s_joint20=float(sj[.2][j]),
                        tap_native=int(tap[j]), tap_B=int(tapB[j]), tap_native_minus_B=int(tap[j] - tapB[j]), port_native=int(port[j]), s_fp=float(s[j]),
                        s_at_B_tap=float(sB[j]), palo_p=float(p_), palo_tier="low" if p_ < PALO["q25"] else "high" if p_ > PALO["q75"] else "middle", **f))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", type=Path, nargs="?"); ap.add_argument("--features", required=True); ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--routes", default="N1,N2,N3,N4,N5,N6"); ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--case-dir", type=Path); ap.add_argument("--freq", type=Path)
    a = ap.parse_args(); a.output.mkdir(parents=True, exist_ok=True)
    fo = a.output / "N_PULSE_FEATURES.csv.gz"; fm = a.output / "N_PULSE_MANIFEST.json"
    if fo.exists() or fm.exists(): sys.exit(f"output exists, not overwritten: {fo}")
    import pandas as pd
    feat = None if a.features == "none" else pd.read_csv(a.features, usecols=["route", "pose_id", "fp_tap", "s_fp"])
    jobs = []
    if a.case_dir:
        f = np.load(a.freq) if a.freq else 6250.4e6 + 1.95e6 * np.arange(N_F); jobs.append(("SMOKE", a.case_dir / "H_full.npy", None))
    else:
        f = np.load(a.results / "FREQUENCIES_HZ.npy")
        for rt in a.routes.split(","): jobs.append((rt, a.results / "cases" / f"{rt}_aB_m0" / "H_full.npy", a.results / "cases" / f"{rt}_aB_m0" / "SAMPLES.json"))
    if len(f) != N_F or not np.allclose(np.diff(f), f[1] - f[0], rtol=1e-10, atol=1e-5): sys.exit("frequency grid is not 257 uniform bins")
    dt_ns = 1e9 / (N_T * (f[1] - f[0])); man = dict(script=__file__, script_sha256=sha256(__file__), utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                                   argv=sys.argv, numpy=np.__version__, python=platform.python_version(), dt_ns=dt_ns, palo=PALO, cases=[])
    n_mis = 0
    with gzip.open(fo, "xt", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader()
        for rt, hp, sp in jobs:
            H = np.load(hp, mmap_mode="r", allow_pickle=False)
            if H.ndim != 4 or H.shape[1:] != (N_F, 2, 2) or H.dtype != np.complex128: sys.exit(f"unexpected H shape/dtype {H.shape} {H.dtype}: {hp}")
            ids = list(range(len(H)))
            if sp is not None:
                S = json.loads(Path(sp).read_text()); ids = [int(s["pose_id"]) for s in S]
                if rt in ROUTE_COUNTS and len(H) != ROUTE_COUNTS[rt]: sys.exit(f"{rt}: {len(H)} rows, expected {ROUTE_COUNTS[rt]}")
            ref = None if feat is None or rt == "SMOKE" else feat[feat.route == rt].set_index("pose_id")
            stats = dict(route=rt, h_sha256=sha256(hp), rows=len(H), late_tap_ge5=0, tiers=dict(low=0, middle=0, high=0))
            for b in range(0, len(H), a.batch):
                rows = process(np.asarray(H[b:b + a.batch]), dt_ns)
                for k, r in enumerate(rows):
                    pid = ids[b + k]; r.update(route=rt, pose_id=pid)
                    if ref is not None:
                        q = ref.loc[pid]
                        if int(q.fp_tap) != r["tap_native"] or abs(float(q.s_fp) - r["s_fp"]) > 1e-9: n_mis += 1
                    stats["late_tap_ge5"] += int(r["tap_native_minus_B"] >= 5); stats["tiers"][r["palo_tier"]] += 1; w.writerow(r)
            man["cases"].append(stats); print(json.dumps(stats), flush=True)
    man["mismatch_vs_observation_features"] = n_mis; man["features_sha256"] = None if feat is None else sha256(a.features)
    man["output_sha256"] = sha256(fo); fm.write_text(json.dumps(man, indent=1))
    if n_mis: sys.exit(f"{n_mis} rows differ from OBSERVATION_FEATURES (tap or s_fp): definitions do not match, do not use the output")
    print("done", fo)


if __name__ == "__main__":
    main()
