# Paper 1 데이터셋 — 중앙 줄 RAW 블록 (H2S-RAWC), 잡음 축 N0/N2 · bias 축 L0/L1/L2

| 항목 | 내용 |
|---|---|
| 결정 | Paper 1 편파 관측 함수는 SWB-RAW-C(중앙 줄 y = 0만 사용)로 둔다 (2026-11-24) |
| 블록 | 중앙 줄 40 station 측정 곡선, ψ 조화 19개 전부, x cubic spline, ∂m/∂y = 0, χ 회전·평균·평활 없음 ([code/sw_block_center.py](code/sw_block_center.py)) |
| R_ss | 중앙 줄 x 열 제외 잔차 평균 제곱, prior ρ bin [0,3),[3,6),[6,10) m; sd 0.028 / 0.136 / 0.885 |
| 필터 | white G0 4상태 (감도 항·시간 상관 없음), 2D NIS gate 9.21, Joseph |
| 거리 채널 | V1과 같음: μ_r = U3, R_rr sd 4.31 / 6.82 / 15.38 cm |
| arm | H0 (DR), H1S (range-only), H2S-RAWC |
| 궤적 / seed | N1, N2, N4, N5; dev 10–29, confirm 70–89 |

## 조건

| 축 | 이름 | gyro ARW | 고정 gyro bias | 필터 |
|---|---|---|---|---|
| 잡음 | N0 (run 폴더 B0) | 0.015 °/√s | 0 | Q 0.015 |
| 잡음 | N2 (run 폴더 L2_GYRO_ARW) | 0.060 °/√s | 0 | Q 0.060 |
| bias | L0 | 0.015 | +0.01 °/s (sensor-v2 DRIFT_LEVELS low) | N0 모델 |
| bias | L1 | 0.015 | +0.05 °/s (mid) | N0 모델 |
| bias | L2 | 0.015 | +0.20 °/s (high, 이전 exp_pb L2와 같은 방식) | N0 모델 |

bias 입력은 N0 입력에 gy += b·dt를 더한 것이다. sensor-v2를 level k, condition='all', slip off, 나머지 drift 항 0으로 직접 생성한 결과와 같다(차이 ≤ 2e-18 rad).

## 결과 (confirm, ALL4, 20 seed 중앙값 heading ° / XY cm)

| 조건 | H0 | H1S | H2S-RAWC | RAWC/H0 XY (UB97.5) | RAWC/H0 heading (UB97.5) |
|---|---|---|---|---|---|
| N0 | 4.69 / 79.3 | 6.07 / 64.4 | 2.12 / 15.2 | 0.20 (0.45) | 0.57 (1.15) |
| N2 | 4.49 / 78.0 | 5.88 / 63.2 | 2.10 / 15.6 | 0.20 (0.43) | 0.54 (0.95) |
| L0 | 3.91 / 75.2 | 6.02 / 64.5 | 2.10 / 15.2 | 0.20 (0.36) | 0.54 (0.86) |
| L1 | 5.58 / 85.7 | 6.18 / 67.6 | 2.03 / 15.1 | 0.17 (0.21) | 0.33 (0.40) |
| L2 | 23.6 / 240.9 | 7.35 / 74.5 | 1.85 / 14.6 | 0.06 (0.06) | 0.09 (0.10) |

- N1은 모든 조건에서 H2S-RAWC 거울해 20/20 seed. N0·L0에서 N1 heading의 DR 대비 우위는 유의하지 않다.
- 0–1 m 관측 잔차 RMSE: RAW-C 0.026, FFD 0.0065 ([metrics/OBS_RESID_HELDOUT.csv.gz](metrics/OBS_RESID_HELDOUT.csv.gz)).

## 재현성

- 이 세션에서 PC 사본으로 replay 환경을 다시 구성했다. `h_ref.swap_env`를 재구성했고, 저장된 SWB-RAW seed별 결과 180개를 정확히 재현해 검증했다.
- H0/H1S의 run별 합은 Snowball v1_replay RES.json과 같다(최대 차이 4e-6). 실행 명령과 입력은 [PAPER1_MANIFEST.json](PAPER1_MANIFEST.json)에 있다.
- 중앙 줄 블록과 5줄 SWB-RAW의 9궤적 비교(N0)는 [../center_only/](../center_only/)에 있다.
