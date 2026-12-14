# R30 RF 주행 6개: 시계 오차 값과 EKF 입력 추출 가능 여부 (2026-12-14, 계산·확인만)

**배경.** 사용자 지시를 감사 세션이 전달했습니다. 원본(`r7_runs/runs_r30/`)은 읽기만 했고, sha256이 전달받은 값과 같습니다. tar에서는 `timesync.jsonl`, `clock_fit.json`, `rf_location_labels.json`, `uwb_times.csv`만 scratch로 풀었습니다. capture.json, plan.json은 이 폴더에 넣지 않았습니다.

**계산 방법.** `TAG_CLOCK_FIT_FAIL_20261214`의 `survey.py`, `loo.py`를 그대로 썼습니다(입력 경로만 바꾼 `survey_t5.sh`, `loo_t5.sh`). 결과는 `survey_t5.json`, `loo_t5.json`입니다.

## 1. 정직한 시계 오차 값

**표의 열.**
- **기준 잔차**: 키트의 `residual_abs_max`.
- **늦은 burst**: 8표본이 모두 2 ms 넘게 늦은 스트림 burst의 수.
- **한 burst 뺀 직선 이동**: burst 하나를 빼고 다시 맞출 때 직선이 움직이는 최대값.
- **quiet 교차**: 시작·끝 quiet burst만의 직선과의 차이.
- **정직한 오차**: 위 두 값 중 큰 것.

| 주행 | 결과 | burst (스트림) | 길이 | 기준 잔차 | 늦은 burst | 끝 quiet | 한 burst 뺀 직선 이동 | quiet 교차 | **정직한 오차** |
|---|---|---|---|---|---|---|---|---|---|
| B_SEAM055 | 완주 | 11 (9) | 576 s | 20.44 FAIL | 3 | 있음 | 0.48 | 0.20 | **0.48 ms** |
| b_loop3 (원래 B) | 46/46 이동, FINALIZE 초과 | 25 (23) | 1499 s | 19.27 FAIL | 10 | 있음 | 0.94 | 0.87 | **0.94 ms** |
| C2-A | 완주 | 13 (11) | 698 s | 16.52 FAIL | 1 | 있음 | 0.78 | 0.09 | **0.78 ms** |
| C2-S | 완주 | 12 (10) | 662 s | 17.00 FAIL | 1 | 있음 | 0.20 | 0.03 | **0.20 ms** |
| C2-T | 15/32 정지 | 8 (6) | 379 s | 0.85 PASS | 0 | 있음 | 0.17 | 0.14 | **0.17 ms** |
| 오리지널 C2 | 20/99 정지 | 9 (7) | 491 s | 18.67 FAIL | 2 | 있음 | 2.48 | 0.14 | **2.48 ms** |

- 6개 모두 끝 quiet burst가 있어 교차 확인이 됩니다. 정직한 오차는 0.17–2.48 ms로 **모두 몇 ms 안**입니다. 지시대로 그대로 써도 됩니다.
- 기준 잔차 13–21 ms의 FAIL은 앞 조사와 같은 측정 현상입니다(모든 표본이 늦게 처리된 burst).
- drift는 −5.4(C2-T) ~ +11.5 ppm입니다. C2-T만 부호가 다르지만, 그 런도 quiet 교차가 0.14 ms라 런 안에서는 맞습니다.

## 2. 완주한 주행의 라벨 오차와 EKF 입력

**(a) 시간 오차의 라벨 환산.** 속도 상한은 v 0.03 m/s(부스트 0.06), w 0.1 rad/s(부스트 0.2)입니다.

| 주행 | 정직한 오차 | 위치 | 방향 |
|---|---|---|---|
| B_SEAM055 | 0.48 ms | 0.014 mm (0.029) | 0.003° (0.006°) |
| C2-A | 0.78 ms | 0.023 mm (0.047) | 0.004° (0.009°) |
| C2-S | 0.20 ms | 0.006 mm (0.012) | 0.001° (0.002°) |
| b_loop3 (따로 표시) | 0.94 ms | 0.028 mm (0.056) | 0.005° (0.011°) |

괄호는 부스트 속도입니다. 라벨 위치 자체의 오차(라이다 맞춤 cm 단위)보다 수백 배 작습니다.

