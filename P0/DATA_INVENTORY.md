# P0 데이터 목록과 규약 (2026-12-21)

경로는 `D:\SLAM_bot` 기준이다. "확인"은 이번에 파일을 직접 열어 본 것이고, 열지 못한 것은 "미확인"으로 적었다. 신규 RT는 실행하지 않았다.

## 0. 먼저 볼 것

1. **정지 899 pose는 L3·L4·L5·L6가 모두 로컬에 있다.** 한 표로 묶어 `P0/runs/pose_levels/pose_levels_899.csv`에 두었다.
2. **L3와 L4는 사실상 같은 값이다**(899 pose 최대 차이 6.8e-7). RT LoS가 같은 FFD를 쓰므로 L3→L4 단계의 오차는 0이다. 오차 사슬에서 볼 단계는 L4→L5, L5→L6이다.
3. 3zone·static_899 자료의 열 `q`는 이름과 달리 FFD 직접 계산이 아니라 **RT `H_LoS`에서 뽑은 L4**다(차이 1.6e-16).
4. **첫 경로 검출기가 두 가지다.** `rt_cache`의 값은 30% leading edge가 아니다. 섞어 쓰면 L5에서 RMS 0.150만큼 다르다(§1.4).
5. 정지 스윕은 모두 중앙선(|y − 앵커 y| ≤ 2.4 cm) 위라 **φ가 0° 또는 180° 근처뿐이다.** 그 밖의 φ는 주행 자료에만 있다.
6. 기존 EKF·FG 기록값은 F6 실측 복도가 아니라 **BLOCK_C 시뮬레이션 복도**(높이차 2.20 m)의 값이다.

## 1. 규약

### 1.1 좌표와 각도

| 항목 | 규약 | 근거 |
|---|---|---|
| 지도 좌표 | x = 복도 방향, y = 가로, z = 위. 단위 m | `F6_RF_PACKAGE_20261210`, `meas_ffd_forward.py` |
| ψ (`psi_deg`, `yaw_deg`) | 태그(로봇) 차체 yaw. 지도 +x가 0°, 반시계가 +. 값은 명목각이 아니라 실제 heading | station README, `meas_ffd_forward._channel_tx0`의 회전행렬 |
| φ | 앵커→태그 방위각 atan2(y−y_a, x−x_a). +x가 0° | **P0에서 정한 정의**(원자료에 φ 열 없음) |
| r | 앵커와 태그의 수평거리 | **P0에서 정한 정의** |
| 앵커 (실측 분석·EKF) | (5.3586, 0.0156, 1.8) | `V4_ANCHOR`, `sweep.py`의 XA, YA |
| 앵커 (RT 장면) | (5.3564, 0, 1.8) | `RT_ANCHOR`, RT `SCENE.json` 검사 통과 |
| 태그 높이, h | 0.232 m, h = 1.568 m | `meas_ffd_forward.py` |
| `dx_m` | x_m − 5.3586. 앵커 바로 아래 station(p012/P001)이 0. 부호 있음 | 899행 확인 |
| 주행 좌표 → 지도 좌표 | x_map = x + 2.04769, y_map = y + 0.00571, 회전 0 | `REAR0`, `LAT0` |
| 앵커 회전 | diag(1, −1, −1) (아래를 봄, local x = 지도 +x) | `TX_ROTATION`, `SCENE.json` |

앵커 xy가 두 가지라 2.2 mm, 15.6 mm 차이가 난다. 앵커 바로 아래(r이 작은 곳)에서는 φ가 이 선택에 민감하다. RT 값(L3~L5)을 쓸 때는 RT 앵커, 실측 pose의 r·φ에는 실측 앵커를 쓴 것이 기존 코드의 방식이다. 단, `eval_ffd_los_q()`는 실측 앵커, 899 검증은 RT 앵커를 쓴다. 이 문서의 r·φ 범위는 실측 앵커 기준이다.

### 1.2 관측 s

