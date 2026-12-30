# 학위논문과 RA-L 논문용 자료 목록 (2026-12-30)

저장소 `myoungsunk/sionna-resimulation`. 표기는 `브랜치 @ commit`.
WCL 본문에서 뺀 자료를 두 용도로 나눴다. 12월 29~30일 패키지는 이 대화에서 내용을 확인했다. 그 이전 브랜치는 브랜치 이름과 이전 작업 기록 기준이고, 이번에 다시 열어 보지 않았다("미열람" 표시).

## 1. 학위논문 (전체 모델: 안테나 → 채널 → 관측 → 추정)

### 1.1 채널과 관측 모델

| 내용 | 위치 |
|---|---|
| Coherency matrix, Stokes 합, total power의 선형 편파도 예측 | `analysis/palo-rt-baseline-pdoa-ekf-20261229 @ 2a6f31a` : `results/stokes_model_vs_rt.csv`, `ADDENDUM_stokes_model.md` |
| First-path 섭동식, 축의 두 정의 | 같은 패키지 `results/stokes_axis_shift_definitions.csv` |
| 정식화 검토 메모 | 같은 패키지 `docs/formalization_review_20261229.md` |
| 회전 정보식과 같은 반경 쌍 검산 | 같은 패키지 `results/rotation_information_p3_pairs.csv` |
| 이론 패키지 전체 (정지·주행 대조, 방향 성분 분리) | `analysis/palo-wcl-theory-20261229 @ 7aaa809` |

### 1.2 안테나 패턴

| 내용 | 위치 |
|---|---|
| 이상 송신원 세 가지의 축 닫힌식과 RT 대조 | `…pdoa-ekf-20261229` : `results/closed_form_axis_vs_rt_p3_*.csv`, `ADDENDUM_axis_bearing.md` |
| 패턴에서 읽은 closed form의 RT·실측 시험 | `analysis/palo-wcl-core-chain-20261230` : `results/pattern_closed_form_vs_rt_and_measured_*.csv` |
| RT의 2ψ 잔차 분해 (LoS, multipath, 1ψ·4ψ) | `…pdoa-ekf-20261229` : `results/rt_p1r5_error_split.csv`, `rt_p1r5_per_sweep.csv` |
| 축 이동의 원인 조사 | `analysis/psi0-axis-cause-20261228 @ 7cadb47` (미열람) |
| 교차편파 기준 RT 대 실측 | `analysis/awpl-rt-vs-meas-xpol-20261213 @ 911d8c1` (미열람) |

### 1.3 Bound와 잔차

| 내용 | 위치 |
|---|---|
| Heading CRLB, K-factor 닫힌 식, joint FIM, 누적 bound, 180° 모호성 | `analysis/palo-wcl-bounds-kappa-20261229 @ 54a6f2d` |
| 상관 길이 기반 κ, 갱신 간격별 재계산 | 같은 패키지 |
| RT 대 실측 잔차 비교 | `…pdoa-ekf-20261229` : `results/rt_vs_measured_residual.csv`, `rt_vs_measured_harmonics.csv` |
| 2 cm 간격의 공간 상관 | 같은 패키지 `results/rt_ideal_2cm_correlation.csv` |
| 거리 오차 모델 | `analysis/awpl-c6-range-error-20261217 @ 1c66685` (미열람) |
| 수신 전력 기준 재보정 | `analysis/awpl-rxlevel-recal-20261213 @ 75b7f65` (미열람) |

### 1.4 환경 일반성

| 내용 | 위치 |
|---|---|
| Office, 1 GHz 대역, 이상 격자 | `…pdoa-ekf-20261229` : `results/rt_ideal_per_station.csv`, `ADDENDUM_ideal_grid.md` |
| RT 원자료 | `data/f6-baseline-compare-rt-20261229 @ 68ba23e` |
| Office 궤적 | `analysis/awpl-office-track2-20261210 @ e355d58` (미열람) |

## 2. RA-L (추정 시스템: 필터, 대조, baseline)

### 2.1 필터와 대조 실험

| 내용 | 위치 |
|---|---|
| 8개 주행, 관측 모델 6종 대조, 요인 분해 | `analysis/palo-wcl-theory-20261229 @ 7aaa809` : `tables/s6_*.csv`, `briefing/paired_by_recording.csv` |
| A~E replay | `analysis/palo-ae-replay-20261229 @ a548dec` (미열람) |
| 원고 필터와 새 κ 재실행 (Loop 3.82°, Zigzag 2.19°) | `analysis/palo-wcl-bounds-kappa-20261229 @ 54a6f2d` |
| 실측 EKF (B, C2), 궤적 시작 기준 재실행 | `analysis/awpl-meas-ekf-bc2-20261211 @ fd350ad` (미열람) |
| 인과 컷오프 배치 | `analysis/f6-causal-dx-fair-stress-20261213 @ 96dc794`, `analysis/f6-causal-dx-review-20261214 @ fbf625d` (미열람) |

### 2.2 Baseline 비교

| 내용 | 위치 |
|---|---|
| PDoA 기반 EKF (문헌 구조와 원고 구조), Loop·Zigzag | `…pdoa-ekf-20261229` : `results/pdoa_ekf_table.csv`, `loop_vs_zigzag_heading_error.png` |
| 회전 불변성과 초기 회전 실험 | 같은 패키지 `results/pdoa_ekf_observability.csv` |
| Dual-LP 대 LP 2소자 위상차, 요소 오차별 | 같은 패키지 `results/rt_p1r5_A_vs_B_error_budget.csv` |
| ZUPT baseline | `analysis/awpl-zupt-baseline-compare-20261210 @ 91bda81` (미열람) |

### 2.3 Calibration 절차

| 내용 | 위치 |
|---|---|
| 적은 station으로의 보정 (3구간, 5 station) | `analysis/awpl-3zone-lut5-20261210 @ beec227` (미열람) |
| Station sweep 식 계수 | `analysis/awpl-station-sweep-eq5-20261209 @ a5b3b7e` (미열람) |
| 시뮬레이션 검증 A1~A6, B0~B6 | `analysis/palo-sim-validation-20261228 @ 588c901` (미열람) |
| 검증 근거 묶음 | `analysis/palo-validation-20261222 @ af7ff52`, `claude/palo-validation-evidence-20261227 @ f0f966a` (미열람) |

## 3. 두 논문 모두에 필요한 추가 작업

- 방위각 방향의 정지 측정(중심선 밖 station sweep): β의 직접 검증.
- 재설치와 다른 공간에서의 보정 유지 검증.
- 실제 제작 안테나의 측정 패턴 확보(현재 closed form 시험은 HFSS 패턴 기준).
- 180° 모호성의 해소 방법.
