# R1 다중경로 RT 준비 조사

작성 2026-12-22. 읽기 전용 조사다. RT는 실행하지 않았고 스노우볼에서는 `ls`, `cat`, `sha256sum`, `tar` 읽기만 했다.

## 결론

1. **B와 Zigzag는 RT를 다시 돌릴 필요가 없다.** 합산 전 경로 텐서(지연, 출발·도래각, 3×3 편파 전달 행렬)가 이미 저장돼 있다. 태그각 γ는 수신 회전을 `rot_z(yaw + γ)`로 바꾸는 후처리다.
2. 저장된 경로에서 H를 다시 합성해 B·C2 패키지의 H와 비교했다. 자세 5개에서 상대 오차가 H_full 5e-16 이하, H_LoS 2e-13 이하였다.
3. **Loop만 새 RT가 필요하다.** 4,724자세, 서로 다른 위치 4,723개다. 자세 자료와 장면·코드·실행 환경은 모두 있다.
4. 기존 trace는 앵커 좌표가 다른 두 벌이다. 직접파 모델의 앵커와 맞는 것은 RT1(5.3586, 0.0156)이고 로컬에도 사본이 있다. 이쪽을 권한다.
5. 기존 trace에는 왼쪽 벽 반사가 두 번 더해진 결함이 있다. 새 Loop RT에도 나올 것으로 추정한다. 중복 제거 전후를 함께 보고해야 한다.

## 경로 약칭

| 약칭 | 경로 |
|---|---|
| PKG | `D:\SLAM_bot\artifacts\F6_RF_PACKAGE_MEASTRAJ_20261212` |
| MAN | `PKG\SOURCE_MANIFESTS` |
| ROT | `D:\SLAM_bot\PALO_validation\stage0\src\repo\research\awpl_rotation_info_20261221` |
| C6 | `D:\SLAM_bot\PALO_validation\stage0\src\repo_A\research\awpl_heading_rmse_vs_axes_20261221\c6_snapshot` |
| CAUSAL | `D:\SLAM_bot\research\pol_heading_causal_20261221` |
| RT1-로컬 | `CAUSAL\P4\server_trace` |
| SB-MEAS | `Snowball:/home/KMS/F6_MEASTRAJ_RT_20261212_NCSQxeKK` |
| SB-RT1 | `Snowball:/home/KMS/F6_ANCHOR_ROT_RT1_20261213_GDgQlRTt` |

Zigzag는 패키지에서 `C2`라는 이름이다 (`ROT\code\rt_drive.py:30`).

## 1. 장면

