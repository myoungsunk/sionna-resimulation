# R30 RF 주행 6개 원시 데이터 (2026-12-13 주행, R30 키트) — 실측 EKF용

TurtleBot3 Waffle Pi 주행 기록입니다.
- **RF**: Tag 원시 기록과 Anchor 원시 기록.
- **센서**: rosbag(/odom, /imu, /scan 등), 라이다 맞춤, 오도메트리 라벨.
- **형식**: R13판(`data/b-c2-r13-20261211`)과 같습니다.
- **원시 파일**: 주행 폴더(`RUNS/run_X/F6_execute_E1`)를 그대로 옮겼습니다. 단, 아래 "올리지 않은 파일"은 뺐습니다.

## 주행과 결과

| 폴더 | 주행 | 결과 | RF 거래 수(Tag/Anchor) | 라벨 행 |
|---|---|---|---|---|
| `b_seam055_rf` | B 이음매 0.55 m | **완주** | 1,901 / 1,910 | 1,901 |
| `c2a_rf` | C2-A | **완주** | 2,295 / 2,314 | 2,295 |
| `c2s_rf` | C2-S | **완주** | 2,176 / 2,196 | 2,176 |
| `b_loop3_rf` | 원래 B (3바퀴) | **미완주로 분류.** 46/46 이동은 끝났으나 마감 검증이 시간 예산 초과로 실패. 기록 자체는 온전하고 라벨표도 완전함. | 4,961 / 4,980 | 4,961 |
| `c2t_rf` | C2-T | **미완주**, 15/32에서 정지 | 1,256 / 1,255 | 1,256 |
| `c2orig_rf` | 오리지널 C2 | **미완주**, 20/99에서 정지 | 1,621 / 1,630 | 1,621 |

라벨표(`collection/capture/rf_location_labels.json`)는 6개 모두 partial이 아니고, 행 수가 `uwb_times.csv`와 같습니다.

## 폴더 구성 (런마다)

- `collection/rosbag/rosbag_0.db3`, `metadata.yaml`: ROS 2 bag.
- `collection/capture/`
  - `rf_odom.jsonl`, `lidar_estimate.jsonl`, `rf_location_labels.json`, `alignment_reference.npz`, `scans/*.npz`, `keyframes/*.npz`
  - `rf_stream/route_001/{uwb_times.csv, clock_fit.json, timesync.jsonl}`
  - `rf_stream/**/tag_raw.rfb5`: Tag 원시 기록. 조각이 여럿이면 모두 있습니다.
- `observations.jsonl`, `events.jsonl`, `status_samples.json` 등: 주행 중 기록.
- `labpc/serial_*.bin`: Anchor 원시 기록(Lab PC 직렬). Tag와 같은 RFB5 틀이며 route id로 런과 짝지어집니다.

  | 파일 | route id | 런 |
  |---|---|---|
  | `serial_20261213T150045Z.bin` | 1353910160 | `b_seam055_rf` |
  | `serial_20261213T160416Z.bin` | 3112838542 | `b_loop3_rf` |
  | `serial_20261213T164549Z.bin` | 3004557338 | `c2t_rf` |
  | `serial_20261213T170543Z.bin` | 1110222823 | `c2a_rf` |
  | `serial_20261213T172856Z.bin` | 3113509332 | `c2s_rf` |
  | `serial_20261213T175031Z.bin` | 274902622 | `c2orig_rf` |

- `ekf_export/`: R13판 내보내기 스크립트에서 런 목록만 바꾼 사본과 그 산출물.
  - `rf_txn_<런>.csv`: txn별 포트 A/B 전력, s, D, 거리, Anchor 결과, 보간 위치 `x_m`, `y_m`.
  - `rf_points_<런>.csv`
  - `check_imu_clock_r30.txt`
  - 다시 만들기(저장소 루트에서):

    ```
    cd ekf_export
    python rf_txn_export_r30.py ..
    python check_imu_clock_r30.py ..
    ```

- `clock_check/`: 시계 맞춤 판정과 실제 오차 계산(아래).

## 시계 맞춤: FAIL 표시와 실제 오차

키트의 Tag 시계 맞춤 판정(`clock_fit.json`의 `verdict`)은 C2-T를 뺀 5개가 **FAIL**입니다. 원인은 측정 방식에 있습니다.
- 스트림 중 Tag는 약 300 ms 주기의 경계에서만 시간 맞춤에 답합니다.
- 그래서 한 burst의 8표본이 모두 늦게 처리되면, 그 burst의 잔차가 13–21 ms로 찍힙니다.