**라벨표.** 6개 모두 완전한 표입니다(partial 아님, 행 수 = `uwb_times.csv` 행 수, ODOM_UNAVAILABLE 0).

| 주행 | 행 | LIDAR_OBSERVED | ODOM_ONLY | rank 1 (x 성분 없음) |
|---|---|---|---|---|
| B_SEAM055 | 1,901 | 1,834 | 67 | 302 |
| b_loop3 | 4,961 | 4,811 | 150 | 839 |
| C2-A | 2,295 | 2,205 | 90 | 197 |
| C2-S | 2,176 | 2,084 | 92 | 40 |
| C2-T | 1,256 | 1,199 | 57 | 1 |
| 오리지널 C2 | 1,621 | 1,558 | 63 | 227 |

**(b) 필터에 넣을 산출물을 뽑을 수 있는가: 가능합니다.**

- **"필터"가 무엇인가 (추정).**
  - 사용자 저장소 `myoungsunk/sionna-resimulation`의 **실측 EKF**로 봅니다.
  - 근거 1: 앞서 올린 `data/b-c2-r13-20261211` 브랜치 README 첫 줄이 "B·C2 주행 실측 — 실측 EKF용"입니다.
  - 근거 2: 같은 저장소에 `experiment/drsd-ekf-20261211` 브랜치가 있습니다.
  - EKF 코드가 실제로 읽는 열은 열어 보지 않았습니다(blob을 받지 않음). 아래는 R13 내보내기 형식에 맞춘 확인입니다.
- **R13 내보내기 경로.** `fusion_fafb13_20261206/EKF_EXPORT_B_C2_R13_20261211/`(`rf_txn_export.py`, `check_imu_clock.py`, `bagread.py`, `rfb5.py`, `stage_upload.py`)와 `FLOOR_TILE_MAP_20261211/rf_extract.py`입니다.
- **입력이 6개 런 모두에 있는가: 전부 있습니다.**
  - rosbag(`rosbag_0.db3`, `metadata.yaml`)
  - `rf_odom.jsonl`, `lidar_estimate.jsonl`, `rf_location_labels.json`, `alignment_reference.npz`, `scans/*.npz`
  - `rf_stream/route_001/{uwb_times.csv, clock_fit.json, timesync.jsonl}`, `tag_raw.rfb5` 조각
  - Anchor 쪽 Lab PC 직렬 기록: 런마다 1개이고 route id로 1:1 대응됩니다.

    | Lab PC 파일 | route id | 주행 |
    |---|---|---|
    | serial_20261213T150045Z.bin | 1353910160 | B_SEAM055 |
    | serial_20261213T160416Z.bin | 3112838542 | b_loop3 |
    | serial_20261213T164549Z.bin | 3004557338 | C2-T |
    | serial_20261213T170543Z.bin | 1110222823 | C2-A |
    | serial_20261213T172856Z.bin | 3113509332 | C2-S |
    | serial_20261213T175031Z.bin | 274902622 | 오리지널 C2 |

- **그대로 쓸 수 있는가: 경로만 바꾸면 됩니다.** R13 스크립트들은 런 폴더, route id, `.bin` 이름, tag_raw 경로를 코드에 박아 두었습니다. 위 표의 값으로 바꾼 사본이 필요합니다. 형식 변환은 필요 없습니다(같은 RFB5 틀, 같은 열).
- **R13보다 나은 점.** R13에서는 B 라벨이 부분 표였고 C2는 빈 표였습니다. 이번에는 6개 모두 완전한 라벨표가 있습니다.
- **주의 (R13 README와 같음).**
  - rank 1 행의 `lidar.projected_xy_m`은 x가 빠진 값입니다. 전 구간 위치는 `odom.corrected_odom`이나 rf_extract의 보간 위치를 쓰십시오.
  - x 4 m 너머 라이다 x의 튐, 거리 튀는 값도 R13과 같이 주의해야 합니다.
- **공개 저장소에 올릴 때.** Anchor 사설망 주소가 든 파일(capture.json, rf_stream의 request.json, session.json, worker.log, run.json, state.json 등)은 `stage_upload.py`처럼 빼야 합니다.
- **하지 않은 것.** 실제 추출 실행, EKF 실행, GitHub 업로드(지시 범위 밖), EKF 코드의 입력 열 직접 확인.
