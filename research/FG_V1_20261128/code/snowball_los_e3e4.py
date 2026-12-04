"""VERIFY-LOS-001 E3/E4 extraction on the N1-N6 Full RT channels (run on Snowball where H_full.npy exists).
Plan: VERIFY_LOS_PLAN.md sections 5 (E3, E4) and 9. Handoff: SNOWBALL_HANDOFF_LOS_E3E4.md.
This script only extracts per-packet s values. The judgment (e_s against h_FFD(truth), distance bins, rules) runs locally
from its output, so no truth and no h_FFD are needed here.

usage:
  python3 snowball_los_e3e4.py RESULTS_DIR --features OBSERVATION_FEATURES.csv.gz --output OUT_DIR
                               [--pulse-v2 results/pulse_n1n6_v2] [--routes N1,...,N6] [--pnr 35,25] [--seed 20261204]
  RESULTS_DIR as for snowball_pulse_n1n6.py: RESULTS_DIR/FREQUENCIES_HZ.npy, RESULTS_DIR/cases/<route>_aB_m0/{SAMPLES.json, H_full.npy}
  (H: N x 257 x 2 RX x 2 TX complex128; TX index 0 is used, as in the frozen extractor)
  python3 snowball_los_e3e4.py --selftest     synthetic checks of the fit (no data needed)

Definitions (CIR, native30, native20, joint30: same as snowball_pulse_n1n6.py v2; do not change without a new name):
  CIR        Hann window on the 257 bins, 1028-point IFFT (x 257); tap dt = 1e9 / (1028 df) ns (0.499 ns)
  native30   port with the larger whole-CIR peak; first tap >= 30 % of that port's peak (== OBSERVATION_FEATURES fp_tap)
  s(tap)     (P_RX0 - P_RX1) / (P_RX0 + P_RX1) at that tap
  E3 columns s_n{-2..+2}: s at native30 + k; s_j{-2..+2}: s at joint30 + k; s_native20; s_joint30 (== s_j0)
  rho_hat    sqrt(max(r^2 - 2.2^2, 0)) with r = OBSERVATION_FEATURES range_m (native30 range; under noise shifted by the
             noisy - clean native30 tap difference x dt x c). dz = anchor 2.65 m - tag 0.45 m = 2.2 m (corridor and Office)
  dtau_g     floor-reflection excess delay (sqrt(rho^2 + (2.65 + 0.45)^2) - sqrt(rho^2 + 2.2^2)) / c, from rho_hat
  E4 fit     CIR model on both ports: c_p(n) = a_p0 g(n - tau0) + a_p1 g(n - tau0 - dtau_g), g = the CIR of a unit single path
             (same window and IFFT, so g is exact for a point path). Per candidate tau0 (grid 0.01 tap, anchor - 1 .. anchor + 9 tap)
             the four complex amplitudes are plain least squares; tau0 = argmin of the residual summed over ports.
             Window: taps anchor - 4 .. anchor + 6 + ceil(dtau_g / dt). s_LOS = (|a_00|^2 - |a_10|^2) / (|a_00|^2 + |a_10|^2).
             fit2 = LOS + floor (judgment); fit1 = LOS only (ablation, report only).
             anchor _j = joint30 tap (judgment: port-agnostic, removes the corridor late-first-path cases);
             anchor _n = native30 tap (report only).
             A point path's 30 % crossing lies 5.1 taps before its peak (Hann main lobe), hence the tau0 range.
  noise      cond "clean" (no noise) and "pnr35", "pnr25": complex white Gaussian noise added to H per bin and port, scaled so that
             the per-tap CIR noise power = clean CIR peak power (max over taps and ports) x 10^(-PNR/10). This is the same
             peak-to-noise level as DETECTOR_COMPARE (which added the noise to the CIR taps; here it is added before the window,
             as receiver noise is). Every detector and the fit are rerun on the noisy channel. fp_snr_db = native30 tap power on the
             detecting port / per-tap noise power (reported, not a setting). Noise seed = [seed, route number, PNR, pose index].
Checks (the run stops on failure): clean native30 tap and s_fp equal OBSERVATION_FEATURES fp_tap / s_fp (exact tap, |ds| < 1e-9);
  with --pulse-v2: clean s_native20 and s_joint30 equal N_PULSE_FEATURES (|ds| < 1e-9) and H sha256 equals N_PULSE_MANIFEST.
Outputs (x mode, never overwritten): OUT_DIR/N_LOS_E3E4.csv.gz (one row per route, pose and condition),
  OUT_DIR/N_LOS_E3E4_MANIFEST.json (argv, UTC, code/input sha256, per-route counts and check results).
"""
import argparse, csv, datetime, gzip, hashlib, io, json, platform, sys
from pathlib import Path
import numpy as np

