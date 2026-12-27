# 12-22 02-CCW repeat 정지(ROUTE_ODOM_ENVELOPE:ARRIVAL) 원인 분석 — 감사 사이드 챗

입력: R49G_FIELD_20261222/tars/run_r02ccwb_full.tar.gz (17dc3648…), run_t02ccw_full.tar.gz (c01b8b63…),
run_r02cw_full.tar.gz (c0a8cc4d…), run_t02cw_full.tar.gz (d74063f0…). rf_odom.jsonl, route_progress.jsonl,
lidar_corrections.jsonl만 풀어 읽음(plan.json, capture.json은 풀지 않음).

## 기록에서 확인한 것
1. repeat는 보정된 heading −0.8°에서 출발(teach는 0.0°). 02-CW repeat(완주)는 0.0°에서 출발.
2. repeat의 모든 회전 끝에서 보정 heading이 teach보다 0.8~0.9° 작음(−121.0/−120.1, −0.8/0.0, +19.3/+20.1,
   −0.9/0.0, +59.3/+60.1). 같은 시점 raw(IMU) heading은 목표 값에 맞음(−120.1, −0.2, +20.0, −0.1, +59.3).
   teach에서는 반대로 보정 heading이 목표에 맞음.
3. 옆 방향 오차가 출발점에서 멀어질수록 직선으로 커짐: x 0.92 m −1.2 cm, 1.72 m −2.9, 2.53 m −4.1,
   3.46 m −4.7, 5.07 m −7.3 cm → 약 0.8° 기울기와 같음.
4. 그동안 LiDAR 보정은 전부 APPLIED였고 줄 기준 옆 오차(lateral_after)는 0.5 cm 이내 → 주행 제어는 자기 줄 위에
   있다고 보고 있었음.
5. step 11 끝에서 목표 대비 7.3 cm(한계 5 cm). step 13(60° 방향 짧은 직진)에서 heading이 59.3°→52.1°로 꺾였고
   도착 판정에서 위치 6.3 cm, heading 7.7° 차이로 정지. 판정 코드는 route_plan.execution_envelope(5 cm / 5°).
6. 정지 처리 정상(DISARMED, fault 0).

## 해석(추정)
출발 때의 heading 차이(허용 범위 안의 −0.8°)가 repeat 주행 내내 회전 목표와 직선 방향에 그대로 남고,
LiDAR 보정으로 없어지지 않는다. 옆 오차 = 출발점으로부터 거리 × sin(0.8°). 이 경로는 5.2 m까지 가므로 5 cm 한계를 넘는다.

## 확인하지 못한 것
- 코드에서 왜 repeat 회전이 raw heading 목표로 끝나는지, 줄 방향이 어느 틀에서 정해지는지(코드 경로 미확인).
- step 13에서 heading이 꺾인 직접 원인(줄 추종 보정으로 보이나 미확인).
- repeat 점검 1차 실패(Tag keeper KEEPER_FRAME_INTEGRITY_GAP)의 원인.
- 02-CW repeat가 통과한 것이 출발 heading 0.0° 덕분인지(1회뿐).