- s = (Q_A − Q_B)/(Q_A + Q_B). Q는 선형 전력(mW). **A가 세면 +.**
- D = 10·log10(Q_A/Q_B) dB이면 s = tanh(D·ln10/20).
- 실측(L6)은 거래(txn)마다 s를 하나씩 만든다. POLL은 빼고, 한 거래에 probe가 두 번 있는 포트는 평균한다. **이 평균 방식이 정지와 주행에서 다르다**(P6 중 확인, 처음 적은 "둘 다 mW 평균"은 틀렸다).
  - 정지 `s_meas`: 포트별 `fp_dbm`을 **dB 그대로 평균**한 뒤 s를 만들고, `txn_ok = 1`인 거래의 s를 pose 안에서 평균한다. 이 식으로 899 pose의 `s_meas`와 `epoch_sd`가 모두 재현된다(최대 차이 5e-16).
  - 주행 `s`: 포트별 `fp_dbm`을 **mW로 바꿔 평균**한 뒤 s를 만든다(`export_short_routes.py`의 `rf_table`).
  - 정지 자료를 두 방식으로 계산한 차이는 거래 단위 RMS 0.033(최대 0.68), pose 평균 RMS 0.013(최대 0.11)다. 대부분 작지만 정지와 주행을 직접 비교할 때는 한 방식으로 맞춰야 한다.
- **pose 단위 `meas_A_dbm`, `meas_B_dbm`으로 s를 다시 계산하면 안 된다.** 위 식은 거래 단위에서만 성립한다. 이 두 열로 계산하면 899행 중 99행에서 `s_meas`와 부호가 다르고 차이는 RMS 0.240이다. 정지 자료의 L6은 항상 `s_meas` 열을 쓴다.
- 이상 모델 열 `Ideal`은 cos 2ψ다.
- `phase2_short_cache`의 `s`와 `D_db`도 같은 정의다.

### 1.3 시뮬레이션의 포트 대응 (`TX0_swapped`)

- H 축은 `[pose, 주파수, RX, TX]`, RX·TX 순서는 `LP_plus45`, `LP_minus45`다. 주파수는 6.2504 GHz부터 1.95 MHz 간격 257개다.
- TX는 0번을 쓰고, **A = RX 1(−45), B = RX 0(+45)**로 뒤바꿔 쓴다. 즉 s_sim = −fp_full_tx0(899행에서 차이 0).
- 이 뒤바꿈은 물리적으로 확인된 배선이 아니라 **26 sweep 실측 전체를 보고 고른 대응**이다(3zone README에 명시). 실측과 RT를 비교할 때 Test도 이 선택에 쓰였다.

### 1.4 첫 경로 검출기 두 종류

| 이름 | 방식 | 쓰는 자료 |
|---|---|---|
| 30% LE (P4 규격) | Hann, 4배 zero-padding IFFT(1028점), 세기 최대 포트에서 봉우리의 30%를 처음 넘는 탭을 두 포트에 공통 적용 | `s_sim`, `q`, `meas_ffd_forward`, 3zone |
| 직선 지연 고정 | Hann, 2048점, 직선경로 지연 +0/1/2 ns 탭 | `rt_cache/*/FEATURES.csv`, `STATIC_FAR_FIT_INPUTS.csv`의 `s_rt_*`(같은 캐시, 경로는 기록 기준) |

같은 899 pose에서 두 방식의 차이(RMS): L4 0.070, L5 0.150(상관 0.975).

## 2. 데이터셋 목록

### 2.1 정지 station sweep (R5 = FAFB12R5, 26 sweep)

