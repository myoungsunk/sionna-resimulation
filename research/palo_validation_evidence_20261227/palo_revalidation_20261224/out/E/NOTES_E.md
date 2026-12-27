# Lane E notes: judgement tools in kit46 (64173c59)

Everything here is SYNTHETIC. No trial data, no prices. The tools were not patched.

## Outcome
The arithmetic is right, but the tools do not guard their inputs. All 24 reported bad inputs still change the verdict with exit code 0 or 3 and no warning. They were found in `stage4/kitcheck/REPORT_KO.md` (section K5) with data in `k5_adversarial.csv`; each is kept as a runnable input in `cases/SYNTHETIC_<number>/`. Do not run the tools on trial data without a preflight check.

## Where behaviour differs from the guide
| # | Guide | Tool | Reproducing input (`cases/SYNTHETIC_...`) |
|---|---|---|---|
| 1 | 06: under 20 independent blocks, no verdict | `min_blocks` may be 2; 2, 5 and 19 blocks gave JOINT | `4-2`, `s4_n5`, `s4_n19` |
| 2 | 06/08/11: normalise IDs, drop duplicates by date and log hash | Stage 4 folds case only. Stage 5 folds leading zeros of all-digit IDs only, not case. No date or hash column exists | `4-1`, `5-1`, `5-2`, `s4_alias_*`, `s5_dup_*` |
| 3 | 08: lack of data must not become FAIL | A malformed value in a present row (`10.0`, `True`, `2`, a time list, an empty metric with `all_valid=1`) counts as a failed visit and gives FAIL. Missing rows are handled correctly (UNPROVEN) | `5-9`, `5-10`, `s5_blank_metric_valid_1`, `s5_valid_2`, `s5_time_list` |
| 4 | 06: failure-rate increase must stay below 2 %p | A constant difference blanks the interval, so H3 failing every block gives UNRESOLVED, not LOSS; a constant -10 %p cannot give JOINT | `4-7`, `4-6`, `s4_fail_const_minus10` |
| 5 | 11: fix in advance how missing or late output enters RMSE | `denominator_policy` is free text. The survivor-only RMSE gives JOINT, the held-output RMSE gives UNRESOLVED | `s4_missing_rmse_survivors`, `s4_missing_rmse_held` |
| 6 | 11: check time-point lists | Only counts are compared; the lists are never an input | `s5_time_list` |
| 7 | 09: compare designs that passed the same service | Stage 6 accepts a hand-typed PASS and `n_anchors`; a position-only PASS can be compared with a pose PASS because `layouts_audit.csv` has no mode | `6-1`, `6-2`, `s6_position_vs_pose` |
| 8 | 09: without prices, report only the allowable extra cost | Prices are mandatory; no such output exists | `s6_no_prices` |
| 9 | Limits 0.5 deg, 1.10, 2, 5, 1 s, 10 s, -5 %p, alpha 0.05, target 0.95 | Taken from config/thresholds without comparison with the guide | `s4_loose_thresholds`, `s5_p_required_0.80`, `5-5` |
| 10 | Plan fixed before the trial | Stage 4 has no lock. Dropping 4 bad blocks from both files turned UNRESOLVED into JOINT | `s4_drop_bad_blocks` |

Also: Stage 4 reports errors with exit 1, Stages 5 and 6 with exit 2. Stage 6 returns 0 for an EXCLUDED pair. Stage 5 returns 3 for UNPROVEN as well as FAIL. Read the status column, not only the exit code.

Even at 20 blocks the false-gain rate at the 0.5 deg boundary is about 1.0 % against the nominal 0.42 % (normal blocks, gain only; `SYNTHETIC_k5_smalln.csv`). 20 is a floor, not a design size.

## What agrees with the guide
- Minimum zero-failure visits 72, 107, 162, by formula, exact arithmetic and the CLI (n-1 UNPROVEN exit 3, n PASS exit 0).
- PASS/FAIL/UNPROVEN: 2,000 cases against exact binomial arithmetic; missing rows block PASS and do not create FAIL.
- Stage 4: tail alpha/12, common block resampling, six metrics; an independent numpy version agrees on 13 named and 60 random tables. The cap allows exactly 10 s and rejects 10.001 s.
- Exit codes 0 / 3 / 2. Wrong digest, edit of any plan file, edited lock and lock overwrite are refused. Position mode needs its own trial and lock.
- Stage 6: 9 combinations match hand calculation; non-PASS pairs give no amounts.

## Line endings
- The worktree is CRLF (autocrlf). `kit_lf/` is an LF export of the same commit. All 118 rows of `tool_check_E.csv` were compared: the 47 K5 cases ran only on the CRLF checkout, the other 71 on both. Only `s5_lock_other_line_endings` differs, as intended.
- LF and CRLF inputs give identical verdicts and byte-identical output tables on both copies (`logs/crlf_inputs.log`). The tools do not report the line ending.
- The Stage 5 lock hashes raw bytes of the four plan files and of the script. The four LF/CRLF combinations gave four digests. Converting inputs after the lock, or evaluating with the other copy, stops with exit 2. This fails safe, but a git checkout on another PC can invalidate a valid pre-registration. On Windows the lock file is itself CRLF.
- Rule: lock and evaluate with the same exported LF copy, and carry plan and lock as a zip, not through git.
- Against `SHA256SUMS.txt`: zip 65/65; LF export 60/65; CRLF checkout 5/65 raw. The 5 files (`results/clip_diagnostic.csv`, `receipt_check.csv`, `repository_inventory.csv`, `tools/stage6/costs.csv`, `layouts.csv`) were CRLF in the zip and LF in the commit. No content differs.

