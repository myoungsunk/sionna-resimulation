# 02-CCW repeat 정지 — 코드 원인 (12-22, 감사 사이드 챗)

## 제어 규칙 (R49g kit, vendor/candidate/runtime/sweep/waypoints2d_motion.py _line_loop L232-233)
delta = -atan(k_lateral * 옆오차), ±max_lateral_angle_deg로 제한; w = k_heading * (줄방향 + delta - 현재방향)
이 주행의 값(run_r02ccwb capture.json config.motion): k_lateral 4.0, k_heading 2.0, max_lateral_angle_deg 12, w_max 0.1.
줄이 끝나면 방향을 줄 방향으로 되돌리는 동작 없이 정지 → route_collect._command_step이 execution_envelope(ARRIVAL, 5 cm / 5도) 검사.

## 숫자 대조
옆오차 +3.0 cm → delta = -atan(4.0*0.030) = -6.8도 → 방향 목표 59.8 - 6.8 = 53.0도. 기록된 도착 방향 52.9도. 일치.
도착 방향 오차가 5도를 넘는 조건: 줄 끝 옆오차 > tan(5도)/4 = 2.2 cm.
02-CW repeat 짧은 구간 끝 옆오차 1.2, 0.9 cm → 2.7, 2.1도 (통과). 같은 현상의 약한 형태.

## 결론
옆오차를 줄이려고 방향을 트는 규칙은 긴 줄에서는 끝나기 전에 방향이 돌아오지만, 0.196 m 줄에서는 틀어진 채 끝난다.
repeat에서는 LiDAR 보정(스캔당 최대 5 mm, gain 0.35)이 회전 직후 옆오차 2-4 cm를 한꺼번에 알려 주므로 이 조건에 들어간다.
teach는 같은 구간에서 옆오차가 0.4 cm 이내라 조용했다.

## 모르는 것
회전 직후 옆오차 2-4 cm의 출처(회전 중 실제 밀림 / teach 키프레임 자세 / 라이다 장착 위치 값 0.087 대 0.064).