| 경로 | 형식·행 | 주요 열/키 | 단계 |
|---|---|---|---|
| `artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/data/station_sweep_points.csv` | CSV 899 | station, rf_dir, dx_m, x_m, y_m, psi_deg, nominal_deg, yaw_source(LIDAR 865, ANCHOR 25, ODOM 9행), meas_A/B_dbm, probe 수, s_meas, s_sim | L6, L5 |
| 같은 폴더 `station_fits.csv` | CSV 52 (26×meas/sim) | free_*, g, rho_±, a_±, rho_at_bound, eq5_*, exact_* | L5, L6 적합 |
| 같은 폴더 `subsample_station.csv` / `subsample_summary.csv` | CSV 832 / 96 | heading 부분표본 결과 | L6 |
| `code/station_sweep_eq5.py` | 스크립트 | 입력은 아래 PAPER1 ZIP | L5, L6 적합을 만드는 코드 |
| `C:\Users\Myoungsun Kim\Downloads\PAPER1_AWPL_STATION_ANALYSIS_20261207.zip` | ZIP 77개 | `derived/rt_meas_matched_fp.csv` 899행: `fp_full_tx0`, `fp_LoS_tx0`, meas_*; `meas_pose_statistics.csv` 896행(s_sd, r1) | L4, L5, L6 |
| `deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip` | ZIP 122개 | `02_simulation/results/H_LoS.npy`, `H_full.npy` (1106,257,2,2) complex128, `POWER.csv` 1106행, 경로 trace; `01_measurement/rf_probes_r5.csv`, `yaw_points.csv` | L4, L5 원시, L6 원시 |
| `deliverables/AWPL_Station_Sweep_2_FFD_20261209.zip` | FFD 41 주파수×2 포트 | 6.000~7.000 GHz, 25 MHz | L3 입력 |
| `deliverables/AWPL_01_FFD_PLUS45_20261210.zip`, `AWPL_02_FFD_MINUS45_20261210.zip` | NPY | frequency, theta, phi, field (41 주파수) | L3 입력 |
| `artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/LP_plus45_bank.npz`, `LP_minus45_bank.npz` | NPZ | 257 주파수 뱅크 | L3 입력(권장, §4) |
| `deliverables/AWPL_3ZONE_GITHUB_20261210/payload/` | CSV·스크립트 | `forward_replay_inputs/poses.csv` 899행(physical_block, q, epoch_n, epoch_sd. **이 파일의 `split`은 예전 분할 108/179/612이므로 쓰지 않는다**), `results/predictions.csv` 899행(**5/7/14 분할은 이 파일의 `split`**) | L4, L6, 분할 |
| `meas_ffd_ekf_results/phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/` | CSV 114,044 / 2,070 | `rf_probes_r5.csv`(probe별 fp_dbm, rx_dbm, std_noise, fp_index, cir_pwr, 거리), `yaw_points.csv`. 행 수는 줄 수 − 1 | L6 원시 |
| `artifacts/F6_FAR_CUTOFF_AND_STATIC899_20261213/` | CSV·MD | `STATIC_FAR_FIT_INPUTS.csv` 369, `STATIC_FAR_HARMONICS.csv` 44, `A2_R20_FAR_RESIDUALS_CORRECTED.csv` 375, `REPLAY_*` | L4~L6(직선 지연 고정 검출), EKF 재생 |

정지 pose당 거래 수는 중앙값 30(15~30), pose 안 s 표준편차는 중앙값 0.090이다. 동결 EKF의 Rs = 0.0081(σ = 0.09)과 크기가 같다.

### 2.2 RT와 특징 캐시

| 경로 | 행·크기 | 단계 |
|---|---|---|
| `artifacts/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212/B`, `C2` | pose 2700 / 1407, `H_LoS`·`H_full`·`CIR_*`(무창 IFFT), `POSES.csv`, `RF_MEASUREMENTS.csv`. 실측 주행 pose와 짝 | L4, L5 원시 |
| `artifacts/F6_RF_PACKAGE_MEASTRAJ_20261212/` | 위의 원 패키지. B `H_LoS.npy` 해시 동일 | 중복 |
| `artifacts/F6_RF_PACKAGE_20261210/` | 계획 경로 B 645, C2 942, C 756, D 894, 중앙선 1106 pose. A1·A2는 TEACH/REPEAT 하위 폴더(pose 범위 미집계) | L4, L5 원시 |
| `meas_ffd_ekf_results/sim_anchor_rot_feasibility/rt_cache/static_899` | POSES 899, FEATURES 5394 (앵커 회전 α 0/45/90° × 깊이 0=LoS, 3=Full). **α = 0만 기존 앵커 자세** | L4, L5 특징 |
| 같은 폴더 `dynamic_*` 8개 | pose 445~2699개(§3.2), FEATURES에 s_ideal, D_db, fp/rx dBm, delta_MP_db | L4, L5 특징 |
| 같은 폴더 `nadir_36` | 36 pose | L4, L5 특징 |

`rt_cache`에는 원시 H가 로컬에 없다. 매니페스트에는 서버 작업 경로가 적혀 있으나 서버 보관 여부는 미확인이다.

### 2.3 주행 실측 입력

