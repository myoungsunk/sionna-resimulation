# R49h 감사 (감사 사이드 챗 c5d8, 2026-12-22) — ACCEPT

대상: candidate_fafb13_fusion_c7_07_r49h (SHA256SUMS f22a51a7ac692454630e231d477f8dcee0a57892bffc1b1bd3af78fdd669234f),
작업 폴더 R49H_LINE_END_TAPER_WORK_20261222 (77fc2beda03a516c…). 기준 R49g f7e1a26e…. PC만 사용.

## 직접 확인한 것
- 해시: 후보, kit, 작업 폴더, R49g 모두 SHA256SUMS -c 불일치 0.
- R49g 대비 차이: waypoints2d_motion.py(lateral_taper 추가, _line_loop 한 줄), 같은 조향식 사본 3개(r42_control, r44_pose, steering_shadow),
  해시 pin(calibrate.py, ADDON_MANIFEST.json, sources.json, SHA256SUMS 2개), 시험 2개. 그 밖의 파일 차이 없음. 안전 값·검사 기준 변경 없음.
- 수정 내용: 보정각 × max(0, min(1, k_v*남은거리/v_max)). 감속 구간(0.03: 2.5 cm, 0.06: 5 cm, 0.10: 8.3 cm, 0.20: 16.7 cm)에서만 작동.
- 재생(replay_audit.py = 수정 세션 replay49h.py에 r04b, bl006, t03010 추가; 12-22 주행 8개, 100줄):
  - R49g 코드가 기록 명령을 3.6e-15 이내로 재현(t03010 L022 정지 줄은 행 수가 달라 비교 제외 대상).
  - R49h: 감속 전 명령은 모든 줄에서 기록과 같음, 최대 |w| 0.1.
  - r02ccwb L013: 끝 방향 -7.02 -> -0.88도, 옆 +2.89 -> +3.23 cm.
  - bl006 L013(오늘 B 루프 정지, 수정 세션 재생에 없던 건): +6.04 -> +1.06도, 옆 -2.34 -> -2.54 cm.
  - 전체: R49h 끝 방향 최대 1.06도, 옆 오차 증가 최대 0.34 cm, 앞뒤 변화 최대 0.05 cm.
- 새 시험 test_c7_07_r49h: R49h 4/4 통과, R49g에서 실패 2·오류 1(음성 대조).
- 관련 시험 7묶음 rc 0, Anchor 수집 가상 시험 12/12.
- Pi 준비 경로: prepare_staged_current rc 0, validate17 17관문 모두 0.
- post-arm import: PASS(수정 세션이 만든 prep_r49h 템플릿 사용).
- __pycache__ 없음.

## 직접 돌리지 않은 것 (수정 세션 보고에 의존)
- 병렬 회귀 67관문, 가상 반복 관문(config5 15/16, prepare_repeat_path rc 1 — R49g와 같은 기존 실패).
- rf_failure_route의 LIDAR_CORRECTION_LOCKOUT: 부하에서 R49g도 같은 사유로 실패한다는 보고. 부하에 의한 것으로 보이나 증명은 아님.
- 어긋남 크기별 계산(sweep49h).

## 한계
- 재생은 줄마다 따로, LiDAR 보정은 기록과 같다고 가정. 실차 확인 없음.
- 회전 뒤 옆 어긋남(02-CCW 2-4 cm, B 루프 모서리 19 cm)의 원인은 고치지 않음. 위치 5 cm를 넘으면 R49h도 멈춤.
- 03-010 타일 홈 정지는 별개.
- 설치하면 app 해시가 바뀌어 기존 teach는 repeat에 쓸 수 없음(다시 teach 필요).