시각 변환식 자체의 오차는 그보다 훨씬 작습니다. 아래 "정직한 오차"는 두 값 중 큰 것입니다.
- burst 하나를 빼고 다시 맞출 때 직선이 움직이는 최대값
- 시작·끝 quiet burst만으로 맞춘 직선과의 차이

| 런 | 판정 잔차 | 정직한 오차 | drift |
|---|---|---|---|
| `b_seam055_rf` | 20.44 ms FAIL | 0.48 ms | 7.10 ppm |
| `b_loop3_rf` | 19.27 ms FAIL | 0.94 ms | 11.47 ppm |
| `c2a_rf` | 16.52 ms FAIL | 0.78 ms | 6.04 ppm |
| `c2s_rf` | 17.00 ms FAIL | 0.20 ms | 7.31 ppm |
| `c2t_rf` | 0.85 ms PASS | 0.17 ms | −5.40 ppm |
| `c2orig_rf` | 18.67 ms FAIL | 2.48 ms | 5.38 ppm |

- 0.94 ms를 최고 속도(0.06 m/s, 0.2 rad/s)로 환산하면 위치 0.06 mm 이하, 방향 0.011° 이하입니다.
- Tag 시각(`begin_us`)을 mono로 바꾸는 식은 `clock_fit.json`의 `slope_ns_per_us`, `intercept_mono_ns` 그대로이고, `uwb_times.csv`의 `t_begin_mono_ns`가 그 결과입니다(`ekf_export/check_imu_clock_r30.txt`).
- 계산 스크립트와 결과: `clock_check/`.

## 주의 (R13판과 같음)

- **rank 1 행의 x.** 라벨의 `lidar.observed_rank`가 1인 행에서 `lidar.projected_xy_m`은 x 성분이 빠진 값입니다(벽 하나만 보여 y만 관측). 위치로 쓰지 마십시오.
  - 전 구간 위치는 `odom.corrected_odom`이나 `ekf_export`의 `x_m`, `y_m`(라이다 맞춤 시간 보간)을 쓰십시오.
  - rank 1 행 수: B_SEAM055 302, b_loop3 839, C2-A 197, C2-S 40, C2-T 1, 오리지널 C2 227.
- **라이다 x의 튐.** x 4 m 너머에서는 라이다 맞춤 x가 튈 수 있습니다. 거리 값의 튐도 주의하십시오.
- **IMU.** `/imu` 약 20 Hz입니다. odom yaw는 IMU를 씁니다(`use_imu true`). bag에 `/joint_states`가 없어 좌우 바퀴는 분리할 수 없습니다.

## 올리지 않은 파일

공개 저장소이므로 다음이 든 파일은 통째로 뺐습니다(원본 tar에는 그대로 있음). 목록과 sha256은 `WITHHELD.txt`에 있습니다(런마다 같은 19종, 총 113개).
- Anchor 사설망 주소
- 기기 계정·호스트명
- 원격망 정보

뺀 파일:
- `plan.json`, `route_request.json`, `PRECHECK_READY.json`, `preflight/preflight.json`, `collection/preflight.json`, `rf_stream_prestart/request.json`, `collection.log`(5개 런)
- `collection/capture/capture.json`, `rf_stream/{request.json, session.json, worker.log}`, `rf_stream/route_001/{run.json, state.json}`
- `IDENTITY_BEFORE.json`, `IDENTITY_AFTER.json`, `RESULT.json`, `RESULT.intent.json`, `bringup.log`, `collection/capture/runtime_diagnostics.jsonl`

이 때문에 런 요약(`RESULT.json`)과 Pi 부하 기록(`runtime_diagnostics.jsonl`)은 이 저장소에 없습니다. 주행 결과는 위 표와 `events.jsonl`로 볼 수 있습니다.

## 출처와 무결성

- `SOURCE_MAP.tsv`: 파일마다 sha256, 크기, 원본 tar 이름과 그 sha256, tar 안의 경로.
- `SHA256SUMS`: 이 폴더 전체.
- 원본 tar(sha256):

  | tar | sha256 |
  |---|---|
  | `r30_b_seam055_rf.tar` | f44d858ddd6fefcafe6c8cf5204ec589d1c7536175672f4084c17348bace0d7a |
  | `r30_b_loop3_rf.tar` | 1a506c99… |
  | `r30_c2t_rf.tar` | d2d2462b… |
  | `r30_c2a_rf.tar` | 289a2a95… |
  | `r30_c2s_rf.tar` | b1ad7463… |
  | `r30_c2orig_rf.tar` | 4b73cd5b… |

  전체 값은 `SOURCE_MAP.tsv`에 있습니다.