N_F, N_T = 257, 1028
C = 299792458.0
H_ANCHOR, H_TAG = 2.65, 0.45
DZ = H_ANCHOR - H_TAG
ROUTE_COUNTS = dict(N1=953, N2=941, N3=1341, N4=1274, N5=918, N6=962)
WIN = np.hanning(N_F)
D_STEP, D_MIN, D_MAX = 0.01, -25.0, 25.0
D_GRID = np.round(np.arange(D_MIN, D_MAX + D_STEP / 2, D_STEP), 2)
G_TAB = (N_F / N_T) * (np.exp(2j * np.pi * np.outer(D_GRID, np.arange(N_F)) / N_T) @ WIN)   # g(d), d = n - tau in taps
TAU_REL = np.round(np.arange(-1.0, 9.0 + D_STEP / 2, D_STEP), 2)                            # tau0 - anchor, taps
KS = (-2, -1, 0, 1, 2)
COLS = (["route", "pose_id", "cond", "fp_snr_db", "tap_native", "port_native", "tap_joint30", "tap_native20", "rho_hat_m", "dtau_g_ns"]
        + [f"s_n{k:+d}" for k in KS] + [f"s_j{k:+d}" for k in KS] + ["s_native20", "s_joint30"]
        + [f"{m}_{a}_{q}" for a in ("j", "n") for m in ("fit2", "fit1") for q in ("s_los", "tau0_rel", "resid_rel")]
        + ["fit2_j_floor_rel", "fit2_j_cond", "fit2_n_floor_rel", "fit2_n_cond"])


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def cir(H2):                                        # H2: n x 257 x 2 RX  ->  n x 1028 x 2
    return np.fft.ifft(H2 * WIN[None, :, None], n=N_T, axis=1) * N_F


def g(d):                                           # template at offsets d (taps), d on the 0.01 grid
    idx = np.rint((np.asarray(d) - D_MIN) / D_STEP).astype(int)
    if idx.min() < 0 or idx.max() >= len(D_GRID):
        raise ValueError("template offset outside the table")
    return G_TAB[idx]


def detect(rec):
    amp = np.abs(rec); power = amp ** 2; peak = amp.max(axis=1); i = np.arange(len(rec))
    port = peak.argmax(axis=1)
    e30 = (amp >= .3 * peak[:, None, :]).argmax(axis=1); e20 = (amp >= .2 * peak[:, None, :]).argmax(axis=1)
    ja = np.sqrt(power.sum(axis=2)); tj = (ja >= .3 * ja.max(axis=1, keepdims=True)).argmax(axis=1)
    return dict(power=power, port=port, tap=e30[i, port], tap20=e20[i, port], tapj=tj)


def s_at(power_j, tap):
    p = power_j[int(np.clip(tap, 0, N_T - 1))]
    return float((p[0] - p[1]) / (p[0] + p[1])) if p.sum() > 0 else float("nan")   # empty channel (no path) -> nan


def dtau_floor_ns(rho):
    return (np.sqrt(rho ** 2 + (H_ANCHOR + H_TAG) ** 2) - np.sqrt(rho ** 2 + DZ ** 2)) / C * 1e9


