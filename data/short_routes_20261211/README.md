# 주행 데이터 S1 · S2 · A1 · A2 · C2_S · B (2026-12-11)

TurtleBot3 Waffle Pi가 복도를 달리며 UWB RF(Mode 6)를 0.3 s마다 계속 잰 주행 일곱 개의 기록이다.
좌표와 시계, 파일 형식은 브랜치 `data/b-c2-r13-20261211`의 `data/b_c2_r13_20261211/README.md`와 같다
(P01 원점, x = 복도 앞쪽, y = 왼쪽. `wall_ns = mono_ns + wall_minus_mono_ns`. Tag 시각은 `clock_fit.json`).

| 폴더 | 경로 | 판 | 결과 | RF 표 행 | Anchor 기록 |
|---|---|---|---|---|---|
| `S1_R18` | ㅁ 2 m × 0.8 m (x 2.3~4.3, y ±0.4) 한 바퀴 | R18 | 15/15 완주, 봉인 | 1522 | txn 0..1521 연속, ok 1519 |
| `S2_R18` | 가운데 ∞ (x 2.05~4.55) 한 바퀴 | R18 | 7/55에서 통제 정지 (2.38, −0.29) | 448 | txn 0..447 연속, ok 446 |
| `A1_R19B` | 직선 y +0.3, x 0→6.9 | R19B | 10/10 완주, 봉인 | 1075 | txn 0..1131 연속, ok 1045 |
| `A2_R19B` | 직선 y −0.3, x 0→6.9 | R19B | 6/10에서 통제 정지 (2.44, −0.29) | 545 | txn 0..547 중 1개 빠짐, ok 541 |
| `A2_R20` | 같은 계획 | R20 | 9/10에서 통제 정지 (x 5.3~5.5, y −0.3) | 965 | txn 0..967 연속, ok 963 |
| `C2S_R20` | 지그재그 축소 (x 1.8~4.8, y ±0.4) | R20 | 12/64에서 통제 정지 (4.63, −0.13) | 971 | txn 0..971 연속, ok 969 |
| `B_SEAM055_R20` | ㅁ x 1.5~5.1, y ±0.55 한 바퀴 (앵커 (3.3, 0) 중심) | R20 | 이동 20/20 완료, RF 닫는 단계에서 정지 | 표 없음 | 주행 세션이 아직 세지 않음 |

결과 숫자는 주행 세션의 보고 값이다. 이 폴더를 만들면서 다시 계산하지 않았다.

## 폴더 안

- `<주행>/F6_execute_E1/` — Pi에서 가져온 주행 폴더 그대로(아래 "올리지 않은 것" 제외).
  - `collection/rosbag/` — `/scan`, `/odom`, `/imu`, `/cmd_vel`, `/tf`, `/tf_static`
  - `collection/capture/lidar_estimate.jsonl` — 스캔마다의 LiDAR 맞춤
  - `collection/capture/rf_location_labels.json` — RF 한 건마다의 위치·시각 표
  - `collection/capture/rf_odom.jsonl`, `lidar_corrections.jsonl`, `runtime_diagnostics.jsonl`, `keyframes/`, `scans/`
  - `collection/capture/rf_stream/route_001/` — `uwb_times.csv`, `clock_fit.json`, `timesync.jsonl`, `tag_raw.rfb5`
- `<주행>/labpc/serial_*.bin` — 같은 주행의 Anchor 쪽 기록(lab PC). 읽는 도구는 `anchor.py`.
- `<주행>/alignment_reference.npz` — P01 기준 점구름.
- `plan_steps.json` — 주행별 계획 단계(회전 각도와 직선 길이). 원래 계획 파일에서 단계만 옮긴 것이다.

## 알아 둘 것

- R18은 LiDAR 맞춤에 6 m까지의 점만 쓴다. x 4 m 이후에서 x가 5~20 cm씩 튄다(S1의 x 4.1~4.3 구간).
  R19B와 R20은 8 m까지 쓴다(A1, C2_S).
- A1의 x 6 m 이후는 기준 점구름 밖이라 맞춤을 믿기 어렵다. 도착 자세를 끝 벽 거리로 다시 재면 약 (6.81, 0.355, 5.4°)였다.
- S2, A2 두 번, C2_S는 직선에서 방향 맞춤이 따라오지 못해 멈췄다. 원인은 조사 중이다.
- A2_R20에는 직선 재시도 기록(`runtime_diagnostics.jsonl`의 LINE_RETRY 행)이 있다.
- S2의 시계 맞춤 잔차 최대는 20.8 ms, C2_S는 20.5 ms로 다른 주행(1~2 ms)보다 크다.
- `B_SEAM055_R20`은 타일 틈을 피하도록 옮긴 B다. 모든 이동이 끝난 뒤 RF 기록을 닫는 단계에서 안전 정지(GRAPH_SNAPSHOT_STALE)가 나서
  `rf_location_labels.json`이 만들어지지 않았다. RF 원본(`tag_raw.rfb5`), 시계 맞춤(`clock_fit.json`), `lidar_estimate.jsonl`, rosbag은 있다.
  LiDAR 맞춤 실패(FIT_NONE)는 20개 구간 모두 0이었다(주행 세션 보고).

## 올리지 않은 것

- Anchor의 사설망 주소가 적힌 파일 103개는 뺐다. 목록과 sha256은 `WITHHELD.txt`에 있다
  (`plan.json`, `capture.json`, `route_request.json`, RF 세션 설정과 로그 등).
- 주행 폴더 밖의 것(패키지 사본, 드라이버 로그, 점검 주행, P01 복귀 주행)은 넣지 않았다.
