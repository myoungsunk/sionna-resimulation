# FG-V1 — single-anchor 편파 heading factor graph 1차 테스트 (2026-11-28)

M7 H2 EKF와 같은 모델로 factor graph(FG)를 구성하고, b_g를 제외한 3-state 구조에서 lag=∞ causal FG를 처음 실행한 결과다. R5 초반 이탈의 원인 진단(s 관측 오차의 시간 상관)까지 포함한다.

- 기준 브랜치: `research/g1-sweep-heading-floor-spec-20261113` @ `ceff863f`
- 입력: `research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/m7_final_model_stage1/attempt_02` (M7 online packets), `gm_theta_m6/inputs/*_evaluator.npz` (truth)
- 관측 모델: FFD (`continuation_ks/replay_inputs/R45_sources` + `LP_plus45/minus45_bank.npz`)
- 실행 기록: `results/MANIFEST.json` (입력·출력 sha256, 명령, 소요 시간, 환경)

## 1. 기본 구조 (v1a, e_s 없음)

| 요소 | 정의 |
|---|---|
| 변수 | X_k = (x, y, ψ), world-frame Vector3, UWB packet마다 1개. gyro bias 상태 없음 |
| prior | X_0 ~ N(x0[:3], P0[:3,:3]) (M7 packet의 x0, P0) |
| odom factor | X_k − f(X_k−1; ds, gy, dt), f = M7 `core.transition` (sinc_half 원호 적분). Q = G·diag(2e-5·\|ds\|, (N°)²·dt)·Gᵀ + 1e-10·I (횡방향 잡음 0이라 rank 2 → 정규화) |
| 관측 factor | [r, s] 2D 하나: h(X_k) + μ_MB − z, R = EKF Reff (packet R + diag(0, σ_b²), σ_b = 0.005). EKF의 2D NIS gate(9.21) accept mask를 그대로 사용 |
| h | FFD 원본 또는 surrogate (아래) |
| solver | iSAM2, QR factorization (Cholesky는 ill-posed 예외), relinearizeThreshold 1e-3, relinearizeSkip 1. causal 출력 = 매 step 최신 node 추정값과 marginal covariance |

b_g 제외 근거: 평가 조건 N0/N2(L0)는 실제 bias 0이고 heading 오차의 주원인은 gyro ARW. M7의 b_g prior(σ = 0.1°/s)는 R2 길이(196 s)에서 heading 1σ ≈ 19.6°에 해당해, ARW(N0 0.21°, N2 0.84°)보다 heading 불확도를 지배하고 e_s를 흡수하는 통로가 된다. 비교 기준 EKF도 3-state로 맞췄다.

조건: B0 (gyro ARW 0.015°/√s), L2_GYRO_ARW (0.060°/√s). seed 10. 경로 R2 (979 packet), R4 (742), R5 (1415). anchor (10.0, 0.0, 2.65).

## 2. 등가성·모델 확인

| 항목 | 결과 |
|---|---|
| EKF 재구현 (`code/ekf3.py`, nstate=4) vs 저장소 M7 H2 trace | max\|dx\| 1.4e-14, max\|dP\| 3.1e-17, gate mask 동일 (B0, L2) |
| surrogate (x 0.025 m × y 0.05 m × ψ 4°, h·H trilinear, 280만 점, FFD 2코어 약 31분) | s 오차 p95 0.004–0.009 (σ_s 중앙값 0.108의 0.08배 이하), 최대 0.059 (고립점). range 오차 ≤ 0.2 mm. 호출 0.09 ms (FFD 1.67 ms) |
| EKF3: surrogate vs FFD (B0/R2) | 위치 1.8 cm, yaw 0.21° 이내, gate mask 동일 |
| G0 gate: FG(lag=1, GN 1회) vs EKF3 (B0/R2, surrogate) | 위치 4.4e-5 m, yaw 1.1e-5 rad, P 1.5e-6 |
| R 비대각 | 125,440 packet 전부 0. joint [r, s] factor와 1D 두 개로 분리한 FG가 완전히 동일 (차이 0.0). 분리 시 1.6배 느림, gate 규칙은 별도 필요 |

