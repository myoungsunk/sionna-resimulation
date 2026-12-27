# Heading RMSE vs 주행 거리·경과 시간·누적 회전량·앵커 거리 (H0 / H1 / H2), 2026-12-21

질문: 기존 DR 시스템(H0)은 주행이 길어질 때 실제로 어떻게 나빠지고, DR + Range(H1), DR + Range + Dual-LP(H2)는 같은 조건에서 어떤가.

## 결과 요약

**Loop에서 H0 heading RMSE는 처음 1 m 구간 2.4°에서 29–30 m 구간 25.1°로 커졌고, H2는 같은 구간에서 2.1° → 5.3°였으며 전 구간 최대 8.0°였습니다.**

| Drive | 길이 | H0 첫 bin → 마지막 bin | H1 첫 → 마지막 | H2 첫 → 마지막 (최대) | H0 증가율 |
|---|---|---|---|---|---|
| Loop (paper) | 29.7 m, 1446 s, 1835° | 2.4° → 25.1° | 2.3° → 73.3° | 2.1° → 5.3° (8.0°) | 0.76°/m, 0.94°/min, 1.26°/100° |
| Zigzag (paper) | 6.6 m, 368 s, 431° | 3.0° → 9.9° | 3.0° → 7.1° | 2.0° → 1.9° (2.7°) | 1.19°/m, 1.28°/min, 1.76°/100° |
| B (supplementary) | 15.4 m, 787 s, 874° | 2.4° → 9.8° | 2.4° → 17.1° | 2.9° → 6.5° (6.5°) | 0.57°/m, 0.69°/min, 1.06°/100° |

(거리 축 1 m bin 기준. 증가율은 bin 중앙값의 직선 기울기, [growth_slopes.csv](results/growth_slopes.csv).)

- **H0는 세 주행 모두 거리·시간·회전량에 따라 거의 단조 증가합니다.** 신호 있는 오차(seed별 signed error)를 시간 하나로 직선 맞춤하면 잔차 RMS가 Loop 1.0°, Zigzag 0.4°, B 0.5°로 작아서, DR heading 오차는 대부분 일정한 기울기의 drift입니다(Loop −0.97°/min, Zigzag +1.46°/min, B −0.83°/min, [signed_error_fit.csv](results/signed_error_fit.csv)). 부호가 주행(세션)마다 다릅니다.
- **H2는 주행이 길어져도 커지는 추세가 없습니다.** H2 기울기는 Loop 0.13°/m, Zigzag 0.02°/m, B 0.00°/m입니다. 다만 bin 사이 변동은 커서(Loop 0.4°–8.0°) 구간에 따라 오르내립니다.
- **초반에는 H2가 H0보다 나쁜 구간이 있습니다.** Loop는 1–5 m(60–300 s), B는 0–7 m(0–360 s)에서 H2 median이 H0보다 큽니다. H0가 아직 초기 오차(σ 3°) 수준일 때 H2는 RF 관측 오차가 바로 들어오기 때문으로 보입니다. Zigzag는 모든 bin에서 H2 < H0입니다.
- **H1(range만 추가)은 Loop와 B에서 H0보다 나빠집니다.** Loop는 1 m, B는 3 m 이후 모든 bin에서 H0보다 크고, 차이는 둘 다 6 m 무렵부터 뚜렷합니다. Loop에서 mirror 해(bin RMSE > 30°)로 간 seed가 11 m에서 2개, 30 m에서 19/20개입니다. 이것은 C6 Table I의 Loop H1 40.35°와 같은 현상입니다.
- **앵커 수평 거리 축에서는 H0·H1이 거의 평평합니다.** 각 거리 bin에 주행 전체 시간대의 epoch가 섞이기 때문에, 시간에 따라 커지는 H0 오차가 모든 bin에 고르게 들어갑니다. 이 축은 H2의 거리 의존성을 보는 용도로만 읽어야 합니다. Loop H2는 0.25–1.75 m에서 4.9–5.1°, 2.0–2.25 m에서 6.0°로 먼 곳에서 조금 커집니다. Zigzag H2는 1.25–1.75 m에서 0.8–1.0°로 가장 작고 근거리(0.5–1.0 m)에서 2.5–2.8°입니다.

