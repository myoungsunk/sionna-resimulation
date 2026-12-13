"""S3 rerun with kappa_s re-set from the recalibrated drive residuals.

Wraps research/awpl_rxlevel_recal_mw_20261213/run_recal_ekf.py (d74370a) without changing it: same stage
(filter fd350ad, drive data b2438d9, EQ5 a5b3b7e), same run_ekf5f variant A, ZUPT, NIS 10.83, DYF (1, 1.68, 1.27),
R_rr, seeds 10-29, R2 and box starts, M4/M5, arms H0/H1/H2/H2s. Only kappa_s differs per calibration.

kappa_s rule (fixed before any filter result was looked at; same formula as fd350ad run_v3.py / rs/common_rs.py):
  rho_run = lag-1 autocorrelation of the time-ordered M5 residual s - h_s(truth x, truth yaw) over the drive,
  kappa_run = (1 + rho)/(1 - rho), kappa_s = mean(kappa_B, kappa_C2),
  with the calibration's own s and own M5 coefficients. The values are computed by compute_kappa_rule.py, which runs
  no filter and reads no filter output, and are read here from its kappa_rule.json:
  PRIMARY 9.1353, SENS 9.1740. CURRENT keeps the published 7.309 (the same rule gives 7.300).

configs:
  fixed      : kappa_s 7.309 for every calibration (reproduces S3, check)
  rule       : CURRENT 7.309, PRIMARY / SENS from the rule (decision run)
  per_run    : in-sample kappa per run and calibration from S2 (sensitivity only, H2/H2s)

usage: python -I run_recal_ekf_kappa.py <recal code dir> <stage dir> <out dir> <kappa_rule.json>
writes <out dir>/ekf_recal_kappa_summary.csv, ekf_recal_kappa_judgement.txt
"""
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

CODE, STAGE, OUT = (Path(a).resolve() for a in sys.argv[1:4])
os.environ["OPENBLAS_NUM_THREADS"] = "1"
sys.path.insert(0, str(CODE))
import run_recal_ekf as R   # noqa: E402

KJ = json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))          # kappa_rule.json from compute_kappa_rule.py
KRULE = {c: float(KJ["kappa_s"][c]) for c in ("PRIMARY", "SENS")}
KRUN = {(c, r): float(KJ["kappa_run"][c][r]) for c in R.CALIBRATIONS for r in R.RUNS}
CONFIGS = {
    "fixed": {(c, r): R.KAPPA_S for c in R.CALIBRATIONS for r in R.RUNS},
    "rule": {(c, r): (R.KAPPA_S if c == "CURRENT" else KRULE[c]) for c in R.CALIBRATIONS for r in R.RUNS},
    "per_run": dict(KRUN),
}
print("kappa_s rule (kappa_rule.json):", {k: round(v, 4) for k, v in KRULE.items()}, "| CURRENT by the same rule:", round(KJ["kappa_s"]["CURRENT"], 4), flush=True)


def rows_for(rs, run, u, truth, x, obs_all, policies, traced, config, kap, arms):
    rows = []
    for basis, start, end, lap in R.segment_definitions(rs, run, x, truth):
        segments = [("full", start, end, False)]
        if lap is not None:
            segments += [("lap1", start, lap, True), ("lap2_partial", lap, end, False)]
        for i, cal in enumerate(R.CALIBRATIONS):
            obs = x.assign(s=obs_all[:, i])
            for model in R.MODELS:
                geometry, rss = policies[cal, model]
                for arm in arms:
                    per, _, _, traces = traced(U=u, X=obs, Tr=truth, model=geometry, arm=arm, t0=start, t1=end, rss=rss,
                                               rrr=rs.RR["elev"], dyf=R.DYF, variant="A", kappa_s=kap[cal, run], zupt=True, s_far_off=False)
                    for segment, lo, hi, excl in segments:
                        row = R.summary_row(rs.STARTS.loc[run], run, basis, arm, start, end, model, cal, segment, lo, hi, excl, truth, x.t, traces, per)
                        row.update(config=config, kappa_s=(kap[cal, run] if arm in ("H2", "H2s") else np.nan))
                        rows.append(row)
        print(run, config, basis, "done", flush=True)
    return rows


