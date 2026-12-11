# B·C2 주행 실측 (R13판, 2026-12-11 새벽) — 실측 EKF용

TurtleBot3 Waffle Pi가 복도에서 0.03 m/s로 달리며 300 ms마다 UWB(Mode 6) 탐침을 한 기록이다.
두 주행 모두 중간에 안전 정지했다. **B는 46단계 중 27단계, C2는 99단계 중 17단계까지**만 있다.

| | B (b_loop3) | C2 (c2_zigzag3) |
|---|---|---|
| rosbag 구간 | 939 s | 483 s |
| Tag txn | 2772 (Anchor 2786) | 1415 (Anchor 1524) |
| 포트 A·B 둘 다 받은 txn | 2716 | 1411 |
| 정지 이유 | 보정 잠김 뒤 자가 정지 2회 | (5.8, 0.4) 회전 자리에서 라이다 맞춤 끊김 |

좌표: P01(출발점) 기준, x = 복도 방향 앞 +, y = 왼쪽 +, yaw = 왼쪽 회전 +. 단위 m, rad.

## 폴더

- `B/collection/`, `C2/collection/` — Pi의 `F6_execute_E1/collection`에서 가져온 원본(rosbag, capture 일부)
- `labpc/` — Anchor 쪽 기록(Lab PC 직렬 중계 `.bin`), `anchor.py`, runs_r13의 `SHA256SUMS.txt`
- `RECOVERY_B_R13_20261211/` — B의 마무리 실패를 PC에서 복구한 것(위치표 포함)
- `FLOOR_TILE_MAP_20261211/` — 바닥 타일 틈 지도, 경로 위 수신 세기, `rf_points_B.csv`, `rf_points_C2.csv`
- `ekf_export/` — 이 문서의 확인 스크립트와 결과, **`rf_txn_B.csv`, `rf_txn_C2.csv`**
- `maps/` — 이전에 만든 라이다 지도 두 가지(5절)
- `station_sweep/` — 거리(range)가 들어 있는 station sweep 실측(FAFB12R5)

## 1. /imu (`ekf_export/check_imu_clock.txt`)

- `sensor_msgs/Imu`, frame `imu_link`. **약 20.3 Hz**. header.stamp 간격 중앙 49.3 ms(p01 40, p99 62, 최대 72 ms).
- **angular_velocity.z 단위는 rad/s, 부호는 왼쪽 회전이 +.**
  - z 적분과 /odom yaw의 기울기: B 1.0017, C2 1.0024(잔차 0.27°, 0.32°).
  - B 첫 회전(계획 +90°): 라이다 +91.3°, 자이로 적분 +89.5°, odom +90.4°.
- /imu와 /odom의 header.stamp는 **완전히 같다**(같은 드라이버 주기). /odom yaw 변화 = imu orientation yaw 변화.
- 정지 중 wz는 정확히 0.0이다(잡음 0). 드라이버가 정지 구간을 0으로 내보내는 것으로 보이며 원인은 확인하지 않았다. 정지 구간으로 자이로 잡음·바이어스를 추정하면 안 된다.
- imu orientation의 절대 yaw는 0에서 시작하지 않는다(변화량만 쓸 것).
- `ekf_export/bagread.py`가 ROS 없이 `.db3`의 /imu, /odom을 읽는다.

## 2. 시계

Pi 한 대의 두 시계만 쓴다: 단조 시계 `mono`(부팅 후 초)와 벽시계 `wall`(epoch ns).

```
wall_ns = mono_ns + wall_minus_mono_ns        # clock_fit.json, B 1796899307550678496 / C2 ...589
mono_ns = slope_ns_per_us * esp_us + intercept_mono_ns   # Tag(ESP32) 시계 → Pi mono, clock_fit.json
```

