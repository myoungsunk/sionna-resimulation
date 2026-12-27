# PALO Stage 2 레인 L 보고서: Loop RT 생성

2026-12-22. 기준은 [STAGE2_PLAN_KO.md](../../STAGE2_PLAN_KO.md)의 L0–L3을 바꾸지 않고 적용했다. FFD 적용, s 계산, EKF, 로봇·ROS 조작은 하지 않았다.

## 결과

| 레인 | RESULT | 핵심 수치 | 실행 위치 | 소요 | 종료코드 |
|---|---|---|---|---:|---:|
| L0 환경 동등성 | PASS | B 위치 5개. 경로 수 동일, 지연 차 0 s, 편파 전달 행렬 상대차 0. npz의 sha256까지 같음 | 서버, 작업자 5 | 40 s | 0 |
| L1 Loop 전 위치 | PASS | 4,723위치 완료, 실패 0 | 서버, 작업자 76 | 986 s | 0 |
| L2 ±0.5° 회전 위치 | PASS | 473자세 × 2 = 946위치 완료, 실패 0 | 서버, 작업자 16 | 934 s | 0 |
| L3 회수와 해시 | PASS | 4,723 + 946개 모두 서버·로컬 해시 일치, 불일치 0 | 로컬 | | 0 |

**실패 위치 목록: 없음** (L1 0개, L2 0개). 각 `RUN_MANIFEST.json`의 `missing_tasks`와 `failure_log`가 비어 있다.

RT 품질의 실측 검증은 이 레인에 없다. PASS는 RT1과 같은 조건으로 추적을 끝냈다는 뜻이다.

## 레인 P가 쓸 파일

| 내용 | 위치 |
|---|---|
| Loop trace | `trace/position_00000.npz` – `position_04722.npz` (660 MB) |
| Loop 자세 | [trace/LOOP_POSES.csv](trace/LOOP_POSES.csv), 4,724행 |
| 회전 위치 trace | `trace_rot/position_00000.npz` – `position_00945.npz` (132 MB) |
| 회전 대응표 | [trace_rot/ROT_POSES.csv](trace_rot/ROT_POSES.csv), 946행 |

- `LOOP_POSES.csv`에서 자세와 trace는 `position_idx` 또는 `trace_file`로 연결한다. 마지막 두 자세(4722, 4723)는 같은 위치를 쓴다.
- `x_map_m`, `y_map_m`은 RT1 장면 좌표, `x_drive_m`, `y_drive_m`은 직접파 모델의 구동 좌표다. `run`(경로명), `t_mono_s`, `yaw_rad` 등 앞쪽 열 이름은 RT1의 `DYNAMIC_8RUNS_POSES.csv`를 따랐다.
- `ROT_POSES.csv`의 `source_pose_idx`가 원래 자세, `delta_deg`가 방향이다. +는 위에서 볼 때 반시계 방향이다. 위치만 추적에 들어갔고, `yaw_rad`는 원래 yaw에 `delta_deg`를 더한 공동 회전 값이다. 원래 yaw가 필요하면 `source_pose_idx`로 찾는다.
- `trace`와 `trace_rot`는 같은 파일 이름을 쓰므로 폴더로 구분해야 한다.
- npz의 필드 이름, 자료형, 차원 수는 RT1 B와 전부 같다. 주파수를 하나씩 추적한 예외 형식(`bin_path_offsets`)은 없다.
- 앵커는 두 폴더 모두 (5.3586, 0.0156, 1.8) m, 태그 높이는 0.232 m다.

## 좌표 변환 확인

`x_scene = x + 2.0476936631970295`, `y_scene = y + 0.00571432716697462`, 회전 없음. 행 선택과 보간은 Stage 1 `t0b.py`와 같다. 수치는 [out/pose_check.json](out/pose_check.json)에 있다.

| 확인 | 결과 |
|---|---|
| B에 같은 변환을 적용해 RT1 입력과 대조 | 2,534자세, 위치 차 최대 1.8e-15 m, yaw 차 최대 1.0e-13° |
| Zigzag 대조 | 1,215자세, 위치 차 최대 1.8e-15 m, yaw 차 최대 1.3e-14° |
| Loop 자세 수 | 4,724자세, 서로 다른 위치 4,723개 |
| Loop와 저장된 CSV | 위치 3.7 µm, yaw 5e-5 rad 이내 (CSV 반올림 폭) |

B 자세 1개(t = 24634.808 s)는 RT1 입력에 원래 없어서 대조하지 못했다. R1 조사에서 이미 알려진 자세이며, 이번에 추적하지 않았다.

R1 조사는 Loop의 변환 상수가 B·Zigzag와 같다는 점을 추정으로 남겼다. 이번에 이를 뒷받침하는 근거를 찾았다. Loop 원자료 `Tr`에 이 상수를 더하면 좌표의 99.96%가 소수 다섯째 자리에서 끊어진다. 더하기 전에는 0%다. Loop 자세가 이 상수를 빼서 만들어졌다는 뜻으로 읽힌다. 변환을 적은 직접 기록은 여전히 찾지 못했다.

## L0 상세

위치는 RT1의 B 구간(0–2698)을 등간격으로 나눠 실행 전에 정했다. 원본은 [out/server_logs/l0/L0_COMPARE.json](out/server_logs/l0/L0_COMPARE.json)이다.

| RT1 위치 번호 | x, y (m) | 경로 수 기존/새 | 지연 차 | 행렬 상대차 | sha256 |
|---:|---|---|---:|---:|---|
| 0 | 2.041, 0.006 | 35 / 35 | 0 | 0 | 일치 |
| 675 | 5.632, 0.401 | 46 / 46 | 0 | 0 | 일치 |
| 1349 | 5.621, −0.391 | 48 / 48 | 0 | 0 | 일치 |
| 2024 | 4.480, 0.436 | 47 / 47 | 0 | 0 | 일치 |
| 2698 | 7.432, −0.192 | 47 / 47 | 0 | 0 | 일치 |