## 3. lag=∞ causal FG vs EKF3 (surrogate, seed 10)

| cell | 시간 | 위치 RMSE EKF / FG (m) | yaw RMSE EKF / FG (°) | ANEES(3-dof) EKF / FG |
|---|---|---|---|---|
| B0 R2 | 57 s | 0.082 / 0.084 | 0.69 / 0.71 | 4.44 / 4.36 |
| B0 R4 | 27 s | 0.032 / 0.032 | 0.75 / 0.76 | 7.91 / 8.14 |
| B0 R5 | 96 s | 0.039 / 0.112 | 0.62 / 1.08 | 3.57 / 4.49 |
| L2 R2 | 60 s | 0.091 / 0.093 | 1.09 / 1.10 | 6.76 / 6.81 |
| L2 R4 | 24 s | 0.049 / 0.047 | 0.92 / 0.92 | 10.11 / 10.23 |
| L2 R5 | 89 s | 0.065 / 0.129 | 0.88 / 1.28 | 5.14 / 6.12 |

시간은 `run_all.py` 재실행 기준(2코어 중 1코어). 이전 구성(b_g 포함 4-state, FFD)에서는 R2 1회 약 13분으로 추정됐다(legacy, 미재실행).

## 4. R5 초반 이탈 진단 (B0/seed10/R5, graph k = 0–156)

R5의 FG 오차 증가는 k ≈ 120–200 (x ≈ 5–7 m) 구간에만 있고(최대 0.78 m), k > 200에서는 EKF와 같다.

| 진단 | k=156 위치 오차 | 해석 |
|---|---|---|
| batch LM을 참값 / EKF / iSAM2 해에서 시작 | 0.78 / 0.78 / 0.78 m (cost 26.78) | solver·국소해 문제 아님 |
| odom 잡음을 참값 잔차 수준으로 | 0.78 m | odom 아님 (참값 odom 잔차 / 모델 σ = 1.01 along, 0.98 yaw) |
| s만 white synthetic | 0.013 m | s 관측이 원인 |
| range만 white synthetic | 0.379 m | |
| range·s 모두 white synthetic | 0.081 m | 모델 일치 시 정상 |
| R_ss ×5 / ×20 | 0.080 / 0.026 m | s 과신 |
| FFD 원본 (surrogate 대신) | 0.248 m | surrogate가 증폭 |

- 참값에서 계산한 s 잔차의 lag-1 자기상관: 0.68 (k 0–100), 0.90 (100–160), 0.96 (160–260), 0.74 (260–500). 구간 whitened 평균 +0.20, −0.26, −0.07, +0.16.
- 이탈 형태: 구간 전체의 거의 일정한 heading offset (surrogate −6.9°, FFD −1.6°). anchor 축 rigid 회전으로 설명되는 몫은 일부 (위치 RMSE 0.46 → 0.33 m).
- range와 odom은 anchor 축 rigid 회전에 불변 (range 민감도 1.8e-11). 이 방향은 s만 결정. white 가정 정보량: rigid 회전 σ 1.6°, heading σ 1.3°.
- surrogate − FFD의 s 차이는 참값 궤적에서 whitened 평균 0.008–0.024이지만 MAP는 0.25 → 0.78 m로 이동 → MAP가 h의 작은 계통 차이에 민감.
- FFD 원본 lag=∞ causal (k 0–260): FG 최대 0.241 m (k=161), 같은 시점 EKF 0.117 m.
- 미해결: 같은 white 가정의 EKF가 이 구간에서 덜 벗어나는 이유.

## 5. 재현