## Smallest fix proposed (orchestrator decides)
Keep the tools and their locked hash unchanged. Add one preflight script that must pass first and that writes the tool inputs itself:
1. IDs: casefold, strip separators and leading zeros, reject collisions; require `date` and `source_log_sha256` per block/visit in a side table and reject repeats; reject identical data rows.
2. Stage 4: at least 20 blocks; config equal to the pre-registered limits; hash of config recorded before data; constant failure, exceedance or outage columns go to manual reading.
3. Stage 5: `actual_samples` as integer text, `all_valid` 0 or 1, no empty metric when `all_valid=1`, `method` in the 8 registered names, no comma in `anchor_ids`, alpha 0.05 and target 0.95.
4. Compare the evaluated time-point list with the planned list, and compute RMSE from it under the registered missing-output rule.
5. Stage 6: build `matched.csv` by script from `layouts_audit.csv` and `audit.json`, copying status, `n_installed`, mode and lock hash; refuse differing modes.
Units (rad/deg, cm/m, min/s, thousand won, month/year), swapped H2/H3 columns and a re-made lock cannot be found from the files. They need units fixed in the exporter and a lock digest recorded outside before the trial.

If the tools may be edited instead, the smallest edits are: Stage 4 `need(2<=c['min_blocks']` to `need(20<=c['min_blocks']`; Stage 5 `visit()` to raise on malformed values instead of returning False; Stage 5 to reject unknown `method` names. Any edit changes the script hash and invalidates earlier locks.

## Real inputs needed
**Stage 4**, one run per design, angle and model
- `blocks.csv`, one row per independent block: `block_id`, `design_id`; `n_expected`, `n_scored_h10/h1g/h2/h3` (planned time points, count, all equal); `L_h10`, `L_h1g`, `L_h2`, `L_h3` (heading RMSE deg, or task-point P95 m; H1 at 0 deg, H1 at gamma*, H2, H3); `p95_h2_m`, `p95_h3_m` (m, >0); `out2_h2/h3` (fraction 0-1 outside 2 sigma); `fail_h2/h3` (fraction 0-1); `outage_h2_s/h3_s` (longest outage, s).
- `config.json`: `design_id`, `block_ids`, `min_blocks` (>=20 and from pilot variance), `alpha` .05, `min_gain` .5 deg, `min_dpol` (not given in the guide, must be registered), `pos_ni_pct` 10, `out2_ni_pp` 5, `fail_ni_pp` 2, `outage_ni_s` 1, `outage_cap_s` 10, `fail_improve_pp` 5, `seed`, `draws` (alpha .05: >=4800), `denominator_policy`, `loss_unit`, `loss_definition`, `failure_definition`.

**Stage 5**, before the trial
- `domain.csv`: `cell`, `heading`, `area_m2`. `layouts.csv`: `layout`, `n_installed`, `k_active`, `method` (H1 H2 H3 R2 R3 R4 T3 T4), `tag_deg` (deg), `anchor_ids` (space or |), `scene_id`. `roster.csv`: `layout`, `cell`, `heading`, `block` (visit), `expected_samples` (integer), same visits for every layout.
- `thresholds.json`: `example_only` false, `alpha`, `p_required`, `max_position_m` (m), `max_heading_deg` (deg, null in position mode), `max_age_s` (s), `max_task_m` (m or null).

After the trial
- `outcomes.csv`: `layout`, `cell`, `heading`, `block`, `actual_samples` (integer), `all_valid` (0/1), `max_position_m` (m), `max_heading_deg` (deg), `max_age_s` (s), `max_task_m` (m or blank). One row per planned visit; no output is an explicit failure row. At least 72/107/162 fault-free visits per layout x cell x heading for K=1/6/100.

**Stage 6**
- `matched.csv`: `pair_id`, `role` (reference/proposed), `layout_id`, `site_id`, `mission_id`, `service_spec_id`, `capacity_robots`, `years` (integer), `currency` (3 letters), `robots`, `stage5_status`, `n_anchors`.
- `prices.csv`, rows low/base/high per layout, one currency and tax basis: site `site_fixed`, `site_operation_yr`; per anchor `anchor_hw`, `anchor_install`, `anchor_survey`, `anchor_cal`, `anchor_maintenance_yr`, `anchor_operation_yr`; per robot `robot_hw`, `robot_premium`, `robot_cal`, `robot_maintenance_yr`, `robot_operation_yr` (`_yr` = per year, others one-time); `source_note` (quote, date, exclusions).

**Side table the kit lacks**: block/visit ID, date, source log path and SHA-256, planned and actual time-point list, reason for each missing or late output.