| 자료 | 시각 필드 | 시계 |
|---|---|---|
| rosbag `timestamp` | 수신 시각 | wall. header.stamp보다 중앙 29 ms(p99 53 ms) 늦다. **header.stamp를 쓸 것** |
| rosbag header.stamp | 센서 시각 | wall |
| `uwb_times.csv` | `t_begin_mono_ns`, `t_begin_wall_ns` | 둘 다 있음. 차이는 전 구간 상수(위 값과 100 ns 이내) |
| `uwb_times.csv` | `begin_us`, `end_us` | Tag ESP32 시계. 위 식으로 mono와 1 ns 이내 일치 |
| `rf_odom.jsonl` | `source_mono` | mono(초). /odom header.stamp를 mono로 옮긴 값(중앙 0.03 ms 일치) |
| `lidar_estimate.jsonl` | `scan_t`(mono 초), `stamp_ns`(wall) | 둘의 차이가 위 상수와 중앙 0.03 ms, 폭 B 4.5 ms / C2 1.2 ms |
| Anchor `.bin` | `begin_us` | **Anchor 자체 시계. Pi 시계로 바꾸는 식이 없다. txn 번호로 맞출 것** |

- `rf_odom.raw_odom`은 /odom pose와 같은 값이다(원점 이동 없음).
- Tag 시계 맞춤의 품질: 잔차 최대 B 2.77 ms, C2 13.61 ms. 키트 기준(2 ms)으로는 둘 다 FAIL이다. 0.03 m/s에서 위치로 0.1 mm, 0.4 mm에 해당한다.
- B의 RECOVERY `rf_odom.jsonl`에는 보간(INTERPOLATED) 행이 있어 /odom 시각과 일치하지 않는 행이 있다(p99 19 ms).

## 3. RF: `.rfb5` 파서와 txn별 표

- 파서 `ekf_export/rfb5.py`: 머리 `<IBBHIIII`(magic `RFB5`) + JSON + 원시 바이트. Tag 파일과 Anchor `.bin`이 같은 틀이다(`labpc/anchor.py`와 동일).
- Tag `RESULT` 하나가 txn 하나다. 300 ms마다 `ABA`와 `BAB`가 번갈아 온다.
  - `ABA`: POLL, A1, B, A2 / `BAB`: POLL, B1, A, B2. 탐침마다 `fp_dbm`, `rx_dbm`이 있다.
  - Tag RESULT의 원시 11904바이트는 CIR(3칸 × 992샘플)이며 여기서는 풀지 않았다.
- **`rf_txn_B.csv`, `rf_txn_C2.csv`** (txn마다 한 줄, Tag와 Anchor를 txn으로 합침)
  - `fp_A_dbm`, `fp_B_dbm`: 그 txn에서 받은 포트별 탐침의 첫 경로 전력을 mW로 평균한 뒤 dBm으로.
  - `s = (P_A − P_B)/(P_A + P_B)`, `D_db = 10·log10(P_A/P_B)`, `P_dbm = 평균 전력`.
  - 거리: `range_direct_m`, `range_a_direct_m`/`range_b_direct_m`(그 txn의 다리 쪽만 값이 있음), `range_ci_inst_m`, `range_ci3_m`.
  - `anchor_ok`, `anchor_failure`, `anchor_range_direct_m`: Anchor `.bin`에서. Tag와 Anchor의 거리 값은 공통 txn 전부에서 같은 수다.
  - `x_m`, `y_m`: 라이다 맞춤을 시간으로 보간한 위치(`rf_points_*.csv`와 같음). `fit_gap_s`가 크면 믿지 말 것.