def verdict_lines(S, config):
    sel = S.query("config == @config and basis == 'R2' and segment == 'full' and arm == 'H2' and model == 'M5'")
    sc = sel.pivot(index="run", columns="calibration", values="head_rmse_deg").loc[list(R.RUNS)]
    d = sc[["PRIMARY", "SENS"]].sub(sc.CURRENT, axis=0)
    out = [f"[{config}] R2 H2 M5 heading RMSE (deg, seed medians)"]
    for run in R.RUNS:
        out.append(f"{run} CURRENT={sc.CURRENT[run]:.4f} PRIMARY={sc.PRIMARY[run]:.4f} ({d.PRIMARY[run]:+.4f}) SENS={sc.SENS[run]:.4f} ({d.SENS[run]:+.4f})")
    dec = {c: R.filter_verdict(d[c]) for c in ("PRIMARY", "SENS")}
    out += [f"{c} 필터 판정 = {v}" for c, v in dec.items()]
    out.append("최종 필터 판정 = " + (dec["PRIMARY"] if dec["PRIMARY"] == dec["SENS"] else "곡선 위쪽에 의존, 보류"))
    return out


def main():
    rows = []
    with TemporaryDirectory(prefix="awpl_kappa_", dir=STAGE.parent) as d:
        rs = R.baseline(STAGE, Path(d))
        # S0 gate: published R2 baseline (code/out/ekf_rs_summary.csv) with the regenerated caches
        ref = pd.read_csv(STAGE / "code" / "out" / "ekf_rs_summary.csv")
        gate = []
        for run in R.RUNS:
            rs.use_run(run); U, Tr, X = rs.load_run(run); t0 = dict(rs.bases(run, X, Tr))["R2"]; t1 = min(X.t.max(), Tr.t.max())
            for arm in ("H0", "H1", "H2"):
                per, *_ = rs.arm_rs(arm, U, X, Tr, t0, t1)
                item, = ref.query("run == @run and basis == 'R2' and arm == @arm").to_dict("records")
                gate.append(dict(run=run, arm=arm, reference=item["head_rmse_deg"], reproduced=float(per.head_rmse.median())))
        G = pd.DataFrame(gate); G["abs_delta"] = (G.reproduced - G.reference).abs(); print(G.round(4).to_string(), flush=True)
        if (G.abs_delta > 0.05).any():
            raise SystemExit("S0 gate failed: regenerated caches do not reproduce the published R2 baseline")
        policies, _ = R.station_policies(CODE / "out", rs)
        traced = R.filter_with_trace(rs)
        for run in R.RUNS:
            u, truth, x, obs = R.drive_input(CODE / "out", STAGE, rs, run)
            rows += rows_for(rs, run, u, truth, x, obs, policies, traced, "fixed", CONFIGS["fixed"], R.ARMS)
            rows += rows_for(rs, run, u, truth, x, obs, policies, traced, "rule", CONFIGS["rule"], ("H2", "H2s"))
            rows += rows_for(rs, run, u, truth, x, obs, policies, traced, "per_run", CONFIGS["per_run"], ("H2", "H2s"))
    S = pd.DataFrame(rows); S.to_csv(OUT / "ekf_recal_kappa_summary.csv", index=False)
    G.to_csv(OUT / "ekf_recal_kappa_s0_gate.csv", index=False)
    # check: 'fixed' must reproduce the published S3 table
    pub = pd.read_csv(CODE / "out" / "ekf_recal_summary.csv")
    key = ["run", "basis", "segment", "arm", "model", "calibration"]
    m = S[S.config == "fixed"].merge(pub, on=key, suffixes=("", "_pub"))
    chk = f"fixed vs published S3: {len(m)} rows, max |delta head_rmse| {np.abs(m.head_rmse_deg - m.head_rmse_deg_pub).max():.6f} deg"
    lines = [f"kappa_s rule: PRIMARY {KRULE['PRIMARY']:.4f}, SENS {KRULE['SENS']:.4f}, CURRENT 7.309 (published)", chk]
    for c in ("fixed", "rule", "per_run"):
        lines += [""] + verdict_lines(S, c)
    txt = "\n".join(lines) + "\n"; (OUT / "ekf_recal_kappa_judgement.txt").write_text(txt, encoding="utf-8"); print(txt)


if __name__ == "__main__":
    main()