```bash
cd research/FG_V1_20261128/code
./setup.sh                      # native bundle + LFS 입력(125 파일)을 media.githubusercontent.com에서 받음
python3 gen_grid.py 0 200       # FFD grid, x-index 구간별 (0-200, 200-400, 400-600, 600-761), 약 31분 / 2코어
python3 run_all.py              # 전 단계 재실행 + results/MANIFEST.json
```

setup.sh가 받은 LFS 파일은 git에서 수정됨으로 보인다(LFS filter 미설정 시). 커밋하지 말 것.

| 파일 | 내용 |
|---|---|
| `code/common.py` | 경로(저장소 상대), packet·truth 로더, FFD h |
| `code/ekf3.py` | M7 H2 EKF 재구현 (nstate 3/4) |
| `code/fg3.py` | 3-state FG: `g0()` 등가성 gate, `run_isam()` lag=∞ causal, `split=True` |
| `code/surrogate.py`, `code/gen_grid.py` | FFD 격자와 trilinear surrogate |
| `code/run_lag_inf.py` | cell 하나: EKF3 vs FG lag=∞ |
| `code/diag_r5*.py` | R5 이탈 진단 6종 |
| `code/surrogate_check.py`, `code/r_offdiag_check.py`, `code/parity_ekf3.py`, `code/equivalence_check.py` | 검증 |
| `code/cir_es_rank_check.py` | station sweep에서 CIR 특징의 \|e_s\| 순위 예측력 (RT 라벨) |
| `code/run_all.py` | 전 단계 재실행과 MANIFEST 기록 |
| `code/legacy/` | 4-state(b_g 포함)·FFD 시기의 스크립트. 작성 당시 절대 경로 그대로 (fixed-lag W=10: 132 ms/step, W=50: 568 ms/step) |
| `results/` | 위 표의 JSON 원본과 MANIFEST |
| `FABLE_DISCUSSION_PROMPT.md` | 시간 상관 적용 방식·검증 arm 논의용 프롬프트 |

## 6. 선진단 (페이블 제안 4절, 2026-11-29)

기록: `results/PRE_MANIFEST.json`. 코드: `code/pre_*.py`, `code/sw_common.py`.

**진단 1: S-W(모델 일치 synthetic)에서 EKF3 vs FG lag=∞** — B0, seed 10–29, R2/R4/R5. r·s를 surrogate h(truth) + μ + N(0, Reff)로 생성. odom 횡방향 σ 1e-4 m를 두 추정기에 공통 적용. 결과: `results/PRE1_SW_EKF_VS_FG.json`.

| route | log ANEES EKF / FG | FG − EKF [95% CI] | 등가(ln 1.15) | 포함률 EKF / FG | 위치 RMSE EKF / FG (m) |
|---|---|---|---|---|---|
| R2 | 1.195 / 1.107 | −0.089 [−0.167, −0.015] | 아님 | 0.902 / 0.933 | 0.081 / 0.075 |
| R4 | 1.171 / 1.167 | −0.004 [−0.032, 0.022] | 등가 | 0.944 / 0.945 | 0.061 / 0.060 |
| R5 | 1.355 / 1.075 | −0.280 [−0.780, −0.006] | 아님 | 0.891 / 0.936 | 0.117 / 0.076 |
| 전체 | 1.241 / 1.116 | −0.124 [−0.305, −0.021] | 아님 | 0.913 / 0.938 | 0.087 / 0.071 |

R5 seed14에서 EKF가 무너졌다(ANEES 1046, 최대 2.02 m). 초기 heading 오차가 −13.6°(P0 σ 5°의 2.7배)인 seed로, FG는 회복했다(ANEES 9.2, 최대 0.93 m). 이 seed를 빼면 FG − EKF = −0.046 [−0.082, −0.013]로 등가 범위 안이다.

**진단 2: R4 과신 분해** — B0, seed 10–29, 현재 T0 설정. 결과: `results/PRE2_R4_DECOMPOSITION.json`.