| 경로 | 내용 |
|---|---|
| `meas_ffd_ekf_results/phase1_inputs/bc2/{B,C2}/collection/` | `rosbag_0.db3`(/scan, /imu, /odom), `lidar_estimate.jsonl`, `rf_odom.jsonl`, `clock_fit.json` |
| `meas_ffd_ekf_results/phase1_inputs/bc2/ekf_export/rf_txn_{B,C2}.csv` | 거래별 34열 |
| `meas_ffd_ekf_results/phase1_inputs/reference_precompute/mapicp_{B,C2}.pkl` | map-ICP 9110 / 4614행 |
| `meas_ffd_ekf_results/phase2_short_cache/<run>/` | 6개 주행의 `rf_txn_*.csv`(41열), `truth.csv`, `controls.csv`(t, wz, ds, odom), scans |
| `meas_ffd_ekf_results/phase2_inputs/bc2_raw/{B,C2}` | `tag_raw.rfb5` 원본 |
| `meas_ffd_ekf_results/phase1_inputs/analysis/*.py` | `load.py`(로더), `sweep.py`(s와 dx 정의), `truth.py`(map-ICP yaw에서 LiDAR 적합 yaw와의 중앙 차이를 뺌), `ekf_meas.py`, `ekf_v2.py`, `run_v3.py`, `run_v4.py` 등 |
| `artifacts/CIR_RAW_PACKAGE_20261214/CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip` | R5 정지 `tag_raw.rfb5` 1054개(상태 COMPLETE 851, PARTIAL 158, RF_UNCONFIRMED 44, 빈칸 1), R30 주행 6회, `read_cir.py`(probe마다 CIR 992샘플 int16 I·Q). ZIP 해시는 다시 대조하지 않음 |

### 2.4 EKF·FG 시뮬레이션 입력 (BLOCK_C)

| 항목 | 값 |
|---|---|
| 기하 | 앵커 (4 또는 10, 0, 2.65), 태그 0.45 m, **높이차 2.20 m**, mount 0 또는 45° |
| 조건 | 7개: R2_aA_m0, R2_aB_m0, R2_aA_m45, R4_aA_m0, R4_aB_m0, R5_aA_m0, R5_aB_m0. 0.2 s 간격 |
| 원시 H | `artifacts/EKF3_P0_VERIFY_20261013_01a132b7/checkout/results/DRIVE_SIM_20261007/POST_A23_RESULTS_20261010/SUPPLEMENT_01a12449/BLOCK_C/`(R2_aA_m0의 H_LoS·H_full 존재 확인, 나머지 파일은 개별 확인 안 함) |
| 캐시 | `artifacts/EKF3_ROBUST_FUSION_20261013/M0/<조건>_{los,full}.npz` (t, truth, s, range) |
| A1·Track B 입력 | 두 실험이 같은 `paired_input_manifest`(3cf630a5…)를 쓴다. 경로 R2, R4, R5 |
| 단계 | L4, L5와 시뮬레이션 센서. **L6 없음** |

## 3. 같은 pose에서 L3~L6 보유 여부

L1(cos 2ψ)과 L2(기하 LoS)는 해석식이라 데이터가 필요 없다. L2의 정확한 식은 P1에서 정한다.

### 3.1 표

| 자료 | L3 FFD LoS | L4 RT LoS | L5 RT Full | L6 실측 |
|---|---|---|---|---|
| 정지 899 pose | 계산함(P0 결과) | 있음 `q` | 있음 `s_sim` | 있음 `s_meas` |
| 정지 RT 나머지 207 pose (1106 − 899) | 계산 가능 | 원시 H에서 계산 가능 | 원시 H에서 계산 가능 | 899 비교 표에 없음(207개: rf_usable=0 119개, 사용 가능 표시지만 제외된 88개. 88개의 제외 이유는 미확인) |
| 주행 B | 계산 가능 | 원시 H에서 30% LE 계산 가능 | 왼쪽과 같음 | 있음 |
| 주행 C2 | 계산 가능 | 왼쪽과 같음 | 왼쪽과 같음 | 있음 |
| 주행 A1_R19B, A2_R19B, A2_R20, C2S_R20, S1_R18, S2_R18 | 계산 가능 | 직선 지연 고정 값만 있음. **30% LE는 원시 H가 없어 로컬 계산 불가**. 단, L3를 L4 대신 쓸 수 있음 | 직선 지연 고정 값만 있음. **30% LE는 로컬 계산 불가** | 있음 |
| R30 주행 6회 | pose를 붙이면 계산 가능 | 미발견 | 미발견 | 원시 CIR만 있음(s 표 없음) |
| 계획 경로 RT B, C2, C, D | 계산 가능 | 원시 H에서 계산 가능 | 원시 H에서 계산 가능 | 없음(계획 pose) |