- **station sweep(FAFB12R5)과 같은 s 정의를 쓸 수 있다.** PAPER1 cell 10의 정의(POLL 제외, `fp_dbm` → mW, txn 안에서 포트별 평균, `(A−B)/(A+B)`)를 그대로 적용했다. 포트 구분도 같다: `rf_probes_r5.csv`의 `route`는 탐침 이름 첫 글자이고 `ctrl`은 A=1, B=0이며, R13 기록도 같다.
- 주의
  - 거리에 튀는 값이 있다(B 최대 40.99 m, C2 최소 −96639 m). 범위로 걸러 쓸 것.
  - `fp_dbm`과 `fp_dbm_uncorrected`를 둘 다 넣었다. FAFB12R5의 `fp_dbm`이 어느 쪽인지는 확인하지 못했다.
  - 주행 중 측정이다. txn 하나(약 0.1 s) 동안 3 mm 움직인다. station sweep은 정지 측정이다.
  - Anchor 쪽에만 있는 txn(B 14개, C2 109개)은 Tag가 받지 못했거나 로봇 정지 뒤의 것이다.

## 4. 위치표

- **B**: 주행 원본 `B/collection/capture/rf_location_labels.json`은 마무리 실패 때 남은 부분 표다(2772행 중 84행이 `ODOM_UNAVAILABLE`).
  `RECOVERY_B_R13_20261211/capture/rf_location_labels.json`이 복구본이다(84 → 0, `LIDAR_OBSERVED` 2643, `ODOM_ONLY` 129). 복구는 PC에서만 검증했고 복구 도구는 코드 감사를 받지 않았다.
  - **`lidar.projected_xy_m`을 그대로 위치로 쓰면 안 된다.** `observed_rank`가 1인 행(1090개, 주로 x 4 m 너머)은 관측된 방향 성분만 남긴 값이라 x가 빠져 있다(보간 위치와 5 m 차이). rank 2 행(1553개)은 보간 위치와 중앙 5 cm 차이다.
  - 전 구간 위치가 필요하면 `odom.corrected_odom` 또는 `rf_txn_B.csv`의 `x_m`, `y_m`을 쓸 것.
- **C2**: 정식 위치표가 없다. `C2/collection/capture/rf_location_labels.json`은 행이 0개인 빈 표다. 위치는 `rf_points_C2.csv`(= `rf_txn_C2.csv`의 `x_m`, `y_m`)뿐이다.
- **x 4 m 너머는 복도 방향 위치가 부정확하다.** 기준 지도에 먼 쪽 지표가 거의 없어 스캔마다 x가 15~20 cm 튄다(좌우 y는 정상).

## 5. 라이다 기준 지도와 `lidar_estimate.jsonl`

### 기준 지도

- **이 주행은 점유 격자 지도나 pbstream을 기준으로 쓰지 않는다.** (비교용 지도는 아래 `maps/`.)
- 기준은 **P01에서 정지해 찍은 스캔 한 묶음**이다: `B/collection/capture/scans/P001.npz`, `C2/.../scans/P001.npz`. 주행마다 출발 직후 새로 찍는다.
  - 원시 `ranges`(스캔 10장), `angle_min`, `angle_inc`, `range_min`, `range_max`가 들어 있다. 거르지 않은 값이다(먼 벽 10.2~10.4 m 포함).
  - 추정기는 이것을 차체 좌표로 옮기고(레이저 장착 보정 포함) 0.30 m < 거리 < 6 m만 남긴 뒤, 3 cm 칸 평균 점으로 만들고 각 점에 직선 방향(이웃 8점 PCA)을 붙여 쓴다(`rotation_track._points`, `_anchor`).
  - **원점은 P01에서의 로봇(차체) 자세, 해상도 개념은 3 cm 칸 평균이다.** x = P01에서 로봇이 보던 방향.
- `alignment_reference.npz`(sha256 8c6188ea…)는 출발 정렬용 기준이다. 12-10에 찍은 P01 스캔 10장과 그 점구름(`cloud`, 290점, 반경 5.6 m 이내)이 들어 있다. 주행 중 맞춤에는 쓰이지 않는다.
- 벽 위치(기준 점구름에서 맞춘 값): 왼쪽 벽 y ≈ +0.97 m, 오른쪽 벽 y ≈ −1.0 m, 복도 폭 1.978 m, P01 뒤 벽 x ≈ −2.05 m, 복도 길이 12.258 m(줄자 값, 키트 상수).
- 그 밖의 `scans/*.npz`: `A01`~는 출발 정렬 때의 정지 스캔, B의 `P028.npz`는 27단계 뒤 정지 스캔이다. 같은 틀이다.
- rosbag의 `/scan`으로 직접 다시 맞춰 볼 수 있다. `/tf_static`에 레이저 장착 자세가 있다.