| 변형 | ANEES(기하평균) EKF / FG | 포함률 EKF / FG | yaw RMSE EKF / FG (°) |
|---|---|---|---|
| 실데이터 | 8.61 / 8.70 | 0.771 / 0.777 | 0.86 / 0.86 |
| s만 white | 2.84 / 2.79 | 0.959 / 0.961 | 0.42 / 0.42 |
| range만 white | 10.41 / 10.22 | 0.693 / 0.708 | 0.91 / 0.90 |
| 둘 다 white | 3.23 / 3.21 | 0.944 / 0.945 | 0.42 / 0.41 |

s만 white로 바꾸면 기준(3 × 1.3 = 3.9) 아래로 돌아온다 → R4 과신의 원인은 e_s.

**진단 3: EKF/FG 비대칭** — R5/B0/seed10 실데이터. 결과: `results/pre_asym/`.

- (a) relinearization: threshold 1e9(off)에서 FG = EKF (0.3 mm, 0.009°). 0.1 → 3.1 cm, 0.03 → 15 cm, 0.01 → 0.70 m, 0.001 → 0.68 m (FG − EKF 최대 위치 차).
- (b) 참값 궤적(k 0–156)을 X_0 중심으로 회전: odom cost 불변. range cost는 θ=0에서 기울기 0.03/°로 거의 평탄하고, −7°에서 다시 0이 되는 골짜기가 있으며(+쪽은 2차보다 빠르게 증가, 5°/1° 상승비 40), s cost는 음의 방향으로 단조 감소(기울기 1.3/°). 직선 근사로 계산한 거울해 회전은 −5.9°. FG 해의 heading offset(−6.9°)은 이 골짜기 위치와 일치한다.

## 7. 추천 방향 실행 가능성 확인 (2026-11-29)

`code/block_check.py` → `results/BLOCKER_CHECK.json`. 논의 프롬프트: `FABLE_PROMPT_2_REVISION.md`.

- M7 입력의 z, R, μ는 seed 불변(FIXED 키). seed는 gyro white 잡음과 x0만 바꾼다.
- z는 주입 잡음 없는 RT 값(N1–N6 파이프라인은 z = [range_m, s_fp]를 assert). 그래도 s nugget 비율은 R 0.14–0.27, N 0.09–0.43.
- Var(ε_s)/R_ss = 0.41 (R2), 1.49 (R4), 0.32 (R5). Var(ε_r)/R_rr = 0.14–0.42.
- s 잔차 lag-1: R 0.73–0.86, N1–N6 0.57–0.91 (packet 간격 0.04 m).
- station sweep e_s yaw 상관: 10° 0.72, 20° 0.40, 30° 0.20, 60° −0.16.

## 8. Confirm-1 (plan v2 §0.6 step 1), 2026-11-29

Manifest: `results/CONFIRM1_MANIFEST.json`.

**Gate vs relinearization (S-W, R5, 20 seeds, h = surrogate; seed14 also h = FFD).** `code/confirm_gate.py`, summary `results/CONFIRM_GATE_sur_R5.json`.

| paired Δ log ANEES | all seeds | excluding s14 |
|---|---|---|
| FG_nogate − EKF_nogate | −0.256 [−0.774, 0.025] | −0.007 [−0.050, 0.038] |
| FG_ekfgate − EKF_gate (= PRE1) | −0.280 [−0.773, −0.005] | −0.046 [−0.110, 0.006] |
| EKF_nogate − EKF_gate | −0.106 [−0.211, −0.008] | −0.098 [−0.210, 0.002] |

- seed14 (x0 yaw error −13.6°): EKF without the gate still fails (ANEES 817, recovery k = 1218, after closest approach k = 706; stuck near −7° = mirror valley). FG without the gate recovers at k = 185 (ANEES 5.5). surrogate and FFD agree to 0.01 ANEES.
- The FG gain is therefore a relinearization effect (escape from the mirror valley under a large initial heading error), not a gate effect. Outside seed14 FG and EKF are equivalent within δ.
- Gate rejection: S-W 0.7–1.4 % (seed14 4.2 %); real packets (FFD, 20 seeds) R2 0.6 %, R4 1.9–2.5 %, R5 1.2 % (1.9 % before closest approach). `results/CONFIRM_GATE_REJECTION.json`.