정지 899 pose의 단계 간 차이(RMS, s 단위): L3–L4 0.000, L4–L5 0.032, L5–L6 0.350, L4–L6 0.346. 즉 이 899 pose에서 실측과의 차이 대부분은 RT Full과 실측 사이(L5–L6)에 있다. **이 말은 중앙선 위의 정지 pose와 `TX0_swapped` 포트 대응에 한정된다.** 중앙선 밖에서는 확인하지 않았고, 포트 대응은 Test를 포함한 실측으로 골랐다. 원인은 P0에서 다루지 않는다.

### 3.2 덮는 범위

φ는 앵커의 +x 쪽(0° 기준)과 −x 쪽(180° 기준 편차)으로 나눠 적었다. 원표는 `P0/runs/coverage/coverage.csv`다.

**실측(L6)**

| 자료 | n | x (m) | y (m) | r (m) | φ: +x 쪽 | φ: 180° 기준 | ψ (10° 칸) |
|---|---:|---|---|---|---|---|---|
| 정지 | 899 | 2.04~8.41 | −0.008~0.019 | 0.00~3.31 | −2.8~0.8° | −0.1~0.7° | 36/36 |
| B | 2699 | 2.04~7.51 | −0.43~0.59 | 0.39~3.32 | −90~90° | −90~90° | 36/36 |
| C2 | 1406 | 2.02~7.90 | −0.42~0.43 | 0.01~3.34 | −15~45° | −15~40° | 14/36 (−40~84°) |
| A1_R19B | 955 | 2.01~8.92 | −0.04~0.36 | 0.31~3.57 | 5~90° | −88~1° | 11/36 (−1~92°) |
| A2_R19B | 534 | 2.02~4.48 | −0.31~0.01 | 0.92~3.36 | 없음 | 0~19° | 11/36 (−91~2°) |
| A2_R20 | 958 | 2.02~7.26 | −0.32~0.01 | 0.31~3.36 | −87~−9° | 0~88° | 11/36 (−91~4°) |
| C2S_R20 | 968 | 2.02~6.46 | −0.41~0.44 | 0.00~3.34 | −4~45° | −14~40° | 9/36 (−40~42°) |
| S1_R18 | 1517 | 2.04~6.37 | −0.43~0.42 | 0.38~3.32 | −88~90° | −88~89° | 36/36 |
| S2_R18 | 445 | 2.05~4.43 | −0.30~0.00 | 0.98~3.31 | 없음 | 0~19° | 6/36 (−43~3°) |

주행 행은 RT 캐시에 짝지어진 pose로 계산했다. 원 실측 관측 수는 §6에 있다. MEASTRAJ 원시 H는 B와 C2에서 pose가 하나씩 더 많다. 각 run의 마지막 거래(B txn 2785, C2 txn 1420)가 MEASTRAJ에만 있고, 나머지 pose는 같은 거래이며 위치 차이는 최대 0.016 mm다.

**RT(L4·L5)**

| 자료 | n | x (m) | y (m) | r (m) | φ | ψ |
|---|---:|---|---|---|---|---|
| 정지 RT | 1106 | 2.04~9.32 | −0.008~0.019 | 0.00~3.96 | 0°/180° 부근만 | 36/36 |
| 주행 캐시 8개 | 위 실측 표의 run별 n과 같음 | 실측 표와 같음 | 실측 표와 같음 | 실측 표와 같음 | 실측 표와 같음 | 실측 표와 같음 |
| MEASTRAJ B | 2700 | 2.04~7.51 | −0.43~0.59 | 0.39~3.32 | −90~90° / −90~90° | 36/36 |
| MEASTRAJ C2 | 1407 | 2.02~7.90 | −0.42~0.43 | 0.01~3.34 | −15~45° / −15~40° | 14/36 |
| 계획 B | 645 | 2.04~7.34 | ±0.40 | 0.39~3.31 | ±89° | 36/36 |
| 계획 C2 | 942 | 2.04~7.84 | ±0.40 | 0.00~3.31 | −15~39° / −14~39° | 36/36 |
| 계획 C | 756 | 2.04~7.84 | ±0.40 | 0.02~3.31 | −42~9° / −25~9° | 36/36 |
| 계획 D | 894 | 2.04~7.62 | ±0.40 | 0.00~3.31 | −64~42° / −40~46° | 28/36 |
| nadir_36 | 36 | 5.36 | 0 | 0.02 | 정의 안 됨(바로 아래) | 36/36 |

ψ 칸이 36/36이어도 모든 (r, φ)에서 360°를 돈 것은 아니다. **한 위치에서 ψ 전체를 돈 자료는 중앙선 정지 스윕뿐이다.** |y| > 0.6 m는 확인한 자료에 없다.