| 항목 | 상태 | 경로 | 근거 |
|---|---|---|---|
| 기하 | 있음 | `MAN\scene_f6\SCENE.json` | 벽 꼭짓점 41행·75행, 천장 2.7 m 25행. 수직 평면 패널로 단순화했다 (246행 이하) |
| 재질 | 있음, 잠정값 | 같은 파일 26행, 254행 이하 | 벽 plasterboard 12.5 mm, 바닥·천장·뒷벽 concrete 0.2 m, 커튼 εr 1.6, σ 0.01, 1 mm |
| 좌표계 | 있음 | 같은 파일 6행 이하 | x는 뒷벽부터의 거리, y는 복도 중심선 기준 왼쪽 +, z는 바닥 높이, yaw는 +x에서 왼쪽 + |
| 앵커 | 있음 | 같은 파일 198–202행 | (5.3564, 0, 1.8) m, 아래를 향함 |
| 태그 높이 | 있음 | 같은 파일 215–216행 | 0.232 m, 높이차 1.568 m. 장착 yaw 0 (226행) |
| 메시 ply | 있음 | `D:\SLAM_bot\F6_RT_INPUTS_FAFB12R5_20261207\scene_f6\` 외 두 폴더(`F6_EXPERIMENT_6_RUNS_RT_20261207`, `F6_EXPERIMENT_C2_D_RT_20261210`) | manifest의 sha256과 24/24 일치. PKG 안에는 `SCENE.json`만 있다 |
| 서버 메시 | 있음 | `SB-MEAS/E1_PRIORITY1/scene_f6/` | ply 24개와 `SCENE.json`의 sha256이 `MAN\INPUT_SHA256SUMS`와 일치 |
| 장면 xml | 없음 (불필요) | `CAUSAL\P3\code\ref\run_f6_rt.py:17-39` | 빈 장면에 ply를 코드로 추가한다 |

세 로컬 폴더의 `SCENE.json`은 해시가 PKG 것과 다르다. `F6_RT_INPUTS_FAFB12R5_20261207`판을 항목별로 비교하니 지도, 재질, 메시, 앵커는 같고 자세 개수·해시·태그 설명 같은 기록 항목만 달랐다.

## 2. RT 설정

| 항목 | 상태 | 값 | 근거 |
|---|---|---|---|
| 버전 | 있음 | sionna-rt 2.0.1, mitsuba 3.8.0, drjit 1.3.1, numpy 2.4.6 | `MAN\RT_RUN_MANIFEST.json`의 `versions` |
| 반사 차수 | 있음 | `max_depth` 3, 정반사와 투과 켬 | `MAN\M7_RT_CONFIG.json:3,9` |
| 회절·산란 | 있음 (꺼짐) | diffraction, edge_diffraction, diffuse 모두 false | 같은 파일 10–12행 |
| 샘플 수 | 있음 | 100,000, seed 20260924 | 같은 파일 4행 |
| 주파수 | 있음 | 6.2504 GHz부터 1.95 MHz 간격 257개 | `PKG\MANIFEST.json` |
| 추적 주파수 | 있음 | 기본 17개, 경로가 바뀌는 곳을 이분해 추가. RT1 평균 23.5개. 나머지는 J·f의 3차 스플라인 보간 | `MAN\M7_RT_CONFIG.json`, `CAUSAL\P3\code\ref\pattern_apply.py:99-134` |
| 안테나 | 있음 | 추적은 이상 등방 V/H 포트. FFD는 추적 뒤에 곱한다 | `run_f6_rt.py:36-38`, `pattern_apply.py:27-32, 64-86` |
| FFD bank | 있음 | `D:\SLAM_bot\artifacts\AWPL_STATION_SWEEP_EQ5_20261209_git\LP_plus45_bank.npz`, `LP_minus45_bank.npz` | 이 파일로 합성한 H가 PKG와 일치 (3절) |
| 합산 전 접근 지점 | 있음 | `result.a`, `tau`, `theta_t/phi_t/theta_r/phi_r`, `interactions`, `objects` | `run_f6_rt.py:50-60`, 적응형은 `run_tb3_g8_pilot.py:36-48` |

## 3. RT 실행 코드와 경로별 저장

| 항목 | 상태 | 경로 | 근거 |
|---|---|---|---|
| 실행 코드 | 있음 | `CAUSAL\P3\code\ref\run_f6_rt.py` | sha256 9e77a399…, `RT_RUN_MANIFEST.json`과 일치 |
| 실행 스크립트 | 있음 | `D:\SLAM_bot\artifacts\F6_MEASTRAJ_RT_EXEC_20261212\run_meastraj_case.sh`, `SB-MEAS/E1_PRIORITY1/snowball_f6_run.sh` | |
| 의존 코드 (서버) | 있음 | `/home/KMS/DRIVE_SIM_ROUTES_20261007_01a11669/source`, `/home/KMS/BLOCK_C_M7_N1_N6_20261124_U37mIR8l/code` | 기준 코드 4개의 sha256이 manifest와 일치 |
| 의존 코드 (로컬) | 일부 | `D:\SLAM_bot\artifacts\DRIVE_SIM_A23_EXECUTION_20261010_01a12411\checkout`, `…\G1_RT_TB3_PRODUCTION_20261114T101708Z_6ZEqNa\execution_code` | `rf_b_trace`, `run_tb3_g1_pilot`는 줄바꿈을 맞추면 일치, `tb3_paths_near`는 일치. `run_tb3_g8_pilot`는 로컬판이 다르다 |
| 경로별 저장 지원 | **있음** | `run_f6_rt.py:68-71, 243` | `np.savez_compressed`로 위치마다 저장 |
| MEASTRAJ trace (B 2,700, C2 1,407) | **있음, 서버만** | `SB-MEAS/E1_PRIORITY1/results/trace/position_*.npz` | 4,107개. 표본 5개의 sha256이 manifest와 일치 |
| RT1 trace (B 2,699, C2 1,406 외 6개 주행) | **있음, 로컬과 서버** | `RT1-로컬\rt1\trace\position_*.npz`, `SB-RT1/rt1/trace` | 위치 9,483개, 약 1.3 GB. 로컬과 서버의 `RUN_MANIFEST.json` 해시 일치 |

`CAUSAL\P4\RESULTS_KO.md:22` 표와 `audit\P4_AUDIT.md:35`는 MEASTRAJ B·C2에 trace가 없다고 적었다. 서버에는 있으므로 이 기록은 고쳐야 한다.

### 저장된 필드 (`position_000.npz`, 경로 34개)

| 필드 | 모양 | 뜻 |
|---|---|---|
| `jones` | (21, 34, 3, 3) 복소수 | 주파수 노드별 세계좌표 편파 전달 행렬. 복소 이득을 포함한다 |
| `tau` | (34,) | 지연 (s) |
| `ang` | (4, 34) | theta_t, phi_t, theta_r, phi_r |
| `present` | (21, 34) | 노드별 경로 존재 여부 |
| `node_freq_hz`, `node_bins` | (21,) | 추적한 주파수 |
| `interactions`, `objects` | (34, 3) | 반사·투과 순서와 물체 |

MEASTRAJ의 4,107개 중 283개는 257개 주파수를 따로 추적한 다른 형식(`bin_path_offsets`)이라 `run_f6_rt.py:75-112`의 `synthesize_exact`로 읽는다. RT1에는 이 형식이 없다 (`exact_count` 0).

### 태그 회전 후처리: 가능

이상 V/H 포트로 구한 `a_iso`를 `J = B_r a_iso B_tᵀ`로 바꿔 저장하고, 나중에 `F_rxᵀ J F_tx`로 임의의 패턴을 결합한다 (`pattern_apply.py:1-8`). γ를 바꾸면 `F_rx`만 다시 계산한다. J, tau, 각도는 그대로다. 태그가 안테나 중심을 축으로 돈다는 가정이 필요하다.

직접 확인한 값이다. 서버 MEASTRAJ trace를 메모리로 읽고 로컬 FFD bank로 합성했다.

| 위치 | 자세 | 경로 수 | 중복 | H_full 상대 오차 | s_full / s_LoS, γ=0° | γ=+45° | γ=−22.5° |
|---|---|---:|---:|---:|---|---|---|
| 0 | B 0 | 34 | 0 | 2.9e-16 | 0.979 / 0.975 | 0.074 / −0.122 | 0.764 / 0.802 |
| 500 | B 500 | 43 | 3 | 4.8e-16 | 0.931 / 0.937 | 0.134 / 0.128 | 0.732 / 0.739 |
| 1500 | B 1500 | 40 | 0 | 2.6e-16 | 0.878 / 0.877 | −0.273 / −0.279 | 0.872 / 0.875 |
| 2700 | C2 0 | 34 | 0 | 3.0e-16 | 0.989 / 0.991 | 0.124 / −0.051 | 0.691 / 0.738 |
| 3500 | C2 800 | 51 | 4 | 3.0e-16 | 0.211 / 0.211 | −0.967 / −0.968 | 0.800 / 0.804 |

위치 2699는 `bin_path_offsets` 형식이라 이 확인에서 제외했다. γ≠0 값은 비교할 기존 RT 출력이 없다. 5개 표본이므로 다중경로 영향의 결론으로 쓰지 않는다.

### 두 trace의 차이

| | MEASTRAJ | RT1 |
|---|---|---|
| 앵커 (m) | (5.3564, 0) | (5.3586, 0.0156) |
| 직접파 모델 앵커 (3.310906, 0.009886)과의 일치 | 약 16 mm 어긋남 | 일치 |
| 분석 구간의 자세 | B 2,535/2,535, Zigzag 1,215/1,215 | B 2,534/2,535, Zigzag 1,215/1,215 |
| 빠진 자세 | 없음 | B의 마지막 자세 (t = 787.415 s) |

좌표 근거: 3.310906 + 2.047694 = 5.3586, 0.009886 + 0.005714 = 0.0156. `MAN\POSE_MANIFEST.json:42,47`도 RT 앵커와 분석 앵커를 따로 적는다. RT1 앵커는 `SB-RT1/trace_anchor_rot_rt1.py:24`에 있다.

### 알려진 결함

`CAUSAL\P4\RESULTS_KO.md:39-57`: 왼쪽 벽 두 패널(`left_00`, `left_06`)의 1회 반사가 거의 같은 경로 두 개로 나와 진폭이 두 배로 들어간다. RT1 궤적 9,482위치 중 1,996곳이다. 다중경로 왜곡 RMS는 제거 전 0.0442, 제거 후 0.0326이다. 원인은 미확인이다. 제거 규칙은 "같은 면 순서, 지연 차 1 ps 이내"이고 코드는 `CAUSAL\P4\code\paths_core.py:34-38`에 있다.

## 4. 궤적 입력

| 항목 | 상태 | 경로 |
|---|---|---|
| B·Zigzag 자세 | 있음 | `PKG\B\POSES.csv`, `PKG\C2\POSES.csv`, 시각은 같은 폴더 `RF_MEASUREMENTS.csv`의 `t_mono_s` |
| RT 입력 원본 (`F6_R5_RT_POSES_CANDIDATE.csv`) | 있음, 서버 | `SB-MEAS/E1_PRIORITY1/` |
| RT1 자세 | 있음 | `RT1-로컬\DYNAMIC_8RUNS_POSES.csv` |
| Loop 자세 | 있음 | `ROT\results\meas_drive_epochs.csv.gz`, 원자료 `C6\inputs\Loop.npz` |
| Loop RT·trace | 없음 | RT1의 8개 주행 중 Loop와 같은 위치(0.1 mm 이내)는 4,724개 중 2개뿐 |

**좌표 변환.** `x_scene = x + 2.0476936631970295`, `y_scene = y + 0.00571432716697462`, 회전 없음. 정의는 `ROT\code\common.py:16`, 사용은 `rt_drive.py:28,76`이다. 반올림한 값 (2.0477, 0.0057)이 `MAN\POSE_MANIFEST.json:33`에 있다.

**자세 비교 (실제 계산).** 시각은 `t = t_mono_s − 구간 시작`으로 맞췄다. 구간은 `rt_drive.py:29`의 `WIN`이다.

| 경로 | RT 전체 | 구간 안 | CSV | 1 ms 이내 일치 | 최대 시각 차 | 최대 yaw 차 |
|---|---:|---:|---:|---:|---:|---:|
| B | 2,700 | 2,540 | 2,535 | 2,535 | 0.50 ms | 0.0003° |
| Zigzag | 1,407 | 1,215 | 1,215 | 1,215 | 0.50 ms | 0.0003° |

위치 차이는 x 최대 5 µm, y 최대 0.5 µm로 CSV 표기 자릿수 안이다. 같은 자세라고 볼 수 있다. B는 RT 쪽에 CSV에 없는 자세가 5개 더 있고, 빠진 이유는 확인하지 않았다.

### Loop에 필요한 것

1. 자세 CSV. 위 변환으로 만들고 `z_m = 0.232`를 넣는다. 장면 좌표 범위는 x 3.306–7.379 m, y −0.427–0.434 m로 코드의 허용 범위(|y| < 0.89) 안이다.
2. RT1의 마지막 B 자세 1개를 같은 실행에 추가. 새로 추적할 위치는 모두 4,724개다.
3. 앵커는 (5.3586, 0.0156, 1.8)로 둔다.
4. Loop의 변환 상수가 B·C2와 같다는 것은 **추정**이다. 세 경로가 같은 구동 좌표계 앵커(`C6\coefficients.json:11`)를 쓰는 데 근거한다. Loop만의 변환 기록은 찾지 못했다.

`Loop.npz`의 `Tr`을 CSV 시각으로 보간하면 위치 0.29 mm, yaw 0.023° 이내로 CSV와 같다. 구간 안의 `X` 행은 4,728개로 CSV보다 4개 많다.

## 5. 예상 시간

GPU는 쓰지 않았다. 컨테이너마다 CPU 1개다. 서버는 논리 128코어다.

| 실행 | 위치 | 작업자 | 벽시계 | 위치당 작업 시간 | 근거 |
|---|---:|---:|---:|---:|---|
| MEASTRAJ | 4,107 | 48 | 2,590 s | 평균 22.3 s, 중앙값 12.6 s | `D:\SLAM_bot\artifacts\F6_MEASTRAJ_RT_EXEC_20261212\e1_attempt2.log`, `RT_RUN_MANIFEST.json`의 `reused_trace_elapsed_s` 91,689 s |
| RT1 | 9,483 | 80 | 2,069 s (본 실행 1,686 s) | 평균 13.6 s | `SB-RT1/rt1_launch.log`, `RT1-로컬\rt1\RUN_MANIFEST.json` |

MEASTRAJ가 더 긴 것은 257개 주파수를 따로 추적한 283위치(평균 152 s) 때문이다. 나머지는 평균 12.7 s다.

환산값은 모두 **추정**이다. 위치 수에 비례한다고 보았고 서버가 비슷하게 비어 있어야 한다.

| 규모 | RT1 속도 (작업자 80) | MEASTRAJ 속도 (작업자 48) |
|---|---:|---:|
| 8,474 자세 | 약 31분 | 약 89분 |
| **실제로 필요한 4,724 위치** | **약 20분** | **약 50분** |

RT1 열은 본 실행 속도(위치당 0.178 s)에 시험 단계 383 s를 더했다. 후처리는 표본에서 자세당 각도 3개에 0.04–0.06 s였다 (읽기 시간 제외).

## 6. 후처리 코드

| 단계 | 상태 | 경로 |
|---|---|---|
| TX0, Hann, 4배 영 채움 IFFT, 합성 진폭 30% 첫 샘플, s | 있음 | `ROT\code\rt_drive.py:36-40` (`fp_obs`). 가이드 3절과 같다 |
| 원래 기준 코드 `run_meastraj_filter.py` | 로컬에서 못 찾음 | `rt_drive.py`의 설명에 원격 브랜치 이름만 있다 |
| 경로별 채널과 중복 제거 | 있음 | `CAUSAL\P4\code\p4lib.py:62`, `paths_core.py:34-38` |
| 직접파만 / 모든 경로의 첫 경로 | 있음 | `rt_drive.py`의 `s_fp_LoS`, `s_fp_full` |
| 전체 전력으로 만든 s | 없음 | 포트별 전체 전력(dB)만 `RF_MEASUREMENTS.csv`의 `full_*_db`에 있다 |
| 실패 사유 기록 | 없음 | `fp_obs`에 실패 처리가 없다 |

**주의:** `p4lib.py:78-82`의 문턱은 합성 진폭이 아니라 최대치가 더 큰 포트 하나를 기준으로 한다. 가이드 규칙과 다르므로 P4의 s를 그대로 쓰면 안 된다. `fp_obs`를 쓴다.

## 7. 스노우볼 서버

`ssh Snowball`로 접속됐다. 설정은 `~/.ssh/config`에 이미 있었다.

| 항목 | 상태 | 근거 |
|---|---|---|
| 장면, 코드, trace | 있음 | 위 1절, 3절 |
| Docker 이미지 `rt-dual-engine:s2-deps-r2-20260928` | 있음 | 이미지 ID가 실행 스크립트의 18a2a931…과 일치 |
| 부하와 여유 | 조사 시점 load 약 4 / 128코어, `/home` 여유 484 GB | `uptime`, `df` |

## 필요한 변경

| 순서 | 할 일 | 규모 |
|---|---|---|
| 1 | B·Zigzag 후처리 스크립트: 로컬 RT1 trace를 읽고, 중복 제거 전후로 `rot_z(yaw + γ)`를 적용해 H를 합성한 뒤 `fp_obs`를 부른다. 기존 `pattern_apply.py`를 그대로 쓴다 | 새 스크립트 1개. RT 없음 |
| 2 | 같은 스크립트에 전체 전력 s와 실패 사유 열을 추가 | 몇 줄 |
| 3 | Loop 자세 CSV 생성 | 몇 줄 |
| 4 | `SB-RT1/trace_anchor_rot_rt1.py`를 새 폴더에 복사해 입력에 묶인 값만 교체: 입력 해시(16행), 주행별 개수(26–29행), 위치 수(73행), nadir 추가(78행), 관측 수(288행), 시험 단계의 위치 번호와 선행 확인(312–327행) | 솔버와 추적 부분은 그대로 |
| 5 | `snowball_anchor_rot_trace.sh`도 복사해 실행. 결과는 해시와 함께 로컬로 복사. 크기는 약 0.65 GB로 추정 | 사용자 승인 필요 |

솔버와 저장 형식은 바꿀 필요가 없다.

새 후처리의 합격 확인: γ=0에서 `SB-RT1/rt_cache`의 H와 일치할 것, 직접파 s가 Stage 1 직접파 모델의 `s(x, y, ψ+γ)`와 일치할 것.

## 미확인

- 왼쪽 벽 중복의 원인. Loop에서 생길 위치도 예측할 수 없다.
- Loop의 구동 좌표계가 B·C2와 같은 변환을 쓰는지에 대한 직접 기록.
- 재질과 천장 높이의 실측값. `SCENE.json`이 잠정값이라고 적는다. 로봇 몸체도 장면에 없다.
- 로컬 PC에서 sionna-rt를 실행할 수 있는지.
- γ≠0에서 후처리 값과 Sionna에 FFD를 직접 넣은 결과의 비교. 하지 않았다.
- 서버 MEASTRAJ trace 전체의 해시. 표본 5개만 확인했다. RT1은 이전 감사(`CAUSAL\audit\P4_AUDIT.md:5`)가 전부 일치라고 기록했다.
- 원격 브랜치에만 있는 `run_meastraj_filter.py`의 내용.