**Variogram (B2).** `code/confirm_variogram.py`, `results/CONFIRM_VARIOGRAM.json`. Nugget + exponential fit on lags 1–25 (4 cm).
- s nugget ratio: R2 0.021, R4 0.000, R5 0.050, N1 0.026, N2 0.000, N3 0.026, N4 0.000, N5 0.000, N6 0.359.
- s correlation length ell: 0.08–0.41 m (N3 1.48 m, trend without μ). The BLOCKER_CHECK lag-1 ratio (0.09–0.43) was the short-range rise of the exponential, not a nugget.
- Not resolved at 4 cm: ell < 4 cm would look like a nugget. Dense RT is needed.

**Pending on Snowball.**
- Handoff: `SNOWBALL_HANDOFF_CONFIRM1.md` (Job A and Job B, checks, outputs, preregistered verdicts).
- `code/snowball_confirm_sw_ffd.sh`: S-W with FFD, R5 × 20 seeds, 4 arms (about 9 CPU-h).
- Dense RT on `dense_rt/DENSE_RT_POSES.csv` (12 segments × 401 poses, 0.005 m, near/mid/far × 4) with the frozen N1–N6 RT + CIR extractor. Write `dense_rt/DENSE_RT_OBS.csv` (pose columns + s_fp, range_m, valid), then run `code/dense_rt_analyze.py`.

## 9. Confirm-1 Snowball results (commit cb1cf6a), 2026-11-29

- **Job A (S-W, FFD, R5 × 20 seeds): passes B4.** A0, A1 and A2 passed (seed14 reproduces to 5.9e-13). FG_nogate − EKF_nogate excluding s14 is −0.011 [−0.057, 0.034] (surrogate −0.007). seed14 recovery_k: EKF_nogate 1218, FG_nogate 185. `results/CONFIRM_GATE_ffd_R5_confirm_gate_snowball.json`.
- **Job B (dense RT, 12 × 401 poses at 0.005 m): both preregistered conditions fail.** `results/DENSE_RT_NUGGET.json`. Pooled nugget ratio, dense vs 4 cm: near 0 / 0, mid 0.072 / 0.000, far 0 / 0. Dense ell: near 1.22 m, mid 0.059 m, far 0.23 m.
  - Cause 1: in the mid bin ell ≈ 1.5 packets, so the 4 cm sample cannot separate the nugget from ell.
  - Cause 2: at 5 mm, 46–99 % of the lag-1 squared increments of s occur at first-path tap switches (1–5 % of steps). The 5 mm "nugget" is a step component from s_fp being evaluated at a discrete tap, not white channel noise.
- Plan v2 §0.8 applies the preregistered outcome: the white nugget is kept, with a fixed per-bin fraction from the dense result. §0.9 is the stage-2 plan.

## 10. Stage 2.0 preparation (plan v2 §0.9), 2026-11-29

Decision (a): tap-switch jumps are kept as part of the error process and the frozen extractor is used as is. Manifest: `results/STAGE2_PREP_MANIFEST.json`.

- **μ_sweep** (`code/mu_sweep.py`): the frozen step3_sweep/dev_02 kriging (KRIGE_PARAMS.json, per-bin separable exponential, 150 nearest stations). Sweep e_s equals s_fp − h_FFD to 8e-7.
  - Leave-one-station-out explained variance: 0.66 / 0.42 / 0.41 (bins [0,3), [3,6), [6,∞) m). `results/STAGE2_MU_CHECK.json`.