## 4. 코드 권위본

`git`의 log·branch·status 출력과 파일 mtime으로 정했다.

| 역할 | 권위본 | 브랜치 @ 커밋 (시각) | 핵심 파일 mtime | 근거와 주의 |
|---|---|---|---|---|
| EKF | `artifacts/A1_ADAPTIVE_EKF_V2_1_20261212/sionna-resimulation` | `implement/a1-adaptive-ekf-v2-1` @ 7dc3b7f (12-12 19:30) | `run_v21.py` 12-12 19:30(같은 저장소의 `A1_ADAPTIVE_EKF_V2_20261212/run_v2.py`를 부르는 실행기) | V1 1a7c928(17:21), V2 a9cfee0(18:16)보다 뒤. 추적 파일 변경 없음, 산출물 폴더만 미추적. 자체 판정은 `STOP_A1_ADAPTIVE_V2_1_DIAGNOSE` |
| FG | `artifacts/RA_SWFG_TRACK_B_V3_20261211/sionna-resimulation` | `implement/ra-swfg-track-b-v3` @ 89af2d3 (12-11 23:09) | `run.py` 12-11 23:06 | V1 5466bc7(20:10, `DRSD_EKF_20261211`), V2 46f8a81(20:17)보다 뒤. 깨끗함. 자체 판정은 `STOP_TRACK_B_V3_DIAGNOSE` |
| RT 처리(H→s) | `artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git` + `deliverables/AWPL_3ZONE_GITHUB_20261210/payload/run_station_transfer.py` | `analysis/awpl-station-sweep-eq5-20261209` @ a5b3b7e (12-09 13:40) | `run_station_transfer.py` 12-10 14:30 | H에서 30% LE s를 계산하는 `fp_proxy()`가 뒤쪽 파일에 있음. 원자료 q와 1.6e-16으로 일치 |
| RT 데이터(주행 pose) | `artifacts/F6_MEASTRAJ_RT_GITHUB_20261213` | `data/f6-meastraj-rt-20261212` @ 94526b1 (12-13 14:36) | 해당 없음(코드가 아니라 데이터) | 희소 체크아웃이라 status에 1559개 항목. 데이터 파일은 있음 |
| L3와 실측 EKF | `meas_ffd_forward.py`, `run_measured_ffd_ekf.py` (저장소 루트, **git 밖**) | 커밋 없음 | 12-11 16:42 / 12-11 22:21 | 브랜치로 고정할 수 없어 sha256으로 고정: f5732076…, eab6df8e… |

`run_measured_ffd_ekf.py`는 유효 결과(`phase1_bc2_parallel`)가 기록한 해시 172d9465…와 **다르다**. 그 뒤에 수정된 파일이다. `meas_ffd_forward.py`는 기록과 같다.

A1과 Track B는 BLOCK_C 시뮬레이션 전용이다. 실측 주행(L6)을 EKF로 재생하는 코드는 위 표 마지막 행이고, **실측 주행을 재생하는 FG는 미발견**이다.

L3에는 257-bin 뱅크를 쓴다. 41-bin 뱅크는 코드의 899 pose 일치 기준 1e-4를 넘는다(최대 2.26e-4). 257-bin은 최대 6.8e-7로 통과한다. 두 결과는 `P0/runs/pose_levels/ffd_parity.json`에 있다(41-bin은 899개 중 118개가 기준 초과).

조사한 사본 전체는 약 65개다. 그 밖의 FG 계열(`FG_V1_*`)은 11월 말~12월 5일 커밋이라 위 FG보다 앞선다.

## 5. Train / Val / Test 분할

**출처: `deliverables/AWPL_3ZONE_GITHUB_20261210/payload/`** 의 `run_station_transfer_3zone.py`(TRAIN·VAL 목록 고정), `results/run_info.json`, `results/predictions.csv`(split 열). station sweep README에는 없다.

**같은 폴더의 `forward_replay_inputs/poses.csv`에도 `split` 열이 있지만 예전 분할이다**(Train 3 sweep·108 pose, Val 5·179, Test 18·612). 두 파일의 `physical_block`은 같다. `pose_levels_899.csv`는 처음에 이 예전 분할을 담고 있었고, 감사 지적에 따라 5/7/14로 고쳤다(s 값은 바뀌지 않음).

