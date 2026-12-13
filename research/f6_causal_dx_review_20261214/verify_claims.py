"""Recompute the figures quoted in REVIEW_KO.md from the frozen 96dc794 outputs.

Reads only. Run from the repository root:
    python research/f6_causal_dx_review_20261214/verify_claims.py
"""
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "f6_causal_dx_fair_stress_20261213"
RES = SRC / "meas_ffd_ekf_results"
CHK = RES / "causal_dx_fair_and_stress_20261213"
ROT = RES / "sim_anchor_rot_feasibility"
NEUTRAL = "S5_CAUSAL_DX_MP_NEUTRAL"
RUNS = ("A1_R19B", "A2_R19B", "A2_R20", "B", "C2", "C2S_R20", "S1_R18", "S2_R18")


def rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    out, inputs = [], []

    def add(claim, **values):
        out.append(dict(claim=claim, **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in values.items()}))

    # Checksums of the frozen batch.
    bad = 0
    lines = (SRC / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    for line in lines:
        digest, name = line.split(maxsplit=1)
        bad += sha(SRC / name.lstrip("*")) != digest
    add("sha256sums", files=len(lines), mismatches=bad)

    fair = CHK / "CHECK1_FAIR_GROUP_SUMMARY.csv"
    inputs.append(fair)
    table = rows(fair)

    def pick(group, model, policy):
        (row,) = [r for r in table if (r["group"], r["model"], r["policy"]) == (group, model, policy)]
        return row

    h0, m3, m5, m0 = (pick("All8", *key) for key in (("H0", "H0"), ("M3_global", NEUTRAL), ("M5", NEUTRAL), ("M0", NEUTRAL)))
    head = lambda r: float(r["head_rmse_deg"])
    xy = lambda r: float(r["xy_rmse_cm"])
    add("all8_m3_global", head_deg=head(m3), xy_cm=xy(m3), nees3=float(m3["mean_nees3"]),
        head_reduction_pct=100 * (1 - head(m3) / head(h0)), xy_reduction_pct=100 * (1 - xy(m3) / xy(h0)))
    add("all8_h0", head_deg=head(h0), xy_cm=xy(h0), nees3=float(h0["mean_nees3"]))
    add("all8_m5", head_deg=head(m5), xy_cm=xy(m5), nees3=float(m5["mean_nees3"]))
    add("all8_m0_uncorrected_ffd", head_deg=head(m0), xy_cm=xy(m0),
        m3_minus_m0_head_deg=head(m3) - head(m0), m3_minus_m0_xy_cm=xy(m3) - xy(m0))
    add("all8_m3_minus_m5", head_deg=float(m3["head_rmse_deg_delta_vs_M5_same_policy"]),
        head_ci=[round(float(m3[f"head_rmse_deg_ci_{k}_vs_M5_same_policy"]), 2) for k in ("lo", "hi")],
        xy_cm=float(m3["xy_rmse_cm_delta_vs_M5_same_policy"]),
        xy_ci=[round(float(m3[f"xy_rmse_cm_ci_{k}_vs_M5_same_policy"]), 2) for k in ("lo", "hi")])
    per = {run: {name: pick(run, *key) for name, key in
                 (("H0", ("H0", "H0")), ("M3", ("M3_global", NEUTRAL)), ("M5", ("M5", NEUTRAL)))} for run in RUNS}
    better = lambda a, b: head(a) < head(b) and xy(a) < xy(b)
    add("per_recording_wins", vs_h0=sum(better(p["M3"], p["H0"]) for p in per.values()),
        vs_m5=sum(better(p["M3"], p["M5"]) for p in per.values()),
        m5_ahead=[run for run, p in per.items() if better(p["M5"], p["M3"])],
        smallest_xy_margin_vs_h0_cm=min(xy(p["H0"]) - xy(p["M3"]) for p in per.values()))

    sens = CHK / "CHECK1_CUTOFF_SENSITIVITY.csv"
    inputs.append(sens)
    for group in ("All8", "B"):
        add(f"cutoff_sensitivity_{group}", **{f"cut_{r['cutoff_m']}m": [round(head(r), 2), round(xy(r), 2), round(float(r["mean_nees3"]), 2)]
                                              for r in rows(sens) if r["group"] == group})

    stress = CHK / "CHECK2_STRESS_INIT_HEADING.csv"
    inputs.append(stress)
    table2 = [r for r in rows(stress) if r["policy"] == NEUTRAL]
    add("stress_10deg_converged_of_100", **{model: sum(int(r["seeds_conv10"]) for r in table2
                                                       if r["model"] == model and r["init_err_deg"] == "10")
                                            for model in sorted({r["model"] for r in table2})})
    for r in table2:
        if r["model"] == "M3_global":
            add(f"stress_m3_global_{r['run']}_{r['init_err_deg']}deg", converged=int(r["seeds_conv10"]),
                over30deg_flag=int(r["mirror_seeds"]), flipped_180=int(r["flipped_180"]),
                last60_rmse_deg=float(r["last60_rmse_deg"]), last60_rmse_deg_uncut=float(r["last60_rmse_deg_uncut_S1_A1b"]),
                flipped_180_uncut=int(r["flipped_180_uncut_S1_A1b"]))
    flags = {model: [int(r["mirror_seeds"]) for r in table2 if r["model"] == model and r["init_err_deg"] == "30"
                     and r["run"] in ("C2", "C2S_R20")] for model in sorted({r["model"] for r in table2})}
    add("over30deg_flag_30deg_C2_C2S_by_model", **{k: v for k, v in flags.items()})

    gate = ROT / "attachment_followup_20261213/causal_far_cutoff/REPLAY_RECORDING_GATE_COUNTS.csv"
    inputs.append(gate)
    add("gate_leak_true_far_passed_frac_S5", **{r["run"]: float(r["s_eligible_true_far_seed_txn"]) / float(r["s_finite_true_far_seed_txn"])
                                                 for r in rows(gate) if r["policy"].startswith("S5")})

    obs = ROT / "exp1_observability_summary.csv"
    inputs.append(obs)
    for r in rows(obs):
        if r["run"] in ("Straight3", "B") and r["zone"] == "Near" and r["max_depth"] == "3" and r["alpha_deg"] in ("0", "45"):
            add(f"rt_near_{r['run']}_alpha{r['alpha_deg']}", heading_std_bound_p50_deg=float(r["crlb_deg_p50"]),
                blind_frac=float(r["blind_frac_lt_0p4"]))

    transfer = ROT / "exp2_stageA_transfer_matrix.csv"
    inputs.append(transfer)
    for r in rows(transfer):
        if (r["scenario"], r["max_depth"], r["alpha_train"], r["alpha_test"], r["k_shot"], r["zone"]) == \
                ("HW_NOMINAL", "3", "0", "45", "0", "All") and r["eval_set"] != "static_test" \
                and r["model"] in ("M3_global", "LUT5_shifted", "M5_shifted"):
            add(f"rt_transfer_0to45_{r['eval_set']}_{r['model']}", s_rmse=float(r["s_rmse"]), resid_rho1=float(r["resid_rho1"]))

    parity = RES / "step1b_across_freeze/step1b_parity.json"
    inputs.append(parity)
    frozen = json.loads(parity.read_text(encoding="utf-8"))["frozen_global_model"]
    add("frozen_global_model", delta_deg=frozen["delta_rad"] * 57.29577951308232, g=frozen["g"], kappa=frozen["shape"],
        contrast_factor_exp_minus_kappa=2.718281828459045 ** -frozen["shape"])

    manifest = dict(question_id="F6_CAUSAL_DX_REVIEW_20261214", role="REVIEWER", read_only=True,
                    source_commit="96dc794d4d2cbba9c55afea5392f649fe4d3362d",
                    command=["python", "research/f6_causal_dx_review_20261214/verify_claims.py"],
                    recorded_at=datetime.now(timezone.utc).isoformat(), python=sys.version.split()[0],
                    input_sha256={str(p.relative_to(HERE.parent)).replace("\\", "/"): sha(p) for p in inputs},
                    sha256={"verify_claims.py": sha(Path(__file__))}, results=out)
    (HERE / "VERIFY_CLAIMS.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for item in out:
        print(json.dumps(item, ensure_ascii=False))


if __name__ == "__main__":
    main()