- **The packet muMB is not μ_sweep.** On R poses the correlation is 0.08–0.09; muMB RMS is 0.011–0.036 and the μ_sweep − muMB RMS is 0.062. muMB is the route-LORO correction of the M7 lineage, so no equivalent exists for N1–N6. Which μ the R arms use is an open decision (D1).
- **N residuals** (`code/stage2_prep_resid.py` → `results/stage2/N_RESIDUALS.csv.gz`, 6,389 rows), with eps_s = s_fp − h_FFD − μ_sweep.
  - μ_sweep removes 39–59 % of the variance on N1/N3/N4/N5 and about 0 on N2/N6.
  - std eps_s by bin: 0.011 / 0.045 / 0.140.
  - Stops: in-place rotations at 5°/packet (N1–N6), plus 105 identical-pose packets in N4 (identical eps). Those 105 are excluded from stage-2 likelihoods because they carry no information in RT.
- **N partial packets** (`code/stage2_prep_packets.py` → `packets_n/`, gitignored, 246 files; SHA-256 in `results/stage2/N_PACKETS_MANIFEST.json`).
  - Same frozen sensor modules as M7. The generator reproduces the M7 R2/R5 ds, gy and x0 exactly.
  - Keys: z, ds, gy, dt, x0, P0. μ, R and D are pending stage 2.1 and decisions D1/D3.
  - N motion is rotate-then-translate along the new heading (exact to 1e-14). The arc transition differs from it by up to 1.74 mm laterally per turning step (decision D2, before stage 3).

## 11. Stage 2.1 variance model (LORO on N1–N6), 2026-11-29

`code/stage2_variance.py` → `results/STAGE2_VARIANCE.json`; manifest `results/STAGE2_VARIANCE_MANIFEST.json`.

- **Likelihood:** exact, Kalman filter on eps_s = σ(·)·(√(1−f) b + √f n). b is GM with φ = exp(−|Δs|/L − |Δψ|/L_ψ). The nugget f is fixed per bin (0 / 0.072 / 0). L and L_ψ are fitted jointly with the variance.
- **Recovery check** on synthetic residuals from the model: L within 5 %, L_ψ 20–23° (truth 20°), σ knots within about 10 %. `results/STAGE2_VARIANCE_RECOVERY.json`.

| model | variance params | pooled held-out NLL (nat/obs) | routes with Var/R_fit outside [0.5, 2] |
|---|---|---|---|
| M0 (R_ss of the R packets) | 0 | −1.788 | all 6 (ratio 0.05–0.44) |
| M1b (3 bins) | 3 | −2.124 | none |
| **M1 (log σ² piecewise linear in ρ)** | 5 | **−2.436** | none (0.60–1.84) |
| M2 (3 × 3 with \|∂h_s/∂ψ\|) | 9 | −2.191 | N5 (2.41) |

- **Selected: M1.** It beats the others by more than 0.25 nat/obs. The stop rule is not triggered.
- **σ at ρ = 0, 1.5, 3, 6 m:** 0.0013 / 0.0096 / 0.022 / 0.072. The 10 m knot (0.20–0.42) is extrapolation, since ρ ≤ 8.8 m on N.
- **R_ss is 2.3–20× too large for these residuals.**
- **Correlated vs white:** the correlated likelihood is better by 0.15–0.42 nat/obs on every held-out route.
- **Correlation:** L = 0.12–0.13 m across folds, L_ψ = 10.6–25.6°.
- **Weak point: the far bin (ρ ≥ 6 m) is heterogeneous across routes.** Held-out far-bin ratio is 0.33–2.76; N5 far is 2.76.

## 12. Stage 2.2 correlation model and freeze, 2026-11-29

`code/stage2_corr.py` → `results/STAGE2_CORR.json`, frozen parameters `results/STAGE2_FROZEN_PARAMS.json`, manifest `results/STAGE2_CORR_MANIFEST.json`.