| 분할 | sweep | pose | 물리 블록 | station |
|---|---:|---:|---:|---|
| Train | 5 | 170 | 5 | campaign/P002, P008, p012/P001, p013/P004, p019/P004 |
| Val | 7 | 246 | 6 | campaign/P004, P006, P010, p013/P002, P006, P008, p019/P002 |
| Test | 14 | 483 | 11 | 나머지 |

반복 sweep은 네 쌍이고, 모두 같은 분할 안에 있다.

| 쌍 | 거리 | 분할 |
|---|---:|---|
| p013/P007 – p019/P001 | 2.2 cm | Test–Test |
| p013/P008 – p019/P002 | 2.7 cm | Val–Val |
| p013/P009 – p019/P003 | 2.8 cm | Test–Test |
| p012/P002 – p013/P001 | 3.9 cm | Test–Test |

**분할을 넘는 물리 블록은 없다.** 서로 다른 분할에 속한 sweep 사이의 최소 거리는 27.9 cm(p013/P009 – p019/P002)다. 남는 주의점은 세 가지다.

- 포트 대응(`TX0_swapped`)은 Test를 포함한 26 sweep으로 골랐다.
- 반복 sweep 때문에 Test의 독립 단위는 14가 아니라 11이다.
- `phase1_launch_blocked/meas_parity.json`과 `poses.csv`에 예전 분할(train 108 / val 179 / test 612)이 있다. 이 작업의 5/7/14와 섞으면 안 된다.

## 6. 주행 실측 run별 표

편파 관측 수는 A·B 포트가 모두 있어 s가 계산된 거래 수다. 주기는 그 거래들의 시작 시각 간격이다.

| run | GT | 거래 / 편파 관측 | 주기 중앙값 (최대 공백) | 길이 | FP 전력 | RSS(rx) | CIR 원본 | 거리 | RT 짝 | 비고 |
|---|---|---:|---|---:|---|---|---|---|---|---|
| B | map-ICP 9110행 | 2786 / 2716 | 0.300 s (1.80) | 836 s | 있음 | 있음 | 있음(로컬) | 있음 | 원시 H | 계획 46 중 27에서 종료(기록 기준) |
| C2 | map-ICP 4614행 | 1524 / 1411 | 0.300 s (0.60) | 426 s | 있음 | 있음 | 있음(로컬) | 있음(−96639 m 같은 튐 있음) | 원시 H | 계획 99 중 17에서 종료(기록 기준) |
| A1_R19B | map-ICP 4107행 | 1132 / 972 | 0.300 s (4.80) | 337 s | 있음 | 있음 | 로컬 미발견 | 있음 | 특징만 | 완주 10/10. 결측이 가장 많음(p95 0.60 s) |
| A2_R19B | map-ICP 2171행 | 548 / 535 | 0.300 s (0.90) | 164 s | 있음 | 있음 | 로컬 미발견 | 있음 | 특징만 | 6/10에서 정지, 시계 경고 |
| A2_R20 | map-ICP 3124행 | 968 / 961 | 0.300 s (0.60) | 290 s | 있음 | 있음 | 로컬 미발견 | 있음 | 특징만 | 9/10에서 정지 |
| C2S_R20 | map-ICP 3211행 | 972 / 968 | 0.300 s (0.60) | 291 s | 있음 | 있음 | 로컬 미발견 | 있음 | 특징만 | 12/64에서 정지, 시계 경고 |
| S1_R18 | map-ICP 5125행 | 1522 / 1518 | 0.300 s (0.60) | 456 s | 있음 | 있음 | 로컬 미발견 | 있음 | 특징만 | 완주 15/15 |
| S2_R18 | map-ICP 2070행 | 448 / 445 | 0.300 s (0.60) | 134 s | 있음 | 있음 | 로컬 미발견 | 있음 | 특징만 | 7/55에서 정지, 시계 경고 |
| R30 b_loop3 | LiDAR 추정만 | 4961 / 미확인 | 0.300 s | 미산출 | CIR에서 추출 | CIR에서 추출 | 있음 | 미확인 | 미발견 | 시계 판정 FAIL |
| R30 b_seam055 | LiDAR 추정만 | 1901 / 미확인 | 0.300 s | 미산출 | 같음 | 같음 | 있음 | 미확인 | 미발견 | 시계 판정 FAIL |
| R30 c2a | LiDAR 추정만 | 2295 / 미확인 | 0.300 s | 미산출 | 같음 | 같음 | 있음 | 미확인 | 미발견 | 시계 판정 FAIL |
| R30 c2orig | LiDAR 추정만 | 1621 / 미확인 | 0.300 s | 미산출 | 같음 | 같음 | 있음 | 미확인 | 미발견 | 시계 판정 FAIL |
| R30 c2s | LiDAR 추정만 | 2176 / 미확인 | 0.300 s | 미산출 | 같음 | 같음 | 있음 | 미확인 | 미발견 | 시계 판정 FAIL |
| R30 c2t | LiDAR 추정만 | 1256 / 미확인 | 0.300 s | 미산출 | 같음 | 같음 | 있음 | 미확인 | 미발견 | 시계 판정 통과 |