def fit(y, n, anchor, delta_tap, two):
    """y: window x 2 ports (complex CIR), n: tap indices of the window. Returns s_los, tau0_rel, resid_rel, floor_rel, cond."""
    tau = anchor + TAU_REL                                              # T
    g0 = g(n[None, :] - tau[:, None])                                   # T x W
    yy = float((np.abs(y) ** 2).sum())
    if not two:
        e0 = (np.abs(g0) ** 2).sum(axis=1)                              # T
        b0 = g0.conj() @ y                                              # T x 2 ports
        a0 = b0 / e0[:, None]
        res = yy - (np.abs(b0) ** 2 / e0[:, None]).sum(axis=1)
        k = int(res.argmin()); p = np.abs(a0[k]) ** 2
        return float((p[0] - p[1]) / p.sum()), float(TAU_REL[k]), float(res[k] / yy), np.nan, np.nan
    g1 = g(n[None, :] - (tau[:, None] + np.round(delta_tap, 2)))
    A = np.stack([g0, g1], axis=2)                                      # T x W x 2 paths
    G = np.einsum("twi,twj->tij", A.conj(), A)                          # T x 2 x 2
    B = np.einsum("twi,wp->tip", A.conj(), y)                           # T x 2 paths x 2 ports
    a = np.linalg.solve(G, B)
    res = yy - np.einsum("tip,tip->t", B.conj(), a).real
    k = int(res.argmin()); p0 = np.abs(a[k, 0]) ** 2; p1 = np.abs(a[k, 1]) ** 2
    return (float((p0[0] - p0[1]) / p0.sum()), float(TAU_REL[k]), float(res[k] / yy), float(p1.sum() / p0.sum()),
            float(np.linalg.cond(G[k])))


def add_noise(H2, pnr_db, rngs):
    pk = (np.abs(cir(H2)) ** 2).max(axis=(1, 2))
    var_tap = pk * 10 ** (-pnr_db / 10)
    var_bin = var_tap / ((N_F / N_T) ** 2 * (WIN ** 2).sum())
    out = H2.copy()
    for j, rng in enumerate(rngs):
        z = rng.standard_normal((N_F, 2)) + 1j * rng.standard_normal((N_F, 2))
        out[j] += np.sqrt(var_bin[j] / 2) * z
    return out, var_tap


def process(H2, r_clean, tap_clean, dt_ns, cond, var_tap=None):
    rec = cir(H2); d = detect(rec); rows = []
    for j in range(len(rec)):
        pw = d["power"][j]; tap = int(d["tap"][j]); tj = int(d["tapj"][j])
        r = r_clean[j] + (tap - tap_clean[j]) * dt_ns * 1e-9 * C if tap_clean is not None else r_clean[j]
        rho = float(np.sqrt(max(r ** 2 - DZ ** 2, 0.0))); dtau = float(dtau_floor_ns(rho)); dtap = dtau / dt_ns
        row = dict(cond=cond, tap_native=tap, port_native=int(d["port"][j]), tap_joint30=tj, tap_native20=int(d["tap20"][j]),
                   rho_hat_m=rho, dtau_g_ns=dtau, s_native20=s_at(pw, d["tap20"][j]), s_joint30=s_at(pw, tj),
                   fp_snr_db=float("inf") if var_tap is None else float(10 * np.log10(pw[tap, d["port"][j]] / var_tap[j])))
        for k in KS:
            row[f"s_n{k:+d}"] = s_at(pw, tap + k); row[f"s_j{k:+d}"] = s_at(pw, tj + k)
        for tag, anchor in (("j", tj), ("n", tap)):
            n = np.arange(max(anchor - 4, 0), min(anchor + 7 + int(np.ceil(dtap)), N_T))
            y = rec[j, n, :]
            s1, t1, r1, _, _ = fit(y, n, anchor, dtap, False)
            s2, t2, r2, fl, cn = fit(y, n, anchor, dtap, True)
            row.update({f"fit1_{tag}_s_los": s1, f"fit1_{tag}_tau0_rel": t1, f"fit1_{tag}_resid_rel": r1,
                        f"fit2_{tag}_s_los": s2, f"fit2_{tag}_tau0_rel": t2, f"fit2_{tag}_resid_rel": r2,
                        f"fit2_{tag}_floor_rel": fl, f"fit2_{tag}_cond": cn})
        rows.append(row)
    return rows