### 이전에 만든 라이다 지도 (`maps/`)

주행이 기준으로 쓴 것은 아니지만, 경로를 실제 복도와 비교할 수 있는 지도가 두 가지 있다. 둘 다 2026-12-03에 만들었다.

| 지도 | 파일 | 해상도·원점 | 만든 방법 |
|---|---|---|---|
| 정지 스캔 기준 지도 | `maps/REFERENCE_MAP_STATIC_20261203/reference_map_2cm.pgm` + `.yaml`, 점 목록 `reference_map_points.npz`, 설명 `REFERENCE_MAP_KO.md` | 2 cm, origin [-3.5, -3.0, 0] | 정지 스캔 51장을 한 장씩 따로 놓음(끝 벽 거리와 옆벽). 줄자 값과 길이·폭이 0~2 cm 안에서 맞음(한 항목만 4.5 cm) |
| Cartographer 지도 | `maps/cartographer_20261203/f6_map_gap_2d.pgm` + `.yaml` + `.pbstream`, 설명 `MAP_REPORT_KO.md` | 2.5 cm, origin은 yaml | 지도 주행 rosbag 22개, 전역 최적화 |

- **정지 스캔 기준 지도의 좌표**: x = 뒤쪽 끝 벽에서의 거리, y = 복도 가운데 선에서의 거리(+ 왼쪽).
- **P01 좌표 → 이 지도 좌표**: `x_map = x + 2.0477`, `y_map = y + 0.0057` (계획 파일 `end_wall`의 `rear0_m`, `lateral0_m`). 회전은 넣지 않았다. 확인: P01 기준 점구름을 이렇게 옮기면 왼쪽 벽이 y 0.982, 지도의 벽이 0.980이다.
- Cartographer 지도의 원점은 지도 주행의 출발 자세이고 P01 좌표로 옮기는 값은 구하지 않았다. yaml의 `image` 경로는 만든 PC의 경로라 고쳐 써야 한다.
- **겹쳐 본 그림**: `ekf_export/map_overlay_B_C2.png`(스크립트 `map_overlay.py`). 회색 = 기준 지도, 빨강 = 라이다 맞춤(`fit`), 초록 = odom만으로 본 경로(`odom_seed`).
  - 빨강이 앞뒤로 튀는 구간(지도 x 6.5~7.9 m)은 양쪽 벽이 밋밋하게 이어지는 곳이다. 벽의 꺾임과 들어간 자리는 지도 x 2.9~5 m에 몰려 있다.
  - 초록(odom)은 방향이 서서히 틀어진다. C2에서는 지도 x 7.7 m에서 벽 위(y 1.0)에 놓이므로 odom 쪽이 틀린 것이다. 좌우와 방향은 라이다 쪽이 맞다.

### `lidar_estimate.jsonl` 필드

첫 줄(`kind: reference`)은 기준을 만든 기록이다. 나머지는 스캔 하나에 한 줄(`kind: scan`)이다. 자세는 모두 `[x m, y m, yaw rad]`, 기준(P01) 좌표다.