| candidate | pooled held-out NLL | Δ vs best |
|---|---|---|
| **C0s: L constant, L_ψ fixed from the sweep (19.3°)** | **−2.453** | 0 |
| C0: L and L_ψ constant, both fitted | −2.436 | +0.017 |
| C1: L per distance bin | −2.427 | +0.026 |
| C2: L and L_ψ per bin | −2.372 | +0.081 |

- **Selected: C0s.** It is also the simplest candidate.
  - Fitting L_ψ on N varies by fold (11–26°) and predicts worse than the independent sweep value.
  - L(d) is not adopted. With the M1 variance, a constant L predicts as well.
- **Sensitivity (reported only):**
  - mid-bin nugget 0 vs 0.072: +0.001
  - far variance knot at 9 m instead of 10 m: 0.000
  - per-bin sweep L_ψ: +0.004
  - white: +0.31 nat/obs
- **Frozen (all six N routes):**
  - σ at ρ = 0 / 1.5 / 3 / 6 / 10 m: 0.0013 / 0.0095 / 0.023 / 0.071 / 0.35. The 10 m value is extrapolation.
  - L = 0.127 m, L_ψ = 19.3°, nugget 0 / 0.072 / 0.
  - Per-packet φ: 0.73 moving (4 cm), 0.77 rotating (5°). E-arm κ = (1+φ)/(1−φ): median 6.4, 95th percentile 7.75 (before the v1 cap).
- Held-out Var/R_fit: 0.59–1.83 on all routes. The far-bin ratio is still 0.32–2.85 (N5 high, N1/N4 low).
- **Limitation:** the sweep yaw correlation turns negative (60° −0.13 to −0.28, 90° −0.55 to −0.65). A first-order GM cannot represent this; it affects only non-adjacent revisits.

## 13. Stage 3 and stage 4–5 preparation, 2026-11-29

Decisions: D1 μ_sweep, D2 exact transition per family (N: rotate-then-translate), D3 sweep range model. Manifest: `results/STAGE3_MANIFEST.json`.

- **Range model (D3):** `code/stage3_range_model.py` → `results/STAGE3_RANGE_MODEL.json`.
  - σ_r by bin is 0.038 / 0.087 / 0.187.
  - On N, Var/R_rr is 0.86–1.89 per route; the near bin runs at 1.5–2.1.
- **Stage 3, I_A vs I_E:** `code/stage3_info.py` → `results/STAGE3_INFO.json`. Linear covariance analysis along the truth, with the A model as truth.
  - I_E/I_A = 0.93–0.96 on all six routes, so by the preregistered rule **E is the main method**.
  - E heading covariance matches its true error (ratio 0.94–1.02).
  - White (T1′) is overconfident 1.6–3.3× and loses up to 40 % of the heading information (N4).
- **Estimators:** `code/fgx.py`, EKF and FG with arc / rtm / legacy transitions and s arms white / E / A. Range and μ come from the sweep and are evaluated at the predicted pose. Newly preregistered: φ_max 0.99 and white floor 0.05.
  - Regression `code/fgx_regression.py` → `results/FGX_REGRESSION.json` passes: arc equals ekf3 and fg3; rtm and legacy integrate their truth to 1e-13; A with b decoupled equals white.
- **Runner and summary:** `code/stage45_run.py`, `code/stage45_summary.py`.
  - Local smoke on N3 seed10 (`results/stage45_smoke_local/`):
    - RT, FFD: T1E 6.00, T1F 6.63.
    - RT, surrogate: T0E 12.6, T1pE 10.2, T1E 5.7, T3E 5.4.
    - S-GM base: T1pE 5.0, T1E 2.18, T3E 2.11, T3F 2.10.
  - FG cost on N3: white-type 55 s (surrogate) and 5.2 min (FFD); T3F 9.4 min (surrogate).
- **Snowball handoff:** `SNOWBALL_HANDOFF_STAGE4_5.md` and `code/snowball_stage45.sh`, phases P0–P3, about 345 CPU-h. P0 was dry-run here and passes.

