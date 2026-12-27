# R49i 감사 (감사 사이드 챗 c5d8, 2026-12-24) — ACCEPT

대상: candidate_fafb13_fusion_c7_07_r49i (SHA256SUMS 8cb12d44ea149cd0f22cab9dbd22811e9ee1b5d8fabd93e51a9b4ce6455834df),
작업 폴더 R49I_GC_BEFORE_ARM_WORK_20261224 (305fafc39875459e…). 기준 R49h f22a51a7…. PC만 사용.

## 직접 확인한 것
- 해시: 후보, kit, 작업 폴더, R49h 모두 불일치 0.
- R49h 대비 차이: offset_cal/post_arm_imports.py(import gc + preload() 끝 5줄), sources.json, SHA256SUMS 2개, 새 시험 1개. 그 밖에 없음.
- 내용: preload() 끝에서 gc.collect() 1회와 시간 기록(gc_collect_s), gc.set_threshold로 2세대 수집만 끔. live.py L898-900에서 무장 전, read_only 반환 뒤에 호출.
- 새 시험: R49i 통과, R49h 실패(각자 자기 kit를 읽었음을 MODULE 경로로 확인).
- 관련 시험 7묶음 rc 0 (41/28/142/110/34/29/18), Anchor 12/12.
- 재생(12-22 주행 8개, 100줄): R49i 결과가 R49h와 바이트 동일, 12-22 감사 때 R49h 결과와도 동일 → 조향 변화 없음.
- Pi 준비 경로: prepare_staged_current rc 0, validate17 17관문 모두 0. post-arm import PASS.
- 가상 612 s 주행(R49i): 2세대 수집은 첫 움직임 직전 1회(16.3 ms)뿐, 주행 중 0회. 주행 중 가장 긴 수집 6.8 ms(0세대). RSS 93 MB.
- __pycache__ 없음.

## 직접 재현하지 못한 것
- 가상 주행의 R49h 대조: 제 재실행에서는 28 s에 LIDAR_FIT_LOST로 일찍 끝나 2세대 수집이 나오기 전이었음. "R49h는 주행 중 1회"는 수정 세션 결과(results/gc49i.txt)에 의존.
- 12-24 재생(1건), 반복 관문, 34개 회귀 관문은 돌리지 않음(수정 세션도 회귀 관문은 미실행).

## 한계
- 원인(2세대 GC)은 유력한 추정. Pi의 실제 수집 시간은 설치 뒤 첫 실행의 post_arm_preload.json gc_collect_s로 확인(약 0.1 s면 맞음).
- 다른 원인의 멈춤이 남을 수 있음. 주행 중 순환 쓰레기는 프로세스 끝까지 남음.
- 설치하면 app 해시가 바뀌어 기존 teach는 repeat에 쓸 수 없음.