| 필드 | 뜻 |
|---|---|
| `seq`, `reference` | 스캔 일련번호, 기준 이름(`P001`) |
| `window` | 그 스캔이 속한 주행 창. `L###` = 직선, `T###` = 제자리 회전, 번호는 계획 단계 |
| `scan_t`, `stamp_ns` | 스캔 시각. mono 초, wall ns(header.stamp) |
| `sent`, `answered`, `latency_s`, `fit_s` | 추정기에 보낸 시각, 답 받은 시각, 스캔부터 답까지 지연, 계산 시간 |
| `slow` | `fit_s` > 0.1 s. 참이면 주행에 쓰지 않음 |
| `raw_odom` | 스캔 시각의 /odom 자세(보간) |
| `odom_seed` | 기준을 찍은 뒤의 odom 이동만으로 계산한 자세 |
| `seed`, `seed_base` | 맞춤의 출발값. `seed_base`가 번호면 그 `seq`의 맞춤에 이후 odom 이동을 더한 값(연결), `null`이면 `odom_seed` |
| `fit` | 맞춤 결과 자세. 실패면 `null` |
| `information` | `[hxx, hxy, hyy]`. 마지막 반복의 위치 정보 행렬(가중 J^T J). **hxx가 작으면 x가 관측되지 않은 것** |
| `innovation`, `innovation_seed` | `fit`이 `odom_seed` / `seed`에서 벗어난 양(출발값의 차체 좌표) |
| `chain_rejected` | 맞춤이 `seed`에서 6 cm 또는 2° 넘게 벗어남. 다음 출발값으로 잇지 않고 주행에도 넘기지 않음 |
| `error` | `null` = 성공. `FIT_NONE` = 짝 부족으로 실패. `NO_REFERENCE`, 예외 이름 등 |

**맞춤 기준**(`rotation_track._fit`, R13판): 점-직선 ICP 8회, Cauchy 가중(1 cm). 짝 인정 거리는 처음 2회 10 cm, 이후 5 cm이고 직선 모양 점만 쓴다. **어느 반복에서든 짝이 60개 미만이면 실패(`FIT_NONE`)**. 별도의 맞춤 점수 열은 없다. 품질은 `information`과 `innovation_seed`로 본다.

### 후반부에서 `fit`의 x가 튀는 것에 대해

- **x 4 m 너머에서 `fit`의 x가 스캔마다 15~20 cm 튀는 것은 로봇의 실제 움직임이 아닐 가능성이 높다.** 그 구간은 `information[0]`(hxx)이 0.13~0.27로, 출발점(22)의 1/100 이하다. 기준에 복도 방향을 잡아 줄 점이 거의 없어(6 m 제한 안에서 x 3 m 너머 12점) 맞춤이 x 방향으로 미끄러진다. 키트 설명에도 같은 내용이 있다.
- 근거: 같은 시각의 /odom과 자이로에는 그런 15~20 cm 왕복이 없다(0.03 m/s로 주행). y와 yaw는 양쪽 벽 덕에 끝까지 잘 잡힌다(hyy 42~93).
- 키트는 이 때문에 주행 중 자세를 만들 때, 맞춤이 잡은 방향 성분만 쓰고 나머지는 출발값(odom)을 쓴다. `lidar_estimate.jsonl`의 `fit`은 그 처리 전의 날 값이다.
- **확인하지 않은 것**: 실제 이동을 독립된 방법(줄자, 외부 카메라)으로 재지 않았다. 추정기의 거리 제한을 8 m로 올리면 P01 뒤 벽이 짝으로 잡혀 4~5 m 구간의 튐이 약 12 cm에서 2~3 cm로 준다는 재생 결과가 있다(다른 세션의 보고, 여기서 재현하지 않음).

## 6. 넣지 않은 것

- Anchor의 사설망 주소가 적힌 파일 12개는 공개 저장소라서 뺐다(`RECOVERY_B_R13_20261211`의 `capture.json`, `rf_stream/request.json`, `session.json`, `worker.log`, `route_001/run.json`, `route_001/state.json`, capture와 verify_view 양쪽). 해시는 `WITHHELD.txt`에 있다.
- `collection`에서는 요청된 파일만 넣었다(keyframes, runtime_diagnostics 등은 RECOVERY 쪽에만 있음).

## 7. 다시 만들기

```
python ekf_export/check_imu_clock.py <runs_r13>
python ekf_export/rf_txn_export.py <runs_r13>
```
