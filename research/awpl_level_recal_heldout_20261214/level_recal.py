"""Rule LEVEL of PREREGISTERED_PLAN_LEVEL_HELDOUT_20261214.md (section 2) and its two-stage execution (section 4).

Rule, per transaction (station sweep and drives alike):
  m        = max over ports of the dB mean of rx_dbm_uncorrected of the receptions that enter s (non-POLL)
  w        = clip((m - (L - 1)) / 2, 0, 1)
  fp_LEVEL = w * fp_curve + (1 - w) * fp_CURRENT        per reception, in dB
  curve PRIMARY or SENS (recal.py of d74370a), fp_CURRENT = recal.fp_current (the existing dw1000_power_dbm correction).
Everything after that is d74370a unchanged: station = 4-decimal rounding, per-port dB mean, tanh form, pose mean over
transactions, d74370a pose eligibility; drives = per-port mW mean, s = (A - B)/(A + B) rounded to 5 decimals.
Transactions whose receptions lack rx_dbm_uncorrected are excluded from every calibration, CURRENT included,
as d74370a does (s_common_valid).

usage:
  python -I level_recal.py stageA --recal <d74370a code dir with out/> --stage <fd350ad stage> --probes <probes.pkl>
         --eq5 <station_sweep_eq5.py> --bc2-data <data/b_c2_r13_20261211> --sr-data <data/short_routes_20261211>
         --sr-root <SR_ROOT> --sr-work <SR_WORK> --rs-repro <dir with run_rs outputs> --work <scratch> --out <out dir>
  python -I level_recal.py stageB  (same arguments) --runs <comma list>       -> out/ekf_level_parts/<runs>.csv
  python -I level_recal.py judge   --out <out dir>                            -> ekf_level_summary.csv, level_judgement.txt
"""
import argparse
import hashlib
import inspect
import json
import math
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

CALS = ("CURRENT", "LEVEL", "LEVEL_LO", "LEVEL_HI", "LEVEL_SENS")
VARIANTS = {"LEVEL": ("PRIMARY", -86.416), "LEVEL_LO": ("PRIMARY", -87.416),
            "LEVEL_HI": ("PRIMARY", -85.416), "LEVEL_SENS": ("SENS", -86.416)}
HELDOUT = ("A1_R19B", "A2_R20", "B_SEAM055_R20", "C2S_R20", "S1_R18")
REFERENCE = ("B", "C2", "A2_R19B", "S2_R18")
PLAN_TABLE = {"A1_R19B": (5.07, 5.14), "A2_R20": (4.09, 6.05), "B_SEAM055_R20": (7.76, 7.18),
              "C2S_R20": (4.53, 4.19), "S1_R18": (7.16, 5.13)}
