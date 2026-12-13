# F6 corridor causal polarization cutoff verification

This directory records the 2026-12-13 F6 corridor analysis batch and its supporting local results. It is based on Phase 2B commit [9a6092a](https://github.com/myoungsunk/sionna-resimulation/commit/9a6092a2cbe9506801adef2e99d2bdef77ead9f5).

## Latest software verification

- [Run manifest](meas_ffd_ekf_results/causal_dx_fair_and_stress_20261213/MANIFEST.json) records six exact parity checks, 112 nominal replays, 150 stress replays, and results against the frozen criteria.
- [Same-cutoff model comparison](meas_ffd_ekf_results/causal_dx_fair_and_stress_20261213/CHECK1_FAIR_GROUP_SUMMARY.csv)
- [Cutoff sensitivity](meas_ffd_ekf_results/causal_dx_fair_and_stress_20261213/CHECK1_CUTOFF_SENSITIVITY.csv)
- [Initial-heading stress](meas_ffd_ekf_results/causal_dx_fair_and_stress_20261213/CHECK2_STRESS_INIT_HEADING.csv)

The gate uses the absolute estimated longitudinal displacement from the anchor after the range update. Under the neutral MP policy, M3_global recovered in all 20 initializations at 10 degrees on each of the five stress recordings, with zero mirror cases. These software checks use the same eight recordings; the original [Step 1B decision](meas_ffd_ekf_results/step1b_across_freeze/step1b_parity.json) and the [Exp 3 prerequisite record](meas_ffd_ekf_results/sim_anchor_rot_feasibility/STAGEB_STEP1B_PREREQUISITE.json) record the earlier freeze state.

## Supporting evidence and reproduction

- [Causal-cutoff and static-sweep report](meas_ffd_ekf_results/sim_anchor_rot_feasibility/attachment_followup_20261213/RESULTS_KO.md)
- [A2_R20 corrected residual table](meas_ffd_ekf_results/sim_anchor_rot_feasibility/attachment_followup_20261213/static_far_harmonics/A2_R20_FAR_RESIDUALS_CORRECTED.csv)
- [Latest replay runner](meas_ffd_ekf_results/causal_dx_fair_and_stress_20261213_work/run_batch.py) and [aggregation code](meas_ffd_ekf_results/causal_dx_fair_and_stress_20261213_work/aggregate.py)
- [Open-loop anchor-rotation parity](meas_ffd_ekf_results/sim_anchor_rot_feasibility/sim_rot_open_loop_parity.json)

The earlier A2 Far residual export under the local-data folder is retained as an input to reproduce the coordinate correction. Its predicted values used the Drive-to-Map offset twice. Use the corrected table for analysis.

Scripts and results preserve their relative layout from the original workspace. Re-execution requires the frozen local measurement and antenna assets and checkpoint identified in the manifests. Raw recordings, bulky RT channel caches, and the checkpoint database are stored separately. [SHA256SUMS](SHA256SUMS) covers every file in this directory apart from the checksum list itself.