- map-ICP는 LiDAR를 기준 지도에 맞춘 참값이다. 독립 장비로 잰 참값이 아니며, yaw는 `truth.py`에서 초반 1 m의 LiDAR 적합 yaw에 맞춰 평행이동했다.
- "로컬 미발견"은 `phase2_inputs`와 CIR 패키지에서 찾지 못했다는 뜻이다. 원본 경로와 해시는 `short_routes_export_report.json`에 있다.
- B, C2의 관측 짝 pose는 2700/1407개로 편파 관측 2716/1411보다 조금 적다.
- 그 밖의 품질 열: 정지 자료에는 probe별 `std_noise`, `fp_index`, `rxpacc`, `cir_pwr`이 있다. 주행 표에는 `fp_*_uncorrected`, `anchor_fp/rx_dbm`이 있다.
- R30의 시계 판정은 패키지 README에 적힌 값이다.

## 7. P1~P8을 막는 누락과 결정할 항목

### 누락 데이터

| 단계 | 상태 |
|---|---|
| P1, P7 | 막는 것 없음 |
| P2 | 막는 것 없음. 257-bin 뱅크로 임의 (r, φ, ψ)의 L3 계산 가능 |
| P3 | 신규 RT라 P0 범위 밖. 서버 상태는 확인하지 않음 |
| P4 | 중앙선 밖에서 ψ 전체를 돈 RT가 없다. s_Full − s_LoS 지도는 중앙선 + 주행 궤적 선 위에서만 만들 수 있다. 짧은 주행 6개의 30% LE L5에는 원시 H가 필요하다(로컬에 없음) |
| P5 | 막는 것 없음(899 pose에 L3~L6 있음). 단 φ가 0°/180°뿐이고, x 약 4.1~6.6 m는 칩 FP 전력이 −75 dBm 근처에서 눌린다(README 기록) |
| P6 | 8개 run은 바로 가능. R30 6개는 CIR에서 s 추출, map-ICP, 시계 판정 처리가 먼저다 |
| P8 | 실측 주행용 FG 코드가 없다. A1·Track B는 높이차 2.20 m 시뮬레이션용이라 F6 결과(1.568 m)와 바로 합칠 수 없다 |

### 결정이 필요한 항목

1. **L4·L5의 표준 검출기.** 30% LE 권장(실측 비교 자료 전체와 P4 규격이 이 방식). 이 경우 짧은 주행 6개는 L5를 빼거나 서버의 원시 H를 가져와야 한다.
2. **P8의 무대.** 실측 F6 주행(실측 EKF만 있음)과 BLOCK_C 시뮬레이션(EKF·FG 모두 있음) 중 무엇을 기준으로 할지. 두 결과는 기하가 다르다.
3. **σ_s 기준값.** 정지 반복의 pose 안 표준편차(중앙값 0.090)는 짧은 시간의 잡음만 담는다. 실측과 모델의 차이(RMS 0.35)는 훨씬 크다. 잡음과 편향을 나눠 쓰는 안을 권장한다.
4. **분할.** 5/7/14를 쓰고 통계 단위는 물리 블록 22개로 하는 안을 권장한다.
5. **기록값 라벨 정정.** `REPRO_REPORT.md` §1 참고.
6. **실측 EKF 코드 고정.** 현재 루트 파일을 쓸지, 유효 결과가 쓴 172d9465… 판을 찾을지.
7. **저장소 정리 허가.** `REPRO_REPORT.md` §6 참고.
8. **L6의 포트 평균 방식.** 정지는 dB 평균, 주행은 mW 평균이다(§1.2). 정지와 주행을 합쳐 쓰는 단계에서 어느 쪽으로 통일할지 정해야 한다. P0와 P6는 각 자료의 기존 값을 그대로 썼다.