ARMS = ("H0", "H1", "H2", "H2s")
MODELS = ("M5", "M4")
ZONES = ("near", "mid", "far")
THRESHOLD = 1e-6
TIE = 0.5
KAPPA_CURRENT = 7.309
BC2_RAW = {   # order and hashes as drive_recal.py / load_rec.py (later files supersede duplicate txn ids)
    "B": [("RECOVERY_B_R13_20261211/capture/rf_stream/route_001/route_207603670/point_0001/attempt_01/tag_raw.rfb5",
           "6b010476f7c9e9c3fa06f453a5d69ef2d7343d1cc74d1d52ac4f5655d4e94b12"),
          ("RECOVERY_B_R13_20261211/capture/rf_stream/route_001.piece_0002/tag_raw.rfb5",
           "1f186f99aba5f09e742b0ef00c39d794f1d9dfdc68ead931437ad1008ee38561")],
    "C2": [("C2/collection/capture/rf_stream/route_001/route_1489517081/point_0001/attempt_01/tag_raw.rfb5",
            "847238ff03ca36b8027dcc35d0f7a43e9a51d067168134665c23654b35fe5c14")],
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def weight(m, level):
    return np.clip((np.asarray(m, float) - (level - 1.0)) / 2.0, 0.0, 1.0)


class Curves:
    def __init__(self, recal):
        self.fp_current, self.fp_recal = recal.fp_current, recal.fp_recal

    def fp(self, name, fp_unc, rx_unc, m=None):
        """Per-reception corrected FP (dB) for a calibration; m is the transaction level for each reception."""
        fp_unc = np.asarray(fp_unc, float)
        if name == "CURRENT":
            return self.fp_current(fp_unc)
        if name in ("PRIMARY", "SENS"):
            return self.fp_recal(fp_unc, np.asarray(rx_unc, float), name)
        curve, level = VARIANTS[name]
        w = weight(m, level)
        return w * self.fp_recal(fp_unc, np.asarray(rx_unc, float), curve) + (1 - w) * self.fp_current(fp_unc)


def wclass(w):
    w = np.asarray(w, float)
    return np.where(w <= 0, "w0", np.where(w >= 1, "w1", "mid"))


def share_rows(frame, keys, extra):
    rows = []
    for key, g in frame.groupby(keys, dropna=False):
        key = key if isinstance(key, tuple) else (key,)
        for name in VARIANTS:
            c = wclass(g[f"w_{name}"])
            rows.append({**extra, **dict(zip(keys, key)), "variant": name, "n_txn": len(g),
                         "share_w0": float(np.mean(c == "w0")), "share_mid": float(np.mean(c == "mid")),
                         "share_w1": float(np.mean(c == "w1"))})
    return rows


# --------------------------------------------------------------------------- station sweep
def station_points(args, curves, recal_out):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "awpl_rxlevel_recal_vs_rt_20261213" / "band_m88_m95"))
    from station_repro import drop_bad_txn, pose_s
    p = pd.read_pickle(args.probes)
    q = drop_bad_txn(p)
    published = pd.read_csv(recal_out / "station_sweep_points_recal.csv")
    key = ["station", "rf_dir"]
    pub = published.set_index(key)

    gate = []
    for name, frame in (("CURRENT", p), ("PRIMARY", q), ("SENS", q)):
        s = pose_s(frame, curves.fp(name, frame.fp_unc.values, frame.rx_unc.values)).rename_axis(key)
        j = pub.join(s, how="left")
        ok = j[f"s_{name}"].notna()
        d = (j["mean"] - j[f"s_{name}"]).abs()[ok]
        gate.append(dict(gate="station_pose_s", calibration=name, n_poses=int(ok.sum()), max_abs_delta=float(d.max()),
                         n_ge_1e_6=int((d >= THRESHOLD).sum()), passed=bool((d < THRESHOLD).all() and d.notna().all())))

    # transaction level m over the receptions that enter s (both ports present)
    lvl = q.groupby(["new_name", "rf_dir", "txn", "ctrl"]).rx_unc.mean().unstack("ctrl")
    lvl = lvl.dropna()
    m = lvl.max(axis=1).rename("m")
    q = q.merge(m.reset_index(), on=["new_name", "rf_dir", "txn"], how="left")
    table = published.drop(columns=[c for c in published if c.endswith(("_PRIMARY", "_SENS"))])
    for name in VARIANTS:
        s = pose_s(q, curves.fp(name, q.fp_unc.values, q.rx_unc.values, q.m.values)).rename_axis(key).reset_index()
        j = table[key].merge(s, on=key, how="left")
        table[f"s_{name}"] = np.where(table.eligible_recal, j["mean"], np.nan)
        table[f"packet_std_{name}"] = np.where(table.eligible_recal, j["std"], np.nan)
        cnt = j["count"].where(table.eligible_recal)
        if not (cnt[table.eligible_recal] == table.n_transactions_common[table.eligible_recal]).all():
            raise ValueError(f"{name}: station transaction support differs from d74370a common support")
    txn_w = m.reset_index().rename(columns={"new_name": "station"})
    for name, (_, level) in VARIANTS.items():
        txn_w[f"w_{name}"] = weight(txn_w.m, level)
    txn_w = txn_w.merge(table[key + ["dx_m", "eligible_recal"]], on=key, how="left")
    return table, pd.DataFrame(gate), txn_w


def station_models(args, table, modes, dest):
    sys.path.insert(0, str(args.recal))
    import station_recal as SR
    if not getattr(SR, "_level_patched", False):
        src = inspect.getsource(SR.station_models)
        old = "len(models) != 3 * 26 or len(rows) != 3 * 2 * 3"
        if src.count(old) != 1:
            raise ValueError("station_models size check changed upstream")
        exec(compile(src.replace(old, "len(models) != len(MODES) * 26 or len(rows) != len(MODES) * 2 * 3"),
                     "<station_recal.station_models, size check by mode count>", "exec"), SR.__dict__)

        def published_eq5():
            import ast
            source = Path(args.eq5).read_bytes().replace(b"\r\n", b"\n")
            blob = hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()
            if blob != "a091b2552a0cbf6e2f38105bd2cbbc4d95db5559":
                raise ValueError(f"Unexpected EQ5 code blob {blob}")
            body = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name in ("model", "eq5", "port_fit")]
            ns = dict(np=np, least_squares=SR.least_squares, RHO_MAX=0.999)
            exec(compile(ast.Module(body=body, type_ignores=[]), "station_sweep_eq5.py", "exec"), ns)
            return ns["port_fit"], ns["eq5"]

        SR.published_eq5 = published_eq5
        SR._level_patched = True
    SR.MODES = tuple(modes)
    dest.mkdir(parents=True, exist_ok=False)
    SR.OUT = dest
    SR.station_models(table, args.stage)
    return pd.read_csv(dest / "station_model_recal.csv"), pd.read_csv(dest / "zone_table_recal.csv")


