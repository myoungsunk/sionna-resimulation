# R30 map reference trajectories (2026-12-14)

**Map reference, not ground truth.** These are the robot poses of the R30 runs from registering every LiDAR scan to a static corridor map. They have not been checked against an independent measurement (tape or floor marks). Use them as the reference for re-evaluating the EKF instead of `rf_location_labels`, with the uncertainties below.

Runs: `b_loop3_rf`, `c2a_rf`, `c2s_rf`, `c2orig_rf`, `c2t_rf` (the folders of this branch). All runs are at 0.03 m/s.

## Files

| Path | Content |
|---|---|
| `trajectories/<run>_no_curtain.csv` | **Primary.** One row per scan: `t_mono_s`, `x_m`, `y_m`, `yaw_rad` (frame below), `map_*` (map frame), `inliers`, `rms_m`, `x_facing`, `fit_accepted` |
| `trajectories/<run>_full_map.csv` | Same, with the front curtain partition kept in the map (sensitivity only) |
| `rf_joined/<run>_rf_joined.csv` | One row per row of `ekf_export/rf_points_<run>.csv` (same order; join on `txn`, `t_mono`). Columns below |
| `meta.json` | Per run: P001 pose in the map and its fit rms, clock offset, curtain sensitivity, input sha256 |
| `compare/` | Summary statistics of label − map (`compare_<run>.json`; `compare/full_map/` for the curtain version) and `map_check.json` |
| `map/reference_map_points.npz` | The map points (`xy_m`, metres), sha256 `2a741c871d5ceb388857a286ad658943483bd7394fc933bc1f9e9a9b5d704215` (Git LFS) |
| `tools/` | `mapref.py` (registration), `compare.py`, `map_check.py`, `make_tables.py` (these tables) |

### `rf_joined` columns

- `txn`, `t_mono`, `pair_leg`, `rf_ok`, `rf_points_x_m`, `rf_points_y_m`: copied from `ekf_export/rf_points_<run>.csv`. The RF measurements themselves stay in the run folders; link them by these columns.
- `label_status` (`LIDAR_OBSERVED` / `ODOM_ONLY`), `label_rank`, `label_x_m`, `label_y_m`, `label_yaw_rad`: from `rf_location_labels.json`.
  - With `label_rank` 1, the label position is a projection: the direction the live fit did not observe is set to 0 (`observed_projector`). `label_minus_map_*` uses the same projection, so only the observed direction is compared.
- `map_x_m`, `map_y_m`, `map_yaw_rad`: the map reference at `t_mono` (linear interpolation between scans). `map_full_*` is the version with the curtain.
- `label_minus_map_*`, `rf_points_minus_map_*`: differences.
- Flags:
  - `zone_step`: x 0.8–3.75, the wall recess and narrow part.
  - `zone_slip`: x 4.25–4.75 and 5.25–5.75.
  - `zone_curtain_near`: map x > 11.5 m from the rear wall. No R30 row has it.
  - `map_weak`: fewer than 30 corridor-axis-facing map matches, or a rejected scan. No R30 row has it.
  - `map_inside`: the time is inside the trajectory.

## Frame and clock

- Frame: the robot body at each run's `capture/scans/P001_lidar_ref.npz` (x forward, y left). This is the frame of `rf_location_labels.json` and `rf_points`.
- Clock: `t_mono` is the Pi CLOCK_MONOTONIC in seconds, the clock of `rf_points.t_mono` and `t_begin_mono_ns`.
  - Scan header stamps were converted with `clock_offset_ns` in `meta.json`.
  - The offset is the median of the (stamp_ns, scan_t) pairs of the kit `lidar_estimate.jsonl`. The pairs spread by 0.6–4 ms.

## Method

- **Map:** the static map of 2026-12-03, built from 51 stop scans taken before R30.
  - It contains no R30 scan.
  - Its widths and length agree with tape to 0–2 cm, except one width at 4.5 cm.
- **Scan points:** each scan is converted to body points with the kit's `sweep.scanproc.scan_to_base_points` (registration extrinsic `laser_xy_m` [-0.087, 0], `laser_yaw_rad` 0.0314). Points within 0.28 m are dropped.
- **Registration:** each scan is registered to the map with point-to-plane ICP, range 12 m, so the rear end wall and the step faces fix the along-corridor position. The start value is the previous pose plus the `/odom` change.
  - A scan is accepted with at least 60 % matches, rms ≤ 3 cm and within 15 cm of the start value. Every scan of the five runs was accepted.
  - No smoothing.
- **P001 frame:** the run's 30 reference scans are registered to the map. The fit rms is 4.0–4.3 mm in all runs.

## Uncertainty (what the data supports)

| Quantity | Value | Basis |
|---|---|---|
| Lateral (y) | ~1–2 cm | Side walls fix it. Curtain/no-curtain differ by median 0.5 cm, p95 1.5–1.9 cm. Map walls in the P001 frame are within 1.6 cm of the recorded walls (+0.973 / −1.005 m); width within 2–4 mm |
| Along (x) | median 1–2 cm, **p95 5–8 cm**, max 22 cm | Depends on keeping the front curtain partition in the map (it moves and reads ~20 cm long from behind). The primary version leaves it out |
| Heading | ±3 mrad at standstill; curtain/no-curtain median 2–3 mrad, p95 8–11 mrad | Single-scan ICP, no smoothing |
| Map itself | tape 0–2 cm (one width 4.5 cm), wall thickness 3–6 cm, corners ±5 cm | 2026-12-03 map report |

## Limits

- No independent check: tape or floor marks were not compared. Tile seams are not visible to the LiDAR.
- Same LiDAR and the same mounting values as the robot's own estimate. An error common to both (extrinsic, LiDAR range bias) does not show in the differences.
- The map is fixed as of 2026-12-03. Objects moved since then are not in it.
- Only 0.03 m/s runs.

## Observed in the labels (not explained)

- In four of five runs the label drifts to the left with x: slope 0.011–0.014 rad, label − map y from +2 cm at x 0–1 to +10 cm at x 5–6 in `b_loop3`. Label heading is +0.5–0.65° off.
- `c2a` is small; `c2t` has the opposite sign.
- `ekf_export/rf_points` are closer to the map: lateral median 0.8–2.4 cm, p95 2–4 cm.
- Re-evaluate the EKF against `map_*` here, not against the labels.

---

## 한글 요약

- **맵 기준 궤적이며 GT가 아닙니다.** R30 다섯 런의 LiDAR 스캔을 12-03 정지 스캔 맵에 맞춘 자세입니다. 줄자나 바닥 표시로 검증하지 않았습니다.
- 기본은 앞쪽 커튼 벽을 뺀 맵(`*_no_curtain.csv`)입니다. 커튼 포함판은 민감도용입니다.
- `rf_joined/`는 `ekf_export/rf_points`와 같은 행 순서로, txn과 t_mono로 연결합니다. 각 행에 맵 기준 x, y, yaw, 라벨 값, 차이, 구간 표시가 있습니다.
- 불확실성
  - 옆 약 1–2 cm
  - 앞뒤 95% 5–8 cm(커튼에 따라 달라짐)
  - 방향: 정지 때 ±3 mrad, 커튼 판끼리 95% 8–11 mrad
- 한계: 같은 LiDAR와 장착값을 씁니다. 맵은 12-03 상태로 고정이고, 0.03 m/s 런뿐입니다.
- 라벨은 네 런에서 x를 따라 왼쪽으로 벌어집니다(0.011–0.014 rad). EKF 평가는 라벨 대신 이 맵 기준으로 해 주세요.