## L1, L2 상세

| 항목 | L1 | L2 |
|---|---:|---:|
| 위치 | 4,723 | 946 |
| 위치당 추적 주파수 평균 | 23.8 | 23.7 |
| 경로 수 최소/중앙/최대 | 31 / 43 / 54 | 31 / 43 / 54 |
| 직접파 거리 오차 최대 | 5.8e-7 m | 5.7e-7 m |
| 위치당 시간 평균 / 최대 | 15.0 s / 30.2 s | 15.2 s / 26.1 s |

L1과 L2는 동시에 돌렸다.

## FINDINGS

1. **벽 반사 중복이 Loop에도 있다.** 표본 대신 전 위치를 셌다. 규칙은 기존과 같다(같은 면 순서, 지연 차 1 ps 미만, 같은 주파수에 함께 존재). 고치지 않고 그대로 저장했다.

| 1회 반사 중복 | 중복된 위치 / 전체 | `left_00` 중복 / 반사 있는 위치 | 다른 패널 |
|---|---:|---:|---:|
| Loop (L1) | 1,425 / 4,723 (30.2%) | 1,425 / 1,494 (95%) | 0 |
| 회전 위치 (L2) | 283 / 946 (29.9%) | 283 / 298 (95%) | 0 |
| 비교: RT1 B, 같은 코드 | 916 / 2,699 (33.9%) | 916 / 964 (95%) | 0 |

2. **2회 이상 거친 경로에도 중복이 있다.** 이를 합치면 Loop 2,790위치(59.1%), 회전 위치 558곳(59.0%), RT1 B 1,849위치(68.5%)다. 기존 문서의 21%는 1회 벽 반사만 센 값이다. 중복 제거를 1회 반사에만 적용하면 나머지가 남는다. 채널에 주는 크기는 계산하지 않았다.

## 실행 환경

- 서버 Snowball, AMD EPYC 7543, 논리 128코어, CPU 실행. 시작 전 순간 CPU 유휴 99%, 여유 메모리 579 GB, `/home` 여유 470 GB여서 로컬로 옮기지 않았다.
- 서버 작업 폴더: `/home/KMS/PALO_STAGE2_LOOP_20261222_edcrw775`. 기존 폴더는 모두 읽기 전용으로 마운트했다.
- 이미지 `rt-dual-engine:s2-deps-r2-20260928` (sha256:18a2a931…). sionna-rt 2.0.1, mitsuba 3.8.0, drjit 1.3.1, numpy 2.4.6, Python 3.11.15.
- RT 설정은 RT1의 `solver_config`와 항목별로 같다. max_depth 3, 샘플 100,000, seed 20260924, 정반사와 투과 켬.
- 추적 코드는 RT1의 `trace_anchor_rot_rt1.py`를 수정 없이 불러 썼다. 새 코드는 입력 위치를 바꾸고 실패를 기록하는 부분뿐이다.
- `run_f6_rt.py`, `rf_b_trace.py`, `run_tb3_g1_pilot.py`, `run_tb3_g8_pilot.py`, `tb3_paths_near.py`, `SCENE.json`, `M7_RT_CONFIG.json`의 sha256이 기존 manifest와 같고, `pattern_apply.py`는 로컬 보관본과 같다.

### 명령

| 명령 | 종료코드 |
|---|---:|
| `stage0\venv\Scripts\python.exe -B code\make_poses.py` | 0 |
| 서버 `bash run_palo_loop.sh l0 5` | 0 |
| 서버 `bash run_palo_loop.sh l1 76` | 0 |
| 서버 `bash run_palo_loop.sh l2 16` | 0 |
| `stage0\venv\Scripts\python.exe -B code\check_l3.py trace_rot` | 0 |
| `stage0\venv\Scripts\python.exe -B code\check_l3.py trace` | 0 |

마지막 명령은 전송이 끝나기 전에 한 번 먼저 실행해 파일 개수 검사에서 종료코드 1로 멈췄다. 전송이 끝난 뒤 다시 실행한 결과가 위 값이다.

### sha256 목록

| 대상 | 파일 |
|---|---|
| 입력과 코드 | `trace/RUN_MANIFEST.json`, `trace_rot/RUN_MANIFEST.json`의 `input_code_sha256`, [out/server_extra_sha256.txt](out/server_extra_sha256.txt) |
| 출력 npz, 서버에서 계산 | `trace/SERVER_SHA256SUMS`, `trace_rot/SERVER_SHA256SUMS` |
| 출력 npz, 로컬에서 계산 | `trace/LOCAL_SHA256SUMS`, `trace_rot/LOCAL_SHA256SUMS` |
| 스크립트, 자세, manifest, 검사 결과 | [out/SHA256SUMS.txt](out/SHA256SUMS.txt) |

로그는 `out/server_logs/`, L3 검사 결과는 [out/l3_trace.json](out/l3_trace.json)과 [out/l3_trace_rot.json](out/l3_trace_rot.json)에 있다.

## UNCERTAINTY

- 중복의 원인과 채널에 주는 크기는 미확인이다.
- 장면의 재질과 천장 높이는 잠정값이고 로봇 본체가 없다. 이 trace를 현장 오차로 환산할 수 없다.
- RT1 본 실행 앞에 있던 직접파 전용 추적 비교(depth 0)는 반복하지 않았다. L0의 바이트 일치로 환경 동등성을 확인했다.

## DECISION_NEEDED

없음. 레인 P의 중복 제거가 2회 이상 반사까지 포함하는지는 합류 때 확인이 필요하다.