# --------------------------------------------------------------------------- drives
def drive_sources(args, run):
    if run in BC2_RAW:
        return [(Path(args.bc2_data) / rel, digest) for rel, digest in BC2_RAW[run]]
    base = Path(args.sr_data) / run / "F6_execute_E1" / "collection" / "capture" / "rf_stream"
    files = sorted(base.glob("**/tag_raw.rfb5"))           # same order as fd350ad rf_txn_export_sr.py
    return [(f, None) for f in files]


def baseline_csv(args, run):
    if run in BC2_RAW:
        return Path(args.stage) / "inputs" / "ekf_export" / f"rf_txn_{run}.csv"
    return Path(args.sr_root) / "ekf_export" / f"rf_txn_{run}.csv"


def probe_ports(event):
    ports = {"A": [], "B": []}           # d74370a drive_recal.probe_ports
    for rx in event.get("rx", []):
        port = rx["type"][:1]
        if port in ports and rx.get("received") and rx.get("fp_dbm") is not None:
            ports[port].append(rx)
    return ports if all(ports.values()) else None


def port_level(ports):
    return max(float(np.mean([rx["rx_dbm_uncorrected"] for rx in g])) for g in ports.values())


def mw_s(curves, ports, name, m=None):
    means = []
    for receptions in ports.values():
        fp = np.array([rx["fp_dbm_uncorrected"] for rx in receptions], dtype=float)
        rx = (np.array([rx["rx_dbm_uncorrected"] for rx in receptions], dtype=float) if name != "CURRENT" else None)
        dbm = curves.fp(name, fp, rx, None if m is None else np.full(len(fp), m))
        if not np.isfinite(dbm).all():
            raise ValueError(f"Non-finite received power for {name}")
        power = [10 ** (float(v) / 10) for v in dbm]
        means.append(sum(power) / len(power))
    a, b = means
    return round((a - b) / (a + b), 5)