def synth(paths, f0=6250.4e6, df=1.95e6):
    """paths: list of (delay_ns, amp_port0, amp_port1). Returns 1 x 257 x 2 H."""
    f = f0 + df * np.arange(N_F); H = np.zeros((1, N_F, 2), complex)
    for tau, a0, a1 in paths:
        ph = np.exp(-2j * np.pi * f * tau * 1e-9); H[0, :, 0] += a0 * ph; H[0, :, 1] += a1 * ph
    return H, 1e9 / (N_T * df)


def selftest():
    """Exact-model checks: (1) single path -> fit1 and fit2 recover s; (2) LOS + floor at the assumed delay -> fit2 recovers s_LOS
    while the FP tap s is biased; (3) noise at PNR 25 dB runs and stays finite."""
    ok = True
    for rho in (1.0, 3.0, 6.0, 9.0):
        r = float(np.hypot(rho, DZ)); tau = r / C * 1e9; dt = dtau_floor_ns(rho)
        sL = 0.3; aL = (np.sqrt((1 + sL) / 2), np.sqrt((1 - sL) / 2) * np.exp(1j * 0.7))
        aF = (0.6 * np.exp(1j * 2.1) * np.sqrt(0.2), 0.6 * np.exp(-1j * 0.4) * np.sqrt(0.8))   # floor: s_F = -0.6
        for name, paths in (("1path", [(tau, *aL)]), ("2path", [(tau, *aL), (tau + dt, *aF)])):
            H, dt_ns = synth(paths)
            row = process(H, np.array([r]), None, dt_ns, "clean")[0]
            e2 = abs(row["fit2_j_s_los"] - sL); e1 = abs(row["fit1_j_s_los"] - sL); ef = abs(row["s_n+0"] - sL)
            good = e2 < 2e-3 and (name == "2path" or e1 < 2e-3)
            ok &= good
            print(f"rho {rho:4.1f} {name}: |e| fit2 {e2:.1e}  fit1 {e1:.1e}  FP tap {ef:.3f}  floor_rel {row['fit2_j_floor_rel']:.3f}"
                  f"  cond {row['fit2_j_cond']:.1f}  {'ok' if good else 'FAIL'}")
    H, dt_ns = synth([(10.0, 0.8, 0.4), (10.0 + dtau_floor_ns(6.0), 0.3, -0.3)])
    Hn, vt = add_noise(H, 25, [np.random.default_rng(1)])
    row = process(Hn, np.array([3.0]), None, dt_ns, "pnr25", vt)[0]
    fin = all(np.isfinite(row[c]) for c in COLS if c.startswith(("fit", "s_")))
    print("noise run finite:", fin, f"fp_snr_db {row['fp_snr_db']:.1f}")
    return ok and fin


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", type=Path, nargs="?"); ap.add_argument("--features"); ap.add_argument("--output", type=Path)
    ap.add_argument("--pulse-v2", type=Path); ap.add_argument("--routes", default="N1,N2,N3,N4,N5,N6")
    ap.add_argument("--pnr", default="35,25"); ap.add_argument("--seed", type=int, default=20261204)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(0 if selftest() else 1)
    if not (a.results and a.features and a.output):
        ap.error("RESULTS_DIR, --features and --output are required (or --selftest)")
    import pandas as pd
    a.output.mkdir(parents=True, exist_ok=True)
    fo = a.output / "N_LOS_E3E4.csv.gz"; fm = a.output / "N_LOS_E3E4_MANIFEST.json"
    if fo.exists() or fm.exists():
        sys.exit(f"output exists, not overwritten: {fo}")
    if not selftest():
        sys.exit("selftest failed")
    feat = pd.read_csv(a.features, usecols=["route", "pose_id", "fp_tap", "s_fp", "range_m"])
    pulse = pman = None
    if a.pulse_v2:
        pulse = pd.read_csv(a.pulse_v2 / "N_PULSE_FEATURES.csv.gz", usecols=["route", "pose_id", "s_native20", "s_joint30"])
        pman = {c["route"]: c["h_sha256"] for c in json.loads((a.pulse_v2 / "N_PULSE_MANIFEST.json").read_text())["cases"]}
    f = np.load(a.results / "FREQUENCIES_HZ.npy")
    if len(f) != N_F or not np.allclose(np.diff(f), f[1] - f[0], rtol=1e-10, atol=1e-5):
        sys.exit("frequency grid is not 257 uniform bins")
    dt_ns = 1e9 / (N_T * (f[1] - f[0])); pnrs = [int(p) for p in a.pnr.split(",") if p]
    man = dict(script=__file__, script_sha256=sha256(__file__), utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
               argv=sys.argv, numpy=np.__version__, python=platform.python_version(), dt_ns=dt_ns, pnr_db=pnrs, seed=a.seed,
               features_sha256=sha256(a.features), selftest="pass", cases=[])
    fail = []
    with open(fo, "xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz, io.TextIOWrapper(gz, newline="") as fh:   # mtime 0: same bytes on rerun
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader()
        for rt in a.routes.split(","):
            case = a.results / "cases" / f"{rt}_aB_m0"; hp = case / "H_full.npy"
            H = np.load(hp, mmap_mode="r", allow_pickle=False)
            if H.ndim != 4 or H.shape[1:] != (N_F, 2, 2) or H.dtype != np.complex128:
                sys.exit(f"unexpected H shape/dtype {H.shape} {H.dtype}: {hp}")
            if len(H) != ROUTE_COUNTS[rt]:
                sys.exit(f"{rt}: {len(H)} rows, expected {ROUTE_COUNTS[rt]}")
            ids = [int(s["pose_id"]) for s in json.loads((case / "SAMPLES.json").read_text())]
            ref = feat[feat.route == rt].set_index("pose_id").loc[ids]
            H2 = np.asarray(H[:, :, :, 0]); hsha = sha256(hp)
            st = dict(route=rt, rows=len(H), h_sha256=hsha, h_sha256_matches_pulse_v2=None if pman is None else pman.get(rt) == hsha)
            if pman is not None and not st["h_sha256_matches_pulse_v2"]:
                fail.append(f"{rt}: H sha256 differs from pulse v2 manifest")
            clean = process(H2, ref.range_m.to_numpy(), None, dt_ns, "clean")
            mis = sum(int(rw["tap_native"] != int(q.fp_tap) or abs(rw["s_n+0"] - float(q.s_fp)) > 1e-9)
                      for rw, (_, q) in zip(clean, ref.iterrows()))
            st["mismatch_vs_observation_features"] = mis
            if mis:
                fail.append(f"{rt}: {mis} rows differ from OBSERVATION_FEATURES")
            if pulse is not None:
                pq = pulse[pulse.route == rt].set_index("pose_id").loc[ids]
                mp = int(sum(abs(rw["s_native20"] - x) > 1e-9 or abs(rw["s_joint30"] - y) > 1e-9
                             for rw, x, y in zip(clean, pq.s_native20, pq.s_joint30)))
                st["mismatch_vs_pulse_v2"] = mp
                if mp:
                    fail.append(f"{rt}: {mp} rows differ from pulse v2 (native20/joint30)")
            out = {"clean": clean}
            tap_clean = np.array([rw["tap_native"] for rw in clean])
            for p in pnrs:
                rngs = [np.random.default_rng([a.seed, int(rt[1:]), p, j]) for j in range(len(H2))]
                Hn, vt = add_noise(H2, p, rngs)
                out[f"pnr{p}"] = process(Hn, ref.range_m.to_numpy(), tap_clean, dt_ns, f"pnr{p}", vt)
            for cond, rows in out.items():
                for pid, rw in zip(ids, rows):
                    rw.update(route=rt, pose_id=pid); w.writerow(rw)
            st["fp_snr_db_median"] = {c: float(np.median([rw["fp_snr_db"] for rw in rows])) for c, rows in out.items() if c != "clean"}
            man["cases"].append(st); print(json.dumps(st), flush=True)
    man["output_sha256"] = sha256(fo); man["failures"] = fail
    fm.write_text(json.dumps(man, indent=1))
    if fail:
        sys.exit("checks failed, do not use the output: " + "; ".join(fail))
    print("done", fo)


if __name__ == "__main__":
    main()