## 14. Stages 4–5 Snowball results (commit 5fb1526) and preregistered judgments, 2026-11-30

**Provenance.**
- Snowball ran on 96 processes from 11:08 to 17:49 UTC. All 8,640 runs completed with 0 failed and 0 missing (P3 summaries list seeds 20–29 as "missing" only because the summary template expects 20 seeds; P3 has 10 by design).
- Result JSON and log SHA-256 match `results/stage45/ARTIFACT_MANIFEST.json` (8,678 / 8,678, checked here). The LFS trace archives were not downloaded or checked here.
- **The runs used a patched `mu_sweep.py`** (`results/stage45/provenance/near_tie.patch`). Kriging neighbours at the 150th-distance cutoff are resolved by sweep row order within a 1e-12 relative tolerance, instead of `np.argpartition`. The committed `code/mu_sweep.py` is the unpatched f7e6088 version, so the repository code does not reproduce these results as is.
- **P0's FFD smoke reference was replaced.** It is an independent Intel i5-13400 run with the patched code: 6.001770101456295, bit-identical on Snowball, 5.6e-4 from the frozen 5.99843. Cause: environment-dependent neighbour selection, see the P0 repro evidence of 2026-11-29. The S-GM smoke matched the frozen value to 5e-13. Stage 2–3 frozen products were computed with the unpatched selection.

**P1 S-GM (model-matched, surrogate, B0, 120 runs per arm):**
- Base variant: T1 and T3 pass the absolute rule (ANEES 3.19–3.41, coverage 0.956–0.966), so no implementation fault is indicated. T1′ fails (ANEES 7.6–8.3, coverage 0.58–0.65).
- T1 − T1′ is improved on all routes (median −0.88 E / −0.96 F).
- T3 − T1 is within δ, as stage 3 predicted: median +0.020 E / +0.036 F.
- Mismatch variants:
  - L × 0.5 and variance × 0.5 pass (conservative).
  - L × 2: T1E fails ANEES (4.35); T1F passes (3.80).
  - Variance × 2: every arm fails.
  - T3 − T1 stays within δ in every variant.

**P2 N1–N6 RT data (FFD, B0 + L2, 20 seeds, 240 runs per arm):**
- **T1 − T1′ is improved** (median −0.547 E / −0.578 F; all six routes negative; worst −0.18 / −0.23). Same in B0 and L2 separately.
- **T3 − T1 is not improved** (median −0.032 E / −0.035 F; worst +0.27 / +0.18). E stays the main method.
- T1′ − T0 is worse (median +0.18 E / +0.33 F). The inflated R_ss of T0 partly absorbs the correlation that the white R_fit ignores. T1 − T0 (descriptive, not preregistered): median −0.37 E / −0.23 F, N1 positive.
- F − E is not "improved" at x0 offset 0: median −0.08 (T1), −0.12 (T3). N1 gains the most (−0.77 to −0.83).
- **Absolute rule fails for every arm.** Best median ANEES is 9.7 (T1F) and coverage 0.53. The model-matched S-GM passes, so the remaining inconsistency is RT-model mismatch, not the estimator.
  - Concentrated in the near bin (ρ < 3 m): ANEES about 12.5–13 vs 7–8 mid/far, for T1/T3.
  - Worst route: N1 (T1E median 32.8, maximum 250).

**P3 initial heading (FFD, B0, seeds 10–19):**
- **FG over EKF is improved at negative offsets** −5, −10 and −15°, for both P0 5° and 15°.
  - T1F − T1E median: −0.35 / −1.01 / −1.35 (P0 5°) and −0.16 / −0.86 / −1.31 (P0 15°). Worst route at most −0.02.
  - At −15°, EKF T1 recovers late (k > 300) or never in 28 / 60 runs; FG in 0 / 60, at median k = 90.
- Positive offsets show no FG advantage (median −0.02 to −0.12). The negative side is the mirror valley side, which matches the S-W seed14 finding.