def drive_table(args, curves, run, recal):
    from recal import rfb5_results
    events, raw = {}, []
    for path, digest in drive_sources(args, run):
        data = path.read_bytes()
        h = hashlib.sha256(data).hexdigest()
        if digest is not None and h != digest:
            raise ValueError(f"Raw input hash mismatch: {path}")
        raw.append((path, h))
        for event in rfb5_results(data):
            events[event["txn"]] = event
    base_path = baseline_csv(args, run)
    base = pd.read_csv(base_path, dtype=str, keep_default_na=False)
    if base.txn.duplicated().any():
        raise ValueError(f"{run}: duplicate txn in baseline csv")
    out = {c: [] for c in ("s_CURRENT", *[f"s_{n}" for n in VARIANTS], "s_common_valid", "m_dbm",
                           *[f"w_{n}" for n in VARIANTS], "s_CURRENT_all", "s_PRIMARY_check", "s_SENS_check")}
    diffs, coverage, missing_rx, eligible = [], 0, [], 0
    for row in base.itertuples():
        txn = int(row.txn)
        event = events.get(txn, {})
        ports = probe_ports(event) if event else None
        current = mw_s(curves, ports, "CURRENT") if ports else None
        if row.s != "" and current is not None:
            diffs.append(abs(current - float(row.s)))
        elif (row.s != "") != (current is not None):
            coverage += 1
        ok = row.ok.lower() == "true"
        if event and ok != (event.get("ok") is True):
            raise ValueError(f"{run}: ok flag disagrees for txn {txn}")
        common = bool(ok and ports)
        if common:
            eligible += 1
            if any(rx.get("rx_dbm_uncorrected") is None or not math.isfinite(rx["rx_dbm_uncorrected"])
                   for g in ports.values() for rx in g):
                missing_rx.append(txn)
                common = False
        m = port_level(ports) if common else None
        out["s_CURRENT_all"].append(current)
        out["s_CURRENT"].append(current if common else None)
        out["s_common_valid"].append(common)
        out["m_dbm"].append(m)
        out["s_PRIMARY_check"].append(mw_s(curves, ports, "PRIMARY") if common else None)
        out["s_SENS_check"].append(mw_s(curves, ports, "SENS") if common else None)
        for name, (_, level) in VARIANTS.items():
            out[f"s_{name}"].append(mw_s(curves, ports, name, m) if common else None)
            out[f"w_{name}"].append(float(weight(m, level)) if common else None)
    missing_tag = len(set(events) - set(base.txn.astype(int)))
    table = base.copy()
    for c, v in out.items():
        table[c] = v
    gate = dict(gate="drive_txn_s_CURRENT", run=run, baseline_csv=str(base_path.name), baseline_sha256=sha(base_path),
                baseline_rows=len(base), compared_s=len(diffs), coverage_errors=coverage + missing_tag,
                max_abs_delta=float(max(diffs)), n_ge_1e_6=int(sum(d >= THRESHOLD for d in diffs)),
                successful_two_port=eligible, missing_rx=len(missing_rx), common_s=eligible - len(missing_rx),
                missing_rx_txns=" ".join(map(str, missing_rx)),
                raw_paths=" | ".join(str(p) for p, _ in raw), raw_sha256=" | ".join(h for _, h in raw))
    gate["passed"] = bool(gate["n_ge_1e_6"] == 0 and gate["coverage_errors"] == 0)
    gates = [gate]
    if run in BC2_RAW:      # d74370a published per-transaction s of B and C2
        pub = pd.read_csv(recal / "out" / f"rf_txn_{run}_recal.csv")
        mine = table.assign(txn=table.txn.astype(int)).set_index("txn")
        pub = pub.set_index("txn")
        same_common = bool((mine.s_common_valid.astype(bool) == pub.s_common_valid.astype(bool).reindex(mine.index)).all())
        for name, col in (("CURRENT", "s_CURRENT"), ("PRIMARY", "s_PRIMARY_check"), ("SENS", "s_SENS_check")):
            a = pd.to_numeric(mine[col], errors="coerce")
            b = pub[f"s_{name}"].reindex(mine.index)
            both = a.notna() & b.notna()
            d = (a - b).abs()[both]
            g = dict(gate="d74370a_txn_s", run=run, calibration=name, compared_s=int(both.sum()),
                     coverage_errors=int((a.notna() != b.notna()).sum()), same_common_set=same_common,
                     max_abs_delta=float(d.max()), n_ge_1e_6=int((d >= THRESHOLD).sum()))
            g["passed"] = bool(g["n_ge_1e_6"] == 0 and g["coverage_errors"] == 0 and same_common)
            gates.append(g)
    return table, gates


# --------------------------------------------------------------------------- filter stage (fd350ad code)
def setup_rs(args):
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    (work / "out").mkdir(exist_ok=True)
    for name in ("sweep_txn.pkl", "mapicp_B.pkl", "mapicp_C2.pkl"):
        if not (work / name).exists():
            shutil.copyfile(Path(args.stage) / "work" / name, work / name)
    os.environ.update(BC2_ROOT=str(Path(args.stage) / "inputs"), BC2_WORK=str(work), WORK=str(work),
                      SR_ROOT=str(args.sr_root), SR_WORK=str(args.sr_work), EQ5_DATA=str(Path(args.stage) / "eq5"),
                      OPENBLAS_NUM_THREADS="1")
    os.environ.pop("TRUTH_DELTA", None)
    code = Path(args.stage) / "code"
    sys.path[:0] = [str(code), str(code / "rs")]
    import common_rs
    from ekf_v2 import GATE, SEEDS
    if GATE != 10.83 or list(SEEDS) != list(range(10, 30)):
        raise ValueError("EKF gate or seed configuration differs")
    return common_rs


def policies_for(R, rs, out, cals):
    """R.station_policies (d74370a) on this study's station model and zone table."""
    tmp = Path(out) / "_policies_tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir()
    for src, dst in (("station_model_level.csv", "station_model_recal.csv"), ("zone_table_level.csv", "zone_table_recal.csv")):
        t = pd.read_csv(out / src)
        t[t.calibration.isin(cals)].to_csv(tmp / dst, index=False)
    R.CALIBRATIONS = tuple(cals)
    try:
        policies, zone = R.station_policies(tmp, rs)
    finally:
        shutil.rmtree(tmp)
    return policies, zone


def observations(out, rs, run):
    rs.use_run(run)
    u, truth, x = rs.load_run(run)
    lv = pd.read_csv(out / f"rf_txn_{run}_level.csv")
    lv = lv[lv.ok.astype(str).str.lower() == "true"].set_index("txn")
    if not lv.index.equals(pd.Index(x.txn.to_numpy())):
        raise ValueError(f"{run}: level table does not align with the filter's transactions")
    obs = lv[[f"s_{c}" for c in CALS]].to_numpy(float)
    valid = np.isfinite(obs)
    if not (valid == valid[:, :1]).all() or not (valid[:, 0] == lv.s_common_valid.astype(bool).to_numpy()).all():
        raise ValueError(f"{run}: calibrations do not share one transaction set")
    np.testing.assert_array_equal(obs[valid[:, 0], 0], x.s.to_numpy(float)[valid[:, 0]])
    return u, truth, x, obs