## 그림

- [전체 4×3](figures/heading_rmse_vs_axes_all.png) ([PDF](figures/heading_rmse_vs_axes_all.pdf))
- 축별: [주행 거리](figures/heading_rmse_vs_distance_m.png), [경과 시간](figures/heading_rmse_vs_elapsed_s.png), [누적 회전량](figures/heading_rmse_vs_rotation_deg.png), [앵커 수평 거리](figures/heading_rmse_vs_anchor_dist_m.png) (각각 PDF 있음)

선은 20 seed bin RMSE의 median, 띠는 IQR(25–75%)입니다. y축은 log입니다. 회색 점선 H0, 파랑 H1, 빨강 H2.

## 설정

- **Filter와 calibration**: Paper 1 C6 release 그대로 ([analysis/awpl-c6-range-error-20261217](https://github.com/myoungsunk/sionna-resimulation/tree/analysis/awpl-c6-range-error-20261217/research/awpl_c6_range_error_20261217), commit 1c66685). PRIMARY, M4 station model(22 stations), fixed b0 range model, κ_r 7.16, κ_s 8.76, DYF off, ZUPT off, NIS gate 10.83. 필요한 파일만 [c6_snapshot](c6_snapshot)에 복사했고, release의 SHA256SUMS와 byte 단위로 같은 것을 확인했습니다.
- **같은 조건**: 세 arm 모두 같은 입력, 같은 seed 10–29(초기 위치 σ 0.1 m, heading σ 3°), 같은 box 시작점, 같은 평가 epoch(RF transaction마다 하나)입니다. 스크립트가 epoch 배열이 세 arm에서 같은지 확인합니다.
- **재현 확인**: Loop·Zigzag의 전체 구간 heading RMSE median이 C6 Table I과 소수 둘째 자리까지 같습니다(Loop 12.67 / 40.35 / 5.36°, Zigzag 6.51 / 5.33 / 2.03°). 스크립트가 assert로 확인합니다.
- **Ground truth**: C6 입력의 reference 궤적(map 기준 LiDAR ICP).

### 축 정의 (각 RF epoch t에서)

| 축 | 정의 | 출처 |
|---|---|---|
| 주행 거리 | 시작점 이후 Σ\|ds\| | wheel odometry (필터 입력 U) |
| 경과 시간 | t − t0 | 필터 시간 |
| 누적 회전량 | 시작점 이후 Σ\|½(ω_k + ω_{k−1})Δt\| | gyro (필터가 적분하는 증분과 같음). 제자리 회전 포함 |
| 앵커 수평 거리 | reference (x, y)와 앵커 (3.311, 0.010) m 사이 거리 | reference 궤적 |

### Bin 폭

| 축 | 폭 | 근거 |
|---|---|---|
| 주행 거리 | 1 m | 가장 짧은 Zigzag(6.6 m)도 7개 bin. Loop 평균 속도 약 2 cm/s라 1 m ≈ 40–90 s, bin당 99–305 epoch |
| 경과 시간 | 60 s | Zigzag 368 s에 6개 bin, bin당 약 200 epoch(0.3 s 간격) |
| 누적 회전량 | 90° | Zigzag 431°에 5개 bin, bin당 76–542 epoch |
| 앵커 수평 거리 | 0.25 m | 앵커 기준 거리 범위(Loop 0.25–2.25 m, Zigzag 0–2.75 m)에 8–11개 bin |

30 epoch(약 9 s) 미만 bin은 버립니다. 각 bin에서 seed별로 heading error의 RMSE를 구한 뒤 20 seed의 median과 IQR을 냅니다. epoch 수는 [binned_heading_rmse.csv](results/binned_heading_rmse.csv)의 `n_epochs`에 있습니다.

## 필터 내부 진단: K_ψ,r, 보정 누적, σ_ψ, e_ψ·e_α·e_β 분리 (2026-12-21 추가)

**H1의 큰 heading 오차는 거의 전부 "앵커를 중심으로 궤적 전체가 회전한" 형태입니다.** Loop H1은 앵커에서 0.5 m 이상 떨어진 구간에서 median |e_ψ| 25.0°, |e_α| 24.9°, |e_β| 2.3°이고, |e_ψ| ≥ 10°인 seed-epoch의 97%가 회전형(|e_β| ≤ |e_ψ|/3)입니다. 마지막 60 s에도 e_ψ −72.3°, e_α −70.5°, e_β −1.9°입니다.

### 정의

- α = atan2(y − y_a, x − x_a): 앵커에서 본 로봇의 수평 방위각(truth). α̂는 추정 위치 (x̂, ŷ)로 계산.
- e_ψ = wrap(ψ̂ − ψ), e_α = wrap(α̂ − α), e_β = wrap(e_ψ − e_α). β = ψ − α는 앵커 기준 상대 방향입니다. 추정 궤적이 앵커를 중심으로 δ만큼 통째로 돌면 e_ψ = e_α = δ, e_β = 0입니다.
- **앵커 바로 아래 구간**: truth 수평 거리 d < 0.5 m. 이 구간에서는 위치 오차의 앵커 수직 성분 ε⊥가 e_α ≈ ε⊥/d로 커져서 α̂가 의미를 잃습니다. 문턱 근거: |e_β| median이 d 0.25–0.5 m bin에서 4.8–17.3°(Zigzag 0–0.25 m는 42–76°)로 바깥보다 2배 이상 크고, 0.5 m부터는 1/d 형태로 완만하게 줄어듭니다. 이 구간은 그림에서 노란색으로 칠하고 e_α·e_β 선을 숨겼으며 표에서 따로 집계했습니다. 문턱을 0.75 m, 1.0 m로 바꾼 결과는 [민감도 표](results/diag/e_beta_split_near_threshold_sensitivity.csv)에 있습니다.
- **오차 유형**(앵커에서 0.5 m 이상, |e_ψ| ≥ 10°인 seed-epoch): 회전형 |e_β| ≤ |e_ψ|/3, 그 외는 "상대 방향도 틀린 형"입니다.
- K_ψ,r: range update Kalman gain의 heading 성분 (PH)_ψ / S (deg/m, gate 적용 전). ν_r: range innovation z − h_r(x̂) − b̂_r. K_ψ,r ν_r: 그 update가 heading을 직접 바꾼 양(gate 통과 시).
- 누적 보정은 세 경로로 나눴습니다: ΣK_ψ,r ν_r(range 직접), ΣK_ψ,s ν_s(s 직접, H2), −∫b̂_g dt(range·s가 gyro bias 상태 b_g를 바꿔서 생긴 heading 변화). 스크립트가 모든 seed·epoch에서 e_ψ(arm) − e_ψ(H0) = 세 항의 합(오차 1e−6° 이내)을 확인합니다.
- Range residual vs time: z − h_r(x_true, y_true)(필터와 같은 range model, b_r 제외, 0.5 < z < 15 m만). arm과 무관한 관측 자체의 편향입니다.
- 계측 방식: C6 kernel 소스에 값을 복사하는 줄만 넣었고, patch 후 signed heading error 배열과 seed별 RMSE가 원본 `ekf.run`과 bit 단위로 같은지 확인합니다.

### 결과

| Drive | Arm | 앵커 0.5 m 이상: \|e_ψ\| / \|e_α\| / \|e_β\| (median, deg) | \|e_ψ\| ≥ 10° 비율 | 그중 회전형 | 앵커 바로 아래 \|e_β\| |
|---|---|---|---|---|---|
| Loop | H0 | 11.0 / 11.5 / 4.6 | 54% | 60% | 11.9 |
| Loop | H1 | 25.0 / 24.9 / 2.3 | 73% | 97% | 4.8 |
| Loop | H2 | 4.8 / 5.9 / 1.6 | 0.3% | (95%) | 2.6 |
| Zigzag | H0 | 5.7 / 7.1 / 4.9 | 17% | 27% | 29.6 |
| Zigzag | H1 | 4.9 / 7.7 / 3.7 | 11% | 90% | 30.0 |
| Zigzag | H2 | 1.7 / 2.5 / 2.8 | 0% | – | 13.3 |
| B (보조) | H0 | 4.9 / 6.7 / 4.4 | 14% | 50% | 11.5 |
| B (보조) | H1 | 6.5 / 7.7 / 2.3 | 41% | 88% | 5.7 |
| B (보조) | H2 | 3.1 / 2.8 / 2.2 | 0.1% | (100%) | 6.1 |

([e_beta_split.csv](results/diag/e_beta_split.csv). 괄호는 해당 epoch가 1% 미만이라 참고용.)

- **H1: 전역 회전 모호성이 실제로 나타납니다.** Loop와 B에서 e_ψ와 e_α가 같이 커지고 e_β는 0.5–7° 범위에 머뭅니다([시간별 그림](figures/diag/e_beta_split_vs_time.png)). 문턱 1.0 m에서는 회전형 비율이 Loop 99%, B 96%, Zigzag 100%로 더 높아집니다. 즉 range만으로는 앵커 기준 상대 운동은 맞추지만 궤적 전체의 회전은 고정하지 못합니다.
- **예외: Zigzag H1의 앵커 통과 전 구간(120–180 s)은 회전형이 아닙니다.** |e_β| 10.6°가 |e_ψ| 6.3°보다 큽니다. 앵커를 지나며 α가 반대쪽으로 바뀐 뒤(200 s 이후)에야 e_β가 2–5°로 줄어듭니다.
- **H0의 오차는 앵커 중심 회전과 맞지 않습니다.** 회전형 비율이 27–60%이고 |e_β|가 4.4–4.9°입니다. DR은 시작점을 중심으로 돌기 때문에 앵커 기준 상대 방향도 함께 틀어집니다.
- **H2는 큰 오차가 거의 없고, 남은 오차도 대부분 회전형입니다.** Loop H2는 |e_β| 1.6°로 |e_ψ| 4.8°의 1/3 수준입니다.

**Range 관측 편향**: truth 기준 residual 평균이 Loop −0.23 m(std 0.16), B −0.13 m(0.14), Zigzag −0.08 m(0.08)입니다. 측정 range가 model보다 짧고, Loop에서는 15 s median이 주행 내내 −0.02 ~ −0.56 m로 음수입니다. 필터의 ν_r는 b_r 상태가 이를 흡수해서 0 근처입니다.

**보정 누적** ([heading_consistency_and_corrections.csv](results/diag/heading_consistency_and_corrections.csv), 마지막 epoch의 seed median):

| Drive | Arm | Σ K_ψ,r ν_r | Σ K_ψ,s ν_s | b_g 경유 | H0 e_ψ | 해당 arm e_ψ |
|---|---|---|---|---|---|---|
| Loop | H1 | −15.8° | – | −31.8° | −25.3° | −74.1° |
| Loop | H2 | −6.0° | +6.7° | +29.3° | −25.3° | +4.3° |
| Zigzag | H1 | −0.7° | – | +0.0° | +10.3° | +7.3° |
| Zigzag | H2 | −0.1° | −6.2° | −4.9° | +10.3° | −1.0° |
| B | H1 | −0.4° | – | −5.7° | −9.9° | −17.3° |
| B | H2 | −5.8° | +11.2° | +9.8° | −9.9° | +5.0° |

- **Loop H1은 range 보정이 DR drift와 같은 방향(음수)으로 쌓입니다.** 직접 −15.8°, b_g 경유 −31.8°가 DR의 −25.3°에 더해져 −74°가 됩니다. 잘못된 방향 update가 누적된 것이고, 직접 보정의 큰 계단은 770–780 s(K_ψ,r seed median 최저 −6.3 deg/m, K_ψ,r ν_r 최저 −1.2°)에 있습니다. B H1도 같은 방향(−0.4°, −5.7°)입니다.
- **H2에서 DR drift를 상쇄하는 것은 주로 b_g 경유 보정입니다.** Loop +29.3°, B +9.8°, Zigzag −4.9°로 각각 H0 drift의 부호와 반대입니다. s 직접 보정은 Zigzag −6.2°로 Zigzag에서 가장 큰 항입니다. H2에서도 range 직접 항은 DR과 같은 방향(Loop −6.0°, B −5.8°)입니다.

**필터 과신 여부** (|e_ψ| > 2σ_ψ 비율, NEES_ψ 평균 = mean(e²/σ²), 1이면 일관):

| Drive | H0 | H1 | H2 |
|---|---|---|---|
| Loop | 0% (0.31) | 52% (14.1) | 40% (4.07) |
| Zigzag | 0% (1.01) | 6% (1.50) | 7% (1.46) |
| B | 0% (0.30) | 0% (0.98) | 10% (1.70) |

Loop에서는 H1과 H2 모두 과신합니다. H1의 σ_ψ는 780 s 이후 7.6–12.0°인데 실제 |e_ψ| median은 42–72°입니다. H0는 σ가 실제보다 커서 보수적입니다.

### 진단 그림

- [Loop](figures/diag/diag_Loop.png), [Zigzag](figures/diag/diag_Zigzag.png), [B](figures/diag/diag_B.png) (PDF 있음): 열 = H0/H1/H2, 행 = ① heading error vs time ② vs distance ③ range residual vs time(truth 기준 + 필터 ν_r) ④ K_ψ,r vs time ⑤ K_ψ,r ν_r vs time ⑥ 누적 보정(ΣK_ψ,r ν_r, b_g 경유, H2는 ΣK_ψ,s ν_s, 비교용 H0 e_ψ) ⑦ |e_ψ|와 2σ_ψ ⑧ e_ψ, e_α, e_β. 선은 seed median, 띠는 IQR입니다.
- [e_ψ·e_α·e_β 60 s bin 요약](figures/diag/e_beta_split_vs_time.png)

### 진단 한계

- e_α, e_β는 위치 오차에 민감합니다(e_α ≈ ε⊥/d). 0.5 m 밖에서도 |e_β|는 d에 따라 줄어드는 경향이 있으므로 1–3° 수준의 e_β는 위치 오차로 설명될 수 있습니다.
- 복도 주행이라 α는 대부분 0° 또는 180° 근처입니다(로봇이 앵커의 앞 또는 뒤). 회전형 판정은 이 기하에서의 결과입니다.
- 회전형 판정 문턱(|e_ψ| ≥ 10°, |e_β| ≤ |e_ψ|/3)은 이 분석에서 정한 값입니다.

## 주행 데이터

| 이름 | 구분 | 기록 | 시작점 | 입력 |
|---|---|---|---|---|
| Loop | Paper 1 | R30 b_loop3 | box (C6 `win[0]`) | C6 `inputs/Loop.npz` |
| Zigzag | Paper 1 | R13 C2 | box (C6 `win[0]`, 첫 꼭짓점) | C6 `inputs/Zigzag.npz` |
| B | 보조 (논문 기준 아님) | R13 b_loop3, 2026-12-10, 두 번째 바퀴 일부 포함 | box: reference x > 1.25 m 첫 시점([start_box_20261214/box.py](https://github.com/myoungsunk/sionna-resimulation/tree/analysis/awpl-c6-range-error-20261217)의 b_loop3 규칙). p01 + 48.9 s로 기존 BOX_OFFSET 49.8 s와 0.9 s 차이 | [code/prep_B.py](code/prep_B.py)가 C6가 Zigzag를 만든 방식 그대로(rosbag /imu·/odom, map ICP truth, `rf_txn_B_recal.csv`의 s_PRIMARY) [supplementary_inputs/B.npz](supplementary_inputs) 생성 |

B에는 Paper 1 C6 calibration을 그대로 적용했습니다. B의 기존 결과([c6_polarization_b_c2_20261215](https://github.com/myoungsunk/sionna-resimulation/tree/analysis/awpl-c6-range-error-20261217/research/c6_polarization_b_c2_20261215))는 R2 시작, M5, κ 6.98/7.309 조건이라 숫자가 다릅니다.

**넣지 않은 실측 주행**: R30 c2orig, c2a, c2s, c2t, b_seam055와 12/11 short-route 7개(S1/S2 R18, A1/A2 R19B, A2/C2S/B_SEAM R20). RF transaction 표(`rf_txn_r30_*_v6.csv`)와 reference 궤적(`*_rf_map.csv`)은 저장소에 있지만, odometry·gyro 입력은 commit 1690fb5b의 drive log(rosbag)에서 새로 뽑아야 하고 box 시작점 규칙도 정해져 있지 않습니다. 대부분 몇 분짜리 짧은 주행이라 "길어질 때" 질문에는 Loop·B가 더 직접적입니다. 필요하면 같은 방식으로 추가할 수 있습니다.

## 한계

- 주행 기록은 경로마다 하나입니다. 20 seed는 초기값만 바꾸므로 IQR은 초기값 민감도이고, 주행 반복에 따른 변동이 아닙니다.
- 한 주행 안에서 거리·시간·회전량은 모두 시간에 따라 증가하므로 서로 분리되지 않습니다. Loop와 B는 시간과 signed 회전량의 상관이 −0.995, −0.980이라 gyro bias와 scale factor를 나눠 추정할 수 없습니다([signed_error_fit.csv](results/signed_error_fit.csv)의 `t_rot_*` 열은 Zigzag(상관 0.14)에서만 의미가 있습니다). 주행 간 H0 증가율도 °/m, °/min, °/100° 어느 단위로도 1.7–2.1배 차이가 나서, 이 세 주행만으로 어느 축이 원인인지 말할 수 없습니다.
- H2 시계열은 bin 사이 변동이 커서 직선 기울기는 추세 요약일 뿐입니다.
- 앵커 거리 축은 위 요약의 이유로 H0·H1 해석에 쓰지 않습니다.
- signed_error_fit은 H0에 대해서만 물리적 의미(drift)가 있습니다. H1·H2 행은 참고용입니다.

## 재현

```sh
python -m pip install numpy==2.2.4 pandas==2.2.3 matplotlib
python -B code/run_axes.py      # 9 runs (3 drives × 3 arms), results/
python -B code/plot_axes.py     # figures/
python -B code/run_diag.py      # 필터 내부 진단, results/diag/ (npz는 커밋하지 않음, 약 40 s)
python -B code/summarize_diag.py
python -B code/plot_diag.py     # figures/diag/
# B 입력을 다시 만들 때만 (scipy 필요, LFS pull 된 C6 branch checkout 경로):
python -B code/prep_B.py <checkout of analysis/awpl-c6-range-error-20261217>
```

Linux, Python 3.13, NumPy 2.2.4, pandas 2.2.3에서 실행했습니다. 저장소의 Git LFS 용량이 초과되어 있어서, 이 폴더의 입력 NPZ 3개(합계 약 1.1 MB)는 폴더 안의 `.gitattributes`로 LFS를 끄고 일반 Git 파일로 올렸습니다. 따라서 LFS 없이 clone만 해도 재현됩니다.

## 파일

| 파일 | 내용 |
|---|---|
| [results/binned_heading_rmse.csv](results/binned_heading_rmse.csv) | route × axis × bin: epoch 수, arm별 median, q25, q75, mirror seed 수(bin RMSE > 30°) |
| [results/whole_drive_summary.csv](results/whole_drive_summary.csv) | 전체 구간 heading RMSE와 주행 길이 |
| [results/growth_slopes.csv](results/growth_slopes.csv) | bin median의 직선 기울기, 첫·마지막·최대 bin |
| [results/signed_error_fit.csv](results/signed_error_fit.csv) | signed heading error의 seed별 직선 맞춤(시간, 시간 + 회전량) median |
| results/epochs_{Loop,Zigzag,B}.csv | epoch별 네 축 값과 arm별 seed-median \|error\| |
| (생성만) results/heading_error_{Loop,Zigzag,B}.npz | `run_axes.py --save-errors`로 만드는 epoch × seed signed heading error (deg). 커밋하지 않음 |
| results/diag/diag_epochs_{Loop,Zigzag,B}.csv | epoch별 축 값, range residual, arm별 e_ψ·e_α·e_β·σ_ψ·K_ψ,r·ν_r·보정 누적의 seed median |
| [results/diag/e_beta_split.csv](results/diag/e_beta_split.csv) 외 3개 | e_β 분리 요약, 문턱 민감도, 시간 bin, 일관성·보정 누적 |
| (생성만) results/diag/diag_{route}_{arm}.npz | `run_diag.py`가 만드는 epoch × seed 원자료(38 MB). 커밋하지 않음 |
| [results/receipt.json](results/receipt.json) | 입력 hash, bin 설정, run별 median과 gate hash |
| [SHA256SUMS](SHA256SUMS) | 이 폴더 파일의 SHA-256 |