def r2_window(rs, run, x, truth):
    start = dict(rs.bases(run, x, truth))["R2"]
    end = min(x.t.max(), truth.t.max())
    return start, end


def stage_a(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    recal_dir = Path(args.recal)
    sys.path.insert(0, str(recal_dir))
    import recal
    curves = Curves(recal)

    # 1a. station gate and LEVEL station table
    table, station_gate, station_w = station_points(args, curves, recal_dir / "out")
    station_gate.to_csv(out / "gate_station.csv", index=False)
    table.to_csv(out / "station_sweep_points_level.csv", index=False)
    print(station_gate.to_string(), flush=True)

    # 1b. drive transaction gates and LEVEL drive tables
    gates = []
    for run in HELDOUT + REFERENCE:
        t, g = drive_table(args, curves, run, recal_dir)
        gates += g
        t.drop(columns=["s_PRIMARY_check", "s_SENS_check"]).to_csv(out / f"rf_txn_{run}_level.csv", index=False)
        print(run, {k: g[0][k] for k in ("compared_s", "coverage_errors", "max_abs_delta", "missing_rx", "passed")}, flush=True)
    G = pd.DataFrame(gates)
    G[G.gate == "d74370a_txn_s"].dropna(axis=1, how="all").to_csv(out / "gate_bc2_txn.csv", index=False)
    G[G.gate == "drive_txn_s_CURRENT"].dropna(axis=1, how="all").to_csv(out / "gate_drive_txn.csv", index=False)

    # 1c. station model tooling reproduces d74370a (CURRENT, PRIMARY, SENS)
    pub_points = pd.read_csv(recal_dir / "out" / "station_sweep_points_recal.csv")
    scratch = Path(args.work) / "station_models"
    if scratch.exists():
        shutil.rmtree(scratch)
    sm_pub, zt_pub = station_models(args, pub_points, ("CURRENT", "PRIMARY", "SENS"), scratch / "published")
    ref_sm = pd.read_csv(recal_dir / "out" / "station_model_recal.csv")
    ref_zt = pd.read_csv(recal_dir / "out" / "zone_table_recal.csv")
    coef = ["c0", "a", "b", "e0", "ea", "eb"]
    d_sm = np.abs(sm_pub[coef].to_numpy() - ref_sm[coef].to_numpy()).max()
    d_zt = np.abs(zt_pub[["loso_s_rms", "sigma_p"]].to_numpy() - ref_zt[["loso_s_rms", "sigma_p"]].to_numpy()).max()
    model_gate = pd.DataFrame([dict(gate="station_model_d74370a", item="station coefficients", max_abs_delta=float(d_sm),
                                    passed=bool(d_sm < THRESHOLD)),
                               dict(gate="station_model_d74370a", item="zone LOSO and sigma_p", max_abs_delta=float(d_zt),
                                    passed=bool(d_zt < THRESHOLD))])
    model_gate.to_csv(out / "gate_station_model.csv", index=False)

    # 3. station model per variant
    table = pd.read_csv(out / "station_sweep_points_level.csv")
    sm, zt = station_models(args, table, CALS, scratch / "level")
    sm.to_csv(out / "station_model_level.csv", index=False)
    zt.to_csv(out / "zone_table_level.csv", index=False)

    # filter-side gates and kappa (fd350ad code)
    rs = setup_rs(args)
    import run_recal_ekf as R
    traced = R.filter_with_trace(rs)

    # 1d. held-out filter reproduction: fd350ad run_rs.py rerun, and this driver with fd350ad s and kappa 7.309
    rsref = pd.read_csv(Path(args.stage) / "code" / "out" / "ekf_rs_summary.csv")
    policies_cur, _ = policies_for(R, rs, out, ("CURRENT",))
    fg = []
    for run in HELDOUT:
        rerun = pd.read_csv(Path(args.rs_repro) / f"ekf_rs_summary_{run}.csv")
        rs.use_run(run)
        u, truth, x = rs.load_run(run)
        start, end = r2_window(rs, run, x, truth)
        for arm, plan_value in zip(("H0", "H2"), PLAN_TABLE[run]):
            ref = rsref.query("run == @run and basis == 'R2' and arm == @arm").head_rmse_deg.item()
            rr = rerun.query("basis == 'R2' and arm == @arm").head_rmse_deg.item()
            geometry, rss = policies_cur["CURRENT", "M5" if arm == "H2" else "M4"]
            per, *_ = traced(U=u, X=x, Tr=truth, model=geometry, arm=arm, t0=start, t1=end, rss=rss, rrr=rs.RR["elev"],
                             dyf=R.DYF, variant="A", kappa_s=KAPPA_CURRENT, zupt=True, s_far_off=False)
            drv = float(np.median(per.head_rmse))
            fg.append(dict(gate="heldout_filter_repro", run=run, arm=arm, plan_table=plan_value, fd350ad_csv=ref,
                           run_rs_rerun=rr, driver_fd350ad_s_kappa_7309=drv,
                           abs_delta_rerun_vs_plan=abs(rr - plan_value), abs_delta_driver_vs_plan=abs(drv - plan_value),
                           passed=bool(abs(rr - plan_value) <= 0.05 and abs(drv - plan_value) <= 0.05)))
            print(fg[-1], flush=True)
    pd.DataFrame(fg).to_csv(out / "gate_heldout_filter.csv", index=False)

    # 4. kappa_s rule (f5208773 compute_kappa_rule.py formula) from B and C2 only
    policies, _ = policies_for(R, rs, out, CALS)
    res = []
    for run in HELDOUT + REFERENCE:
        u, truth, x, obs = observations(out, rs, run)
        res += R.residual_rows(rs, run, truth, x, obs, policies)
    res = pd.DataFrame(res)
    res.to_csv(out / "drive_residuals_level.csv", index=False)
    sel = res.query("model == 'M5' and zone == 'all' and run in ('B', 'C2')").set_index(["calibration", "run"])
    rho = sel.lag1_corr
    kap = (1 + rho) / (1 - rho)
    published_rule = json.loads((Path(__file__).resolve().parents[1] / "awpl_rxlevel_recal_vs_rt_20261213" / "kappa_rule.json").read_text())
    kj = {
        "rule": "kappa_s = mean over runs B, C2 of (1+rho)/(1-rho); rho = lag-1 autocorr of time-ordered M5 residual (zone all), "
                "own s and own M5 coefficients per calibration; formula and code path of f5208773 compute_kappa_rule.py "
                "(d74370a run_recal_ekf.residual_rows); held-out runs not used",
        "kappa_s": {c: float(kap[c].mean()) for c in CALS},
        "kappa_run": {c: {r: float(kap[c, r]) for r in ("B", "C2")} for c in CALS},
        "rho_run": {c: {r: float(rho[c, r]) for r in ("B", "C2")} for c in CALS},
        "kappa_s_used": {c: (KAPPA_CURRENT if c == "CURRENT" else float(kap[c].mean())) for c in CALS},
        "check_CURRENT_rule_vs_f5208773": [float(kap["CURRENT"].mean()), published_rule["kappa_s"]["CURRENT"]],
        "inputs_sha256": {f: sha(out / f) for f in ("station_model_level.csv", "zone_table_level.csv",
                                                     "rf_txn_B_level.csv", "rf_txn_C2_level.csv")},
        "reads_filter_output": False,
    }
    (out / "kappa_rule.json").write_text(json.dumps(kj, indent=1), encoding="utf-8")
    print(json.dumps(kj["kappa_s"], indent=1), flush=True)

    # 5. weight distribution
    wrows = []
    station_w = station_w[station_w.eligible_recal.astype(bool)]
    zid = rs.zidx(station_w.dx_m.to_numpy())
    station_w = station_w.assign(zone=[ZONES[int(z)] for z in zid])
    wrows += share_rows(station_w, ["station"], dict(source="station_sweep", run="station_sweep", segment="all_poses"))
    wrows += share_rows(station_w, ["zone"], dict(source="station_sweep", run="station_sweep", segment="all_poses"))
    for run in HELDOUT + REFERENCE:
        u, truth, x, obs = observations(out, rs, run)
        lv = pd.read_csv(out / f"rf_txn_{run}_level.csv")
        lv = lv[lv.s_common_valid.astype(bool) & (lv.ok.astype(str).str.lower() == "true")].copy()
        t = lv.t_begin_mono_ns.astype(float) * 1e-9
        inside = (t >= truth.t.min()) & (t <= truth.t.max())
        xx = np.interp(t, truth.t, truth.x)
        lv["zone"] = np.where(inside, [ZONES[int(z)] for z in rs.zidx(xx - rs.AXd)], "outside_truth")
        start, end = r2_window(rs, run, x, truth)
        for seg, sel_ in (("all", np.ones(len(lv), bool)), ("R2_window", ((t >= start) & (t <= end)).to_numpy())):
            g = lv[sel_]
            wrows += share_rows(g.assign(all="all"), ["all"], dict(source="drive", run=run, segment=seg))
            wrows += share_rows(g, ["zone"], dict(source="drive", run=run, segment=seg))
    W = pd.DataFrame(wrows).reindex(columns=["source", "run", "segment", "station", "zone", "variant", "n_txn",
                                             "share_w0", "share_mid", "share_w1"])
    W.to_csv(out / "weight_distribution.csv", index=False)

    passed = (station_gate.passed.all() and G.passed.all() and model_gate.passed.all()
              and pd.DataFrame(fg).passed.all())
    print("STAGE A GATES", "PASS" if passed else "FAIL", flush=True)
    return 0 if passed else 2


def stage_b(args):
    out = Path(args.out)
    runs = args.runs.split(",")
    sys.path.insert(0, str(args.recal))
    rs = setup_rs(args)
    import run_recal_ekf as R
    kj = json.loads((out / "kappa_rule.json").read_text(encoding="utf-8"))
    kappa = {c: float(kj["kappa_s_used"][c]) for c in CALS}
    if kappa["CURRENT"] != KAPPA_CURRENT:
        raise ValueError("CURRENT kappa must stay 7.309")
    policies, _ = policies_for(R, rs, out, CALS)
    traced = R.filter_with_trace(rs)
    rows = []
    for run in runs:
        u, truth, x, obs = observations(out, rs, run)
        start, end = r2_window(rs, run, x, truth)
        control = {}
        for i, cal in enumerate(CALS):
            X = x.assign(s=obs[:, i])
            for model in MODELS:
                geometry, rss = policies[cal, model]
                for arm in ARMS:
                    per, _, _, traces = traced(U=u, X=X, Tr=truth, model=geometry, arm=arm, t0=start, t1=end, rss=rss,
                                               rrr=rs.RR["elev"], dyf=R.DYF, variant="A", kappa_s=kappa[cal], zupt=True,
                                               s_far_off=False)
                    if any(not np.isfinite(v).all() for v in traces):
                        raise ValueError(f"Nonfinite EKF trace {run} {arm} {model} {cal}")
                    if arm in ("H0", "H1"):
                        control.setdefault(arm, traces)
                        for a, b in zip(traces, control[arm]):
                            np.testing.assert_array_equal(a, b, err_msg=f"{run} {arm} changed with calibration/model")
                    row = R.summary_row(rs.STARTS.loc[run], run, "R2", arm, start, end, model, cal, "full",
                                        start, end, False, truth, x.t, traces, per)
                    row["kappa_s"] = kappa[cal] if arm in ("H2", "H2s") else np.nan
                    rows.append(row)
            print(run, cal, "done", flush=True)
        print(f"{run}: H0/H1 traces identical across calibrations and models", flush=True)
    part = out / "ekf_level_parts"
    part.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(part / f"{'_'.join(runs)}.csv", index=False)
    return 0


def judge(args):
    out = Path(args.out)
    S = pd.concat([pd.read_csv(f) for f in sorted((out / "ekf_level_parts").glob("*.csv"))], ignore_index=True)
    order = list(HELDOUT + REFERENCE)
    if set(S.run) != set(order) or S.duplicated(["run", "arm", "model", "calibration"]).any() \
            or len(S) != len(order) * len(CALS) * len(MODELS) * len(ARMS):
        raise ValueError("Filter coverage incomplete")
    S["_o"] = S.run.map({r: i for i, r in enumerate(order)})
    S = S.sort_values(["_o", "calibration", "model", "arm"]).drop(columns="_o")
    S.to_csv(out / "ekf_level_summary.csv", index=False)
    zt = pd.read_csv(out / "zone_table_level.csv").set_index(["calibration", "model", "zone"])

    sel = S.query("arm == 'H2' and model == 'M5'").pivot(index="run", columns="calibration", values="head_rmse_deg")
    lines = ["사전 고정 계획서 6절 판정 (held-out 5개 주행, R2, H2, M5, heading RMSE seed 중앙값, deg)", ""]

    def station_ok(cal):
        pct = {z: (zt.loc[(cal, "M5", z), "loso_s_rms"] - zt.loc[("CURRENT", "M5", z), "loso_s_rms"])
               / zt.loc[("CURRENT", "M5", z), "loso_s_rms"] for z in ZONES}
        ok = pct["near"] <= -0.05 and pct["mid"] <= -0.05 and pct["far"] <= 0.01
        return ok, pct

    def filter_cond(cal):
        d = (sel.loc[list(HELDOUT), cal] - sel.loc[list(HELDOUT), "CURRENT"])
        better, worse = int((d < -TIE).sum()), int((d > TIE).sum())
        c1, c2, c3 = better - worse >= 2, bool((d <= 1.0).all()), float(np.median(d)) < 0
        tie_all = bool((d.abs() <= TIE).all())
        return d, better, worse, (c1, c2, c3), tie_all

    def verdict(cal):
        sok, _ = station_ok(cal)
        _, _, _, conds, tie_all = filter_cond(cal)
        if sok and all(conds):
            return "채택"
        if tie_all:
            return "차이 없음"
        return "채택 안 함"

    for cal in VARIANTS:
        d, better, worse, conds, tie_all = filter_cond(cal)
        sok, pct = station_ok(cal)
        lines.append(f"[{cal}]")
        for run in HELDOUT:
            lines.append(f"  {run}: CURRENT {sel.loc[run, 'CURRENT']:.4f}, {cal} {sel.loc[run, cal]:.4f}, Δ {d[run]:+.4f}")
        lines.append(f"  6.1 station M5 LOSO 변화: near {pct['near']:+.2%}, mid {pct['mid']:+.2%}, far {pct['far']:+.2%} -> "
                     f"{'만족' if sok else '불만족'}")
        lines.append(f"  6.2 개선 {better} − 악화 {worse} = {better - worse} (≥2: {conds[0]}), 최대 Δ {d.max():+.4f} (≤1.0: {conds[1]}), "
                     f"Δ 중앙값 {np.median(d):+.4f} (<0: {conds[2]}) -> {'만족' if all(conds) else '불만족'}"
                     f"{', 모든 주행 ±0.5° 안' if tie_all else ''}")
        lines.append(f"  6.3 판정 = {verdict(cal)}" if cal == "LEVEL"
                     else f"  6.3 기준을 적용한 값 = {verdict(cal)} (민감도용, 판정에 쓰지 않음)")
        lines.append("")
    main = verdict("LEVEL")
    final = main
    if main == "채택":
        sens = {c: verdict(c) for c in ("LEVEL_LO", "LEVEL_HI", "LEVEL_SENS")}
        # 6.4 uses each variant's 6.2 outcome
        bad = []
        for c in sens:
            d, b, w, conds, tie_all = filter_cond(c)
            if not all(conds) and not tie_all:
                bad.append(c)
        if bad:
            final = "보류"
        lines.append(f"6.4 민감도: 6.2에서 채택 안 함인 변형 = {bad or '없음'}")
    else:
        lines.append("6.4 민감도: LEVEL이 채택이 아니므로 보지 않음")
    lines.append(f"최종 판정 = {final}")
    lines.append("")
    lines.append("함께 적는 값 (5절), held-out, R2, CURRENT -> LEVEL")
    cols = ("head_rmse_deg", "last60_rmse_deg", "xy_rmse_cm", "nees3", "mirror_seeds")
    for arm, model in (("H2", "M5"), ("H2", "M4"), ("H2s", "M5"), ("H2s", "M4")):
        t = S.query("arm == @arm and model == @model").set_index(["run", "calibration"])
        for run in HELDOUT:
            a, b = t.loc[(run, "CURRENT")], t.loc[(run, "LEVEL")]
            lines.append(f"  {arm} {model} {run}: " + ", ".join(f"{c} {a[c]:.2f}->{b[c]:.2f}" for c in cols))
    lines.append("")
    lines.append("참고 (판정에 쓰지 않음): B, C2, A2_R19B, S2_R18의 R2 H2 M5")
    for run in REFERENCE:
        lines.append("  " + run + ": " + ", ".join(f"{c} {sel.loc[run, c]:.4f}" for c in CALS))
    lines.append("")
    lines.append("H0/H1 동일성: 주행마다 다섯 보정과 M4/M5에서 seed별 trace가 같음 (단계 B 실행 중 assert)")
    txt = "\n".join(lines) + "\n"
    (out / "level_judgement.txt").write_text(txt, encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("stageA", "stageB", "judge"))
    for a in ("--recal", "--stage", "--probes", "--eq5", "--bc2-data", "--sr-data", "--sr-root", "--sr-work",
              "--rs-repro", "--work", "--out", "--runs"):
        ap.add_argument(a)
    args = ap.parse_args()
    for a in ("recal", "stage", "probes", "eq5", "bc2_data", "sr_data", "sr_root", "sr_work", "rs_repro", "work", "out"):
        if getattr(args, a):
            setattr(args, a, Path(getattr(args, a)).resolve())
    sys.exit({"stageA": stage_a, "stageB": stage_b, "judge": judge}[args.step](args))
