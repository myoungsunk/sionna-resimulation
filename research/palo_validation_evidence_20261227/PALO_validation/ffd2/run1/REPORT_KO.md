# 새 FFD 재검증 1차: 0° 재현 (①②③)

2026-12-23. 기준은 [등록 문서](../REGISTRATION_KO.md)와 [계획서](../plan/PALO_FFD_PLAN_KO.md) 그대로다. 정해지지 않은 세부는 주행 자세의 새 FFD 값을 계산하기 전에 [PRERUN_CHOICES_KO.md](PRERUN_CHOICES_KO.md)에 고정했다. 새 경로 추적은 없다.

## 1. 결론

- **FFD를 바꿔도 0° 실측은 재현되지 않는다. G5는 세 조건 모두 미통과다.** 통과한 칸은 A, B, C 모두 여섯 칸 중 한 칸(B 경로의 H1)뿐이다.
- **주 비교(B−A)에서 H2는 세 경로 모두 나빠졌다.** 실측 대비 격차가 Loop 1.80°에서 11.68°, B 3.50°에서 13.98°, Zigzag 4.58°에서 5.18°로 커졌다. "부분 개선"에도 해당하지 않는다.
- **재보정(C)으로도 회복되지 않는다.** C의 H2 격차는 12.82°, 5.16°, 14.95°로 B와 비슷하거나 더 크다.
- **편파 잔차 자체가 커졌다.** s의 RMSE가 Loop 0.232에서 0.284, B 0.205에서 0.309로 늘었다. Zigzag는 구별되지 않는다.
- **다음 단계: 자동 진행 없음.** A, B, C 어느 조건도 각도 탐색으로 넘기지 않는다.
- (사후) **새 FFD의 결과는 태그 장착 방향의 180° 규약에 크게 좌우된다.** 태그를 180° 돌려 놓으면 새 FFD의 잔차와 헤딩 오차가 세 경로 모두 줄어든다. 따라서 위 결과를 "새 FFD가 틀렸다"로 읽기 전에 실물 방향부터 확인해야 한다(5절).

## 2. ① 조건 A의 재현

모두 통과해 다음 단계로 진행했다.

| 검사 | 값 | 기준 | 결과 |
|---|---|---|---|
| 뱅크 sha256 (기존, 새) | 일치 | 매니페스트·sources.json | PASS |
| RT1 H 상대오차 최대 (전체, 직접파) | 3.84e-15, 3.76e-15 | <=1e-10 | PASS |
| RT1 s RMS 차 (저장 H 의 fp_obs) | 2.71e-16, 2.69e-16 | <=1e-4 | PASS |
| RT1 B·Zigzag 자세 수 | 4105 | 4105 | PASS |
| MEASTRAJ H 상대오차, 저장 주행표와 s RMS 차 | 5.99e-14, 2.77e-07 (n=3755) | <=1e-10, <=1e-4 | PASS |
| loop 관측표: 탭·실패 표시, 전력 상대차, s·미분 차 | True, 0.0e+00, 0.0e+00 | 같음, <=1e-10 | PASS |
| bz 관측표: 탭·실패 표시, 전력 상대차, s·미분 차 | True, 0.0e+00, 0.0e+00 | 같음, <=1e-10 | PASS |
| Loop 자세 수 | 4724 | 4724 | PASS |
| 직접파 자세 수 | 8474 | 8474 | PASS |
| B 미대응 | 1건, 필터 처리 시점 안 0건 | 1건, 0건 | PASS |
| G7 자세 수 (시각 대응 합, 기존 표) | 8473, 8473 | 8473 | PASS |
| 껍데기 power(A) = 원본 power, 최대차 dB | 0.0e+00 | <=1e-9 | PASS |
| old 포트 교환 300자세: s 부호, ds 부호, 정보량(ds^2) 최대차 | 0.0e+00, 0.0e+00, 0.0e+00 | <=1e-10 (차분 증폭 포함) | PASS |
| old γ 회전 = ψ+γ: 전력 상대차, s 차 | 5.0e-14, 8.2e-15 | <=1e-12 | PASS |
| new 포트 교환 300자세: s 부호, ds 부호, 정보량(ds^2) 최대차 | 0.0e+00, 0.0e+00, 0.0e+00 | <=1e-10 (차분 증폭 포함) | PASS |
| new γ 회전 = ψ+γ: 전력 상대차, s 차 | 1.4e-14, 6.5e-15 | <=1e-12 | PASS |
| 원본 필터 Loop H0 중앙값, 게이트 해시 | 12.670575, True | 12.670575, 같음 | PASS |
| 원본 필터 Loop H1 중앙값, 게이트 해시 | 40.349830, True | 40.349830, 같음 | PASS |
| 원본 필터 Loop H2 중앙값, 게이트 해시 | 5.361028, True | 5.361028, 같음 | PASS |
| 원본 필터 Zigzag H0 중앙값, 게이트 해시 | 6.506064, True | 6.506064, 같음 | PASS |
| 원본 필터 Zigzag H1 중앙값, 게이트 해시 | 5.332708, True | 5.332708, 같음 | PASS |
| 원본 필터 Zigzag H2 중앙값, 게이트 해시 | 2.031546, True | 2.031546, 같음 | PASS |
| 원본 필터 B H0 중앙값, 게이트 해시 | 5.571916, True | 5.571916, 같음 | PASS |
| 원본 필터 B H1 중앙값, 게이트 해시 | 11.681693, True | 11.681693, 같음 | PASS |
| 원본 필터 B H2 중앙값, 게이트 해시 | 3.788768, True | 3.788768, 같음 | PASS |
| old Loop RT s + 실측 잔차, M0 필터 대 원본 H2 (seed 별 최대차 deg) | 8.2e-14 | <=1e-9 | PASS |
| old Zigzag RT s + 실측 잔차, M0 필터 대 원본 H2 (seed 별 최대차 deg) | 3.6e-15 | <=1e-9 | PASS |
| old B RT s + 실측 잔차, M0 필터 대 원본 H2 (seed 별 최대차 deg) | 2.1e-14 | <=1e-9 | PASS |
| new Loop RT s + 실측 잔차, M0 필터 대 원본 H2 (seed 별 최대차 deg) | 8.0e-14 | <=1e-9 | PASS |
| new Zigzag RT s + 실측 잔차, M0 필터 대 원본 H2 (seed 별 최대차 deg) | 2.2e-15 | <=1e-9 | PASS |
| new B RT s + 실측 잔차, M0 필터 대 원본 H2 (seed 별 최대차 deg) | 2.1e-14 | <=1e-9 | PASS |

- **G1–G6:** 항 선택, 계수, G1–G6의 모든 표(9개 파일)가 기존 `stage4/gen/out`과 바이트 단위로 같다([repro_gates.csv](out/repro_gates.csv)).
- MEASTRAJ 줄은 기존 P0의 s 대조를 되풀이한 것이다. 본 분석에는 앵커 (5.3586, 0.0156) m의 trace만 썼다.
- 필터의 M0 검사는 0°에서 RT 값이 상쇄되는 항등식이다. FFD의 정확도 근거가 아니다.
- **새 뱅크:** 배열 구조, 주파수, 각도, 포트 이름이 기존과 같다. 다른 점은 두 포트의 상대 위상(180°)과 군지연(안테나당 약 0.26 ns 증가)이다. s는 포트별 전력만 쓰므로 보정하지 않았다.
- **새 FFD 계산의 외부 대조:** 다른 작업이 새 FFD로 만든 B·Zigzag H(`RT_Feed_20261223/F6`)에서 구한 s와 최대 2×10⁻¹⁵ 차이이고 탭이 모두 같다. 중복 제거 전 값으로 비교했다.

## 3. ② 같은 위치의 편파 잔차

잔차 = 실측 s − 예측 s. 벽 반사 중복은 전부 제거했다. 구간은 30초 블록 복원추출이며 판정이 아닌 기술 통계다.

| 지표 (기존 → 새) | Loop | Zigzag | B |
|---|---|---|---|
| 비교 시점 수 | 4724 | 1215 | 2534 |
| 평균 잔차 | -0.002 → -0.023 | -0.065 → 0.010 | -0.013 → -0.024 |
| RMSE | 0.232 → 0.284 | 0.312 → 0.316 | 0.205 → 0.309 |
| RMSE 변화 [95%] | +0.052 [+0.010, +0.094] | +0.004 [-0.059, +0.064] | +0.103 [+0.032, +0.173] |
| MAE | 0.157 → 0.211 | 0.235 → 0.250 | 0.139 → 0.234 |
| 오차가 준 시점 비율 | 41% | 42% | 36% |
| 포트 전력차 오차 평균 dB | 0.77 → 0.70 | -0.54 → 0.29 | 0.53 → 1.01 |
| 포트 전력차 오차 RMSE dB | 6.15 → 6.61 | 4.28 → 4.14 | 5.86 → 7.00 |
| 0.3 s 자기상관 | 0.86 → 0.88 | 0.88 → 0.90 | 0.86 → 0.90 |
| 10 s 자기상관 | 0.26 → 0.35 | 0.20 → 0.33 | 0.29 → 0.49 |
| 1/e 시간 s | 7.2 → 9.7 | 7.1 → 8.6 | 7.5 → 14.5 |
| 30 s 블록 편향의 표준편차 | 0.139 → 0.201 | 0.181 → 0.202 | 0.128 → 0.242 |
| 30 s 블록 편향 최대 절댓값 | 0.30 → 0.59 | 0.46 → 0.47 | 0.26 → 0.63 |
| 실측 s 누락률 (전체 슬롯) | 2.0% | 1.0% | 3.4% |
| RT 첫 탭 미검출률 | 0 → 0 | 0 → 0 | 0 → 0 |

![복도 방향 0.25 m 구간별 평균 잔차와 RMSE](out/fig_dx.png)

시간 순서 그림: [Loop](out/fig_Loop.png), [Zigzag](out/fig_Zigzag.png), [B](out/fig_B.png).

| 경로 | 쪽 | 구역 | n | 평균 잔차 | RMSE | 전력차 오차 RMSE dB | 실측 누락 |
|---|---|---|---|---|---|---|---|
| Loop | 오른쪽 | far | 803 | +0.11 → +0.04 | 0.31 → 0.38 | 5.7 → 5.4 | 2.5% |
| Loop | 오른쪽 | mid | 1079 | +0.04 → +0.00 | 0.17 → 0.25 | 6.5 → 7.1 | 2.4% |
| Loop | 오른쪽 | near | 504 | -0.11 → -0.10 | 0.19 → 0.18 | 6.6 → 6.0 | 0.0% |
| Loop | 왼쪽 | far | 776 | +0.04 → -0.19 | 0.31 → 0.40 | 5.6 → 7.4 | 4.2% |
| Loop | 왼쪽 | mid | 1033 | -0.09 → +0.06 | 0.19 → 0.22 | 5.2 → 6.0 | 1.4% |
| Loop | 왼쪽 | near | 529 | -0.07 → -0.03 | 0.18 → 0.15 | 7.9 → 7.5 | 0.0% |
| Zigzag | 오른쪽 | far | 100 | -0.46 → -0.29 | 0.52 → 0.34 | 5.1 → 3.6 | 3.8% |
| Zigzag | 오른쪽 | mid | 268 | +0.10 → +0.16 | 0.34 → 0.42 | 5.1 → 5.8 | 0.4% |
| Zigzag | 오른쪽 | near | 210 | -0.11 → -0.09 | 0.29 → 0.35 | 4.7 → 5.1 | 0.5% |
| Zigzag | 왼쪽 | far | 117 | -0.25 → +0.02 | 0.46 → 0.32 | 6.6 → 3.4 | 4.9% |
| Zigzag | 왼쪽 | mid | 311 | -0.03 → +0.01 | 0.22 → 0.25 | 2.4 → 2.7 | 0.0% |
| Zigzag | 왼쪽 | near | 209 | +0.01 → +0.05 | 0.16 → 0.17 | 2.5 → 2.6 | 0.0% |
| B | 오른쪽 | far | 516 | +0.05 → -0.02 | 0.19 → 0.39 | 4.3 → 6.4 | 5.8% |
| B | 오른쪽 | mid | 322 | +0.08 → +0.10 | 0.14 → 0.17 | 7.3 → 6.1 | 0.9% |
| B | 오른쪽 | near | 170 | -0.11 → -0.09 | 0.17 → 0.16 | 6.4 → 5.4 | 0.0% |
| B | 왼쪽 | far | 553 | +0.01 → -0.24 | 0.28 → 0.46 | 5.0 → 8.1 | 8.1% |
| B | 왼쪽 | mid | 631 | -0.08 → +0.11 | 0.20 → 0.21 | 7.0 → 8.2 | 0.8% |
| B | 왼쪽 | near | 342 | -0.05 → -0.01 | 0.15 → 0.13 | 4.9 → 4.7 | 0.3% |

near는 수평거리 0.8 m 미만, far는 2 m 이상이다.

- **악화는 먼 구간에 몰려 있다.** Loop와 B의 far 네 칸에서 RMSE가 0.19–0.31에서 0.38–0.46으로 늘었다. 실측이 ±0.9 근처인 곳에서 새 FFD의 예측은 0.3–0.7에 머문다.
- **좋아진 곳도 있다.** near 칸 여섯 개 중 네 개에서 RMSE가 조금 줄었고, Zigzag의 far는 0.52에서 0.34, 0.46에서 0.32로 줄었다.
- **시간 상관이 길어졌다.** 30초 블록 편향의 크기도 Loop와 B에서 커졌다. 무작위 잡음보다 자세에 따른 치우침이 늘었다는 뜻이다.
- P5(정지 회전)에서는 새 FFD의 RMSE가 5.2% 줄었다. 그 개선이 이 주행들로는 이어지지 않았다.

탭은 대부분 한 칸 늦어졌다. 군지연 증가와 맞는다. 첫 탭 미검출은 두 FFD 모두 0건이다.

| 탭 이동 (새 − 기존) | Loop | Zigzag | B |
|---|---|---|---|
| +0 | 4.7% | 6.2% | 3.2% |
| +1 | 92.1% | 92.0% | 95.5% |
| +2 | 3.3% | 1.8% | 1.3% |

중복 처리 방식은 결론을 바꾸지 않는다(RMSE).

| 중복 처리 | Loop | Zigzag | B |
|---|---|---|---|
| 전부 제거 (주) | 0.232 → 0.284 | 0.312 → 0.316 | 0.205 → 0.309 |
| 1회 반사만 제거 | 0.233 → 0.284 | 0.312 → 0.316 | 0.205 → 0.309 |
| 제거 전 | 0.233 → 0.283 | 0.312 → 0.317 | 0.205 → 0.311 |

0.25 m 구간별 값은 [resid_dx025.csv](out/resid_dx025.csv), 블록별 편향은 [resid_blocks30.csv](out/resid_blocks30.csv), 시점별 값은 `out/resid_slots.csv.gz`에 있다.

## 4. ③ G1–G6

합성 20벌 × seed 10–29. G5 값은 벌마다 seed 중앙값을 낸 뒤 20벌의 중앙값(°)이다. 격차 감소량은 양수가 개선이다.

#### 판정

| 조건 | 남긴 경로 | G1 표준편차 비 / KS | G2 1/e 비 | G3 누락률 차 %p / 길이 비 | G4 평균 차 cm / 표준편차 비 / 1/e 비 | G5 H1 | G5 H2 | G6 |
|---|---|---|---|---|---|---|---|---|
| A | Loop | 1.06 / 0.096 PASS | 1.22 PASS | +3.0 / 1.44 **FAIL** | +10.9 / 0.85 / 1.48 **FAIL** | 21.65 **FAIL** | 7.16 **FAIL** | PASS |
| A | Zigzag | 1.11 / 0.254 **FAIL** | 0.81 PASS | +0.5 / 1.10 PASS | -11.3 / 1.45 / 0.11 **FAIL** | 3.58 **FAIL** | 6.61 **FAIL** | PASS |
| A | B | 1.30 / 0.054 **FAIL** | 0.81 PASS | +1.2 / 1.37 PASS | -5.1 / 1.06 / 0.92 **FAIL** | 12.75 PASS | 7.29 **FAIL** | PASS |
| B | Loop | 1.12 / 0.086 PASS | 1.06 PASS | -0.0 / 1.09 PASS | +12.8 / 0.86 / 1.90 **FAIL** | 23.93 **FAIL** | 17.04 **FAIL** | PASS |
| B | Zigzag | 1.11 / 0.168 **FAIL** | 0.62 PASS | +0.2 / 1.00 PASS | -11.3 / 1.45 / 0.11 **FAIL** | 3.58 **FAIL** | 7.21 **FAIL** | PASS |
| B | B | 1.12 / 0.078 PASS | 0.44 **FAIL** | -2.0 / 0.89 PASS | -4.9 / 1.06 / 0.86 PASS | 12.95 PASS | 17.77 **FAIL** | PASS |
| C | Loop | 1.32 / 0.059 **FAIL** | 1.39 PASS | +0.7 / 1.10 PASS | +12.3 / 0.85 / 1.74 **FAIL** | 20.85 **FAIL** | 18.18 **FAIL** | PASS |
| C | Zigzag | 1.45 / 0.194 **FAIL** | 1.05 PASS | +0.4 / 1.00 PASS | -11.3 / 1.45 / 0.11 **FAIL** | 3.60 **FAIL** | 7.19 **FAIL** | PASS |
| C | B | 1.22 / 0.060 PASS | 0.48 **FAIL** | -1.7 / 0.88 PASS | -4.9 / 1.06 / 0.86 PASS | 13.00 PASS | 18.74 **FAIL** | PASS |

| 경로 · 필터 | 실측 ° | 허용차 ° | 격차 A | 격차 B | 격차 C | A−B (주) | B−C | A−C | 벌 짝 헤딩 변화 B−A, 중앙값 [95%] |
|---|---|---|---|---|---|---|---|---|---|
| Loop H1 | 40.35 | 6.05 | 18.70 | 16.42 | 19.50 | +2.28 | -3.08 | -0.80 | +0.65 [-2.11, +2.82] |
| Loop H2 | 5.36 | 0.80 | 1.80 | 11.68 | 12.82 | -9.88 | -1.14 | -11.02 | +8.28 [+7.70, +9.91] |
| Zigzag H1 | 5.33 | 0.80 | 1.75 | 1.76 | 1.74 | -0.00 | +0.02 | +0.02 | +0.00 [-0.00, +0.00] |
| Zigzag H2 | 2.03 | 0.50 | 4.58 | 5.18 | 5.16 | -0.60 | +0.02 | -0.58 | +0.47 [+0.26, +1.40] |
| B H1 | 11.68 | 1.75 | 1.06 | 1.27 | 1.32 | -0.21 | -0.04 | -0.25 | +0.02 [-0.12, +0.15] |
| B H2 | 3.79 | 0.57 | 3.50 | 13.98 | 14.95 | -10.48 | -0.97 | -11.45 | +9.54 [+7.72, +11.30] |

#### 누락 보정 대조 (판정 아님)

| 조건 | 남긴 경로 | G1 표준편차 비 / KS | G2 1/e 비 | G3 누락률 차 %p / 길이 비 | G4 평균 차 cm / 표준편차 비 / 1/e 비 | G5 H1 | G5 H2 | G6 |
|---|---|---|---|---|---|---|---|---|
| A_mc | Loop | 1.06 / 0.097 PASS | 1.22 PASS | +1.1 / 1.46 PASS | +10.9 / 0.85 / 1.53 **FAIL** | 22.60 **FAIL** | 6.99 **FAIL** | PASS |
| A_mc | Zigzag | 1.11 / 0.254 **FAIL** | 0.81 PASS | +0.5 / 1.10 PASS | -11.3 / 1.45 / 0.11 **FAIL** | 3.58 **FAIL** | 6.61 **FAIL** | PASS |
| A_mc | B | 1.29 / 0.055 **FAIL** | 0.77 PASS | -0.7 / 1.60 PASS | -5.0 / 1.06 / 0.87 **FAIL** | 12.72 PASS | 7.43 **FAIL** | PASS |
| B_mc | Loop | 1.12 / 0.086 PASS | 1.05 PASS | -0.8 / 1.05 PASS | +12.8 / 0.86 / 1.84 **FAIL** | 23.85 **FAIL** | 16.95 **FAIL** | PASS |
| B_mc | Zigzag | 1.11 / 0.168 **FAIL** | 0.63 PASS | +0.2 / 1.00 PASS | -11.3 / 1.45 / 0.11 **FAIL** | 3.58 **FAIL** | 7.21 **FAIL** | PASS |
| B_mc | B | 1.12 / 0.078 PASS | 0.44 **FAIL** | -2.7 / 0.84 **FAIL** | -4.9 / 1.06 / 0.84 PASS | 13.05 PASS | 17.68 **FAIL** | PASS |
| C_mc | Loop | 1.32 / 0.059 **FAIL** | 1.37 PASS | +1.1 / 1.13 PASS | +12.3 / 0.85 / 1.75 **FAIL** | 20.83 **FAIL** | 18.20 **FAIL** | PASS |
| C_mc | Zigzag | 1.45 / 0.193 **FAIL** | 1.04 PASS | +0.7 / 1.00 PASS | -11.3 / 1.45 / 0.11 **FAIL** | 3.59 **FAIL** | 7.19 **FAIL** | PASS |
| C_mc | B | 1.22 / 0.060 PASS | 0.48 **FAIL** | -1.3 / 0.89 PASS | -4.9 / 1.06 / 0.86 PASS | 13.02 PASS | 18.73 **FAIL** | PASS |

| 경로 · 필터 | 실측 ° | 허용차 ° | 격차 A | 격차 B | 격차 C | A−B (주) | B−C | A−C | 벌 짝 헤딩 변화 B−A, 중앙값 [95%] |
|---|---|---|---|---|---|---|---|---|---|
| Loop H1 | 40.35 | 6.05 | 17.75 | 16.50 | 19.52 | +1.26 | -3.03 | -1.77 | -0.01 [-2.58, +2.94] |
| Loop H2 | 5.36 | 0.80 | 1.63 | 11.59 | 12.83 | -9.96 | -1.25 | -11.20 | +8.42 [+7.74, +9.96] |
| Zigzag H1 | 5.33 | 0.80 | 1.75 | 1.75 | 1.75 | +0.00 | +0.00 | +0.01 | -0.00 [-0.00, +0.00] |
| Zigzag H2 | 2.03 | 0.50 | 4.58 | 5.18 | 5.16 | -0.60 | +0.02 | -0.58 | +0.47 [+0.26, +1.40] |
| B H1 | 11.68 | 1.75 | 1.04 | 1.36 | 1.33 | -0.32 | +0.03 | -0.30 | +0.01 [-0.16, +0.10] |
| B H2 | 3.79 | 0.57 | 3.64 | 13.90 | 14.94 | -10.26 | -1.05 | -11.30 | +9.60 [+7.46, +11.34] |

#### 교체 대조

| 경로 | 조건 | H2 합성 | H2 거리만 실측 | H2 편파만 실측 | H2 둘 다 실측 | H1 합성 | H1 둘 다 실측 |
|---|---|---|---|---|---|---|---|
| Loop | A | 7.16 (실패) | 7.35 (실패) | 6.25 (실패) | 5.37 (통과) | 21.65 (실패) | 40.44 (통과) |
| Loop | B | 17.04 (실패) | 17.02 (실패) | 6.53 (실패) | 5.37 (통과) | 23.93 (실패) | 40.44 (통과) |
| Loop | C | 18.18 (실패) | 18.30 (실패) | 6.49 (실패) | 5.37 (통과) | 20.85 (실패) | 40.44 (통과) |
| Zigzag | A | 6.61 (실패) | 6.54 (실패) | 2.08 (통과) | 2.04 (통과) | 3.58 (실패) | 5.33 (통과) |
| Zigzag | B | 7.21 (실패) | 7.23 (실패) | 2.08 (통과) | 2.04 (통과) | 3.58 (실패) | 5.33 (통과) |
| Zigzag | C | 7.19 (실패) | 7.22 (실패) | 2.08 (통과) | 2.04 (통과) | 3.60 (실패) | 5.33 (통과) |
| B | A | 7.29 (실패) | 7.68 (실패) | 3.98 (통과) | 3.80 (통과) | 12.75 (통과) | 11.68 (통과) |
| B | B | 17.77 (실패) | 17.61 (실패) | 3.96 (통과) | 3.80 (통과) | 12.95 (통과) | 11.68 (통과) |
| B | C | 18.74 (실패) | 18.49 (실패) | 3.96 (통과) | 3.80 (통과) | 13.00 (통과) | 11.68 (통과) |

#### 조건별 요약

- A: G5 통과 칸 1/6, 세 분할 모두 통과 G2, G6
- B: G5 통과 칸 1/6, 세 분할 모두 통과 G3, G6
- C: G5 통과 칸 1/6, 세 분할 모두 통과 G3, G6
- A_mc: G5 통과 칸 1/6, 세 분할 모두 통과 G2, G3, G6
- B_mc: G5 통과 칸 1/6, 세 분할 모두 통과 G6
- C_mc: G5 통과 칸 1/6, 세 분할 모두 통과 G3, G6

- **B에서 나아진 항목:** Loop의 G3와 B 경로의 G1, G4가 통과로 바뀌었다. B 경로의 G4는 −5.1 cm에서 −4.9 cm로 경계를 살짝 넘은 것이다. 반대로 B 경로의 G2는 실패로 바뀌었다. 생성기 잔차의 상관은 그대로인데 새 FFD의 실측 잔차 상관이 길어졌기 때문이다.
- **H1은 FFD를 거의 타지 않는다.** H1은 편파를 쓰지 않고, FFD는 누락 여부와 Loop의 전력별 거리 편향으로만 들어간다. Loop H1의 격차 감소 2.28°는 짝지은 벌 비교에서 구간이 0을 포함한다.
- **편파만 실측으로 바꾸면** 세 조건 모두 Zigzag와 B가 통과하고 Loop는 실패한다. **거리만 실측으로 바꾸면** 세 조건, 세 경로 모두 실패한다. H2의 악화는 편파 쪽에서 온다.
- C의 항 선택은 Zigzag 분할만 P4에서 P3으로 바뀌었다. 포트 편향은 A의 −6.2~−6.9 dB에서 C의 −7.2~−8.6 dB로 커졌다.
- 누락 보정을 켜도 G5의 여섯 칸 판정은 바뀌지 않는다. B_mc는 A에서 맞춘 절편(B 분할은 탐색 하한 −8)을 그대로 쓴 값이다.

### 다음 단계 진행 여부

| 조건 | G5 여섯 칸 | 계획서 기준 |
|---|---|---|
| A 기존 재현 | 1/6 통과 | 자동 진행 없음 |
| B FFD만 교체 | 1/6 통과 | 자동 진행 없음 |
| C 재보정 | 1/6 통과 | 자동 진행 없음 |

"G5만 통과"가 아니므로 가정별 탐색용으로도 넘기지 않는다.

## 5. 사후 진단 (판정에 쓰지 않음)

결과를 본 뒤 추가했다. 급전망은 패치 한쪽에 치우쳐 있어 새 패턴의 180° 회전 대칭을 깬다. 기존 FFD에서는 태그를 180° 돌려도 s RMSE가 0.03 안에서만 변해 방향이 틀렸어도 드러나기 어렵다. 앵커를 돌리면 기존 FFD도 나빠진다. 그래서 앵커와 태그를 각각 180° 돌린 네 조합을 계산했다. 헤딩은 실측 거리에 **잡음 없는** RT의 s를 넣은 H2의 중앙값이다.

| FFD | 앵커 | 태그 | RMSE Loop | RMSE Zigzag | RMSE B | H2 Loop ° | H2 Zigzag ° | H2 B ° |
|---|---|---|---|---|---|---|---|---|
| 기존 | 0° | 0° | 0.232 | 0.312 | 0.205 | 4.0 | 5.2 | 4.2 |
| 기존 | 0° | 180° | 0.225 | 0.311 | 0.230 | 2.9 | 5.8 | 2.7 |
| 기존 | 180° | 0° | 0.271 | 0.479 | 0.265 | 6.5 | 12.0 | 8.1 |
| 기존 | 180° | 180° | 0.286 | 0.381 | 0.280 | 8.4 | 8.3 | 9.4 |
| 새 | 0° | 0° | 0.284 | 0.316 | 0.309 | 11.8 | 6.8 | 11.9 |
| 새 | 0° | 180° | 0.249 | 0.287 | 0.264 | 4.2 | 5.3 | 5.3 |
| 새 | 180° | 0° | 0.313 | 0.411 | 0.315 | 13.5 | 10.0 | 12.6 |
| 새 | 180° | 180° | 0.295 | 0.342 | 0.271 | 9.5 | 8.1 | 9.8 |

- 잡음 없이도 현재 규약(0°, 0°)의 새 FFD는 H2가 Loop 11.8°, B 11.9°다. 악화는 생성기 잡음이 아니라 **예측된 s의 치우침**에서 온다.
- 태그만 180° 돌리면 새 FFD의 H2가 Loop 4.2°, B 5.3°로 내려가고 s RMSE도 세 경로 모두 준다. 그래도 Loop와 B의 RMSE는 기존 FFD보다 크다.
- **방향을 정한 것은 아니다.** 같은 주행 자료로 네 조합을 비교했으므로 가장 좋은 조합을 고르면 과적합이다. 실물 급전 방향(커넥터 쪽)이 HFSS +x 방향과 어떻게 놓였는지 사진이나 도면으로 확인해야 한다. 태그가 돌아가 있다고 확인되면 B를 새로 등록해 다시 돌려야 한다.

## 6. 확인하지 못한 것

- 앵커와 태그의 실물 급전 방향, 실제 배선의 포트 대응. 5절처럼 결과를 크게 바꿀 수 있다.
- 새 FFD와 기존 FFD의 차이 가운데 급전망, 기판 치수, 포트 기준면이 각각 얼마를 차지하는지.
- HFSS 모델의 동박·코어 두께가 실물과 같은지(FFD README에 불일치가 적혀 있다).
- 로봇 본체 산란, 가림, 회절. 장면에 없다.
- 세 경로는 이미 후보 탐색에 쓴 개발 자료다. 합성 벌과 seed는 독립 주행이 아니다.
- 난수 묶음은 기존과 같은 20벌 하나만 썼다. B 경로의 G4처럼 경계에 붙은 판정은 다른 난수에서 바뀔 수 있다.
- 독립 검토는 받지 않았다. 이 보고서는 계산 완료와 자체 점검까지다.

## 7. 실행 기록

환경: Windows 11, `stage0/venv`(Python 3.13.15, numpy 2.3.5, scipy 1.17.0, pandas 2.2.3), 로컬 CPU 16스레드. 그림만 시스템 Python(matplotlib 3.11.1)으로 그렸다. 서버는 쓰지 않았다. `evalg.py`, `select_terms.py`, `holdout.py`는 기존과 해시가 같은 사본이고, `gen.py`는 원문을 메모리에서 읽어 산출 폴더, 전력 출처, 맞춤 조건만 바꾼다.

재현: `scripts/go1.sh`(관측, 재현 검사), `scripts/go2.sh`(G1–G6, A가 원본과 다르면 멈춤), `resid2.py`, `fig.py`, `agg.py`, 사후 `posthoc_flip.py`, `posthoc_clean.py`.

종료 코드가 0이 아닌 두 건은 내 검사 스크립트 문제였다. `repro` 첫 실행은 저장된 H의 축을 잘못 넘겨 중단됐고(로그 `log/repro_try1_axisbug.txt`), `crossF6` 첫 실행은 PASS를 출력했으나 종료 코드 형식이 잘못됐다. 둘 다 고쳐 다시 돌렸다.

```
2026-12-23T17:55:42+09:00 START obs_old: PALO_BANK=old PALO_COND= ../../stage0/venv/Scripts/python.exe -B scripts/obs.py
2026-12-23T17:57:57+09:00 END obs_old exit 0
2026-12-23T17:57:57+09:00 START obs_new: PALO_BANK=new PALO_COND= ../../stage0/venv/Scripts/python.exe -B scripts/obs.py
2026-12-23T17:58:50+09:00 END obs_new exit 0
2026-12-23T17:58:50+09:00 START repro: PALO_BANK=old PALO_COND=A ../../stage0/venv/Scripts/python.exe -B scripts/repro.py
2026-12-23T17:58:59+09:00 END repro exit 1
2026-12-23T17:58:59+09:00 START sha_rt1: PALO_BANK= PALO_COND= ../../stage0/venv/Scripts/python.exe -B ../../stage2/post/scripts/sha_inputs.py rt1
2026-12-23T17:59:01+09:00 END sha_rt1 exit 0
2026-12-23T17:59:01+09:00 START sha_loop: PALO_BANK= PALO_COND= bash -c cd ../../stage2/loop_rt/trace && sha256sum -c --quiet LOCAL_SHA256SUMS && echo ok $(wc -l < LOCAL_SHA256SUMS)
2026-12-23T17:59:05+09:00 END sha_loop exit 0
2026-12-23T17:59:12+09:00 START repro: PALO_BANK=old PALO_COND=A ../../stage0/venv/Scripts/python.exe -B scripts/repro.py
2026-12-23T18:01:57+09:00 END repro exit 0
2026-12-23T18:02:14+09:00 START resid2: PALO_BANK= PALO_COND= ../../stage0/venv/Scripts/python.exe -B scripts/resid2.py
2026-12-23T18:02:14+09:00 START select_A: PALO_BANK= PALO_COND=A ../../stage0/venv/Scripts/python.exe -B scripts/select_terms.py
2026-12-23T18:02:19+09:00 END resid2 exit 0
2026-12-23T18:02:19+09:00 START fig: PALO_BANK= PALO_COND= python scripts/fig.py
2026-12-23T18:02:25+09:00 END fig exit 0
2026-12-23T18:02:25+09:00 END select_A exit 0
2026-12-23T18:02:25+09:00 START gobs_A: PALO_BANK= PALO_COND=A ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py obs
2026-12-23T18:02:30+09:00 START fig: PALO_BANK= PALO_COND= python scripts/fig.py
2026-12-23T18:02:34+09:00 END gobs_A exit 0
2026-12-23T18:02:34+09:00 START filter_A: PALO_BANK= PALO_COND=A ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py filter
2026-12-23T18:02:35+09:00 END fig exit 0
2026-12-23T18:02:59+09:00 START posthoc_flip: PALO_BANK= PALO_COND= ../../stage0/venv/Scripts/python.exe -B scripts/posthoc_flip.py
2026-12-23T18:03:53+09:00 END filter_A exit 0
2026-12-23T18:03:53+09:00 START cmp_A: PALO_BANK= PALO_COND=A ../../stage0/venv/Scripts/python.exe -B scripts/cmpA.py
2026-12-23T18:03:54+09:00 END cmp_A exit 0
2026-12-23T18:03:54+09:00 START select_C: PALO_BANK= PALO_COND=C ../../stage0/venv/Scripts/python.exe -B scripts/select_terms.py
2026-12-23T18:04:10+09:00 END select_C exit 0
2026-12-23T18:04:10+09:00 START gobs_B: PALO_BANK= PALO_COND=B ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py obs
2026-12-23T18:04:22+09:00 END gobs_B exit 0
2026-12-23T18:04:23+09:00 START gobs_C: PALO_BANK= PALO_COND=C ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py obs
2026-12-23T18:04:35+09:00 END gobs_C exit 0
2026-12-23T18:04:35+09:00 START gobs_A_mc: PALO_BANK= PALO_COND=A_mc ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py obs
2026-12-23T18:04:52+09:00 END gobs_A_mc exit 0
2026-12-23T18:04:52+09:00 START gobs_B_mc: PALO_BANK= PALO_COND=B_mc ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py obs
2026-12-23T18:05:08+09:00 END gobs_B_mc exit 0
2026-12-23T18:05:09+09:00 START gobs_C_mc: PALO_BANK= PALO_COND=C_mc ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py obs
2026-12-23T18:05:25+09:00 END gobs_C_mc exit 0
2026-12-23T18:05:25+09:00 START filter_B: PALO_BANK= PALO_COND=B ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py filter
2026-12-23T18:06:52+09:00 END posthoc_flip exit 0
2026-12-23T18:06:53+09:00 END filter_B exit 0
2026-12-23T18:06:53+09:00 START filter_C: PALO_BANK= PALO_COND=C ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py filter
2026-12-23T18:07:02+09:00 START crossF6: PALO_BANK= PALO_COND= ../../stage0/venv/Scripts/python.exe -B scripts/crossF6.py
2026-12-23T18:07:05+09:00 END crossF6 exit 1
2026-12-23T18:07:41+09:00 START crossF6: PALO_BANK= PALO_COND= ../../stage0/venv/Scripts/python.exe -B scripts/crossF6.py
2026-12-23T18:07:45+09:00 END crossF6 exit 0
2026-12-23T18:07:57+09:00 END filter_C exit 0
2026-12-23T18:07:57+09:00 START filter_A_mc: PALO_BANK= PALO_COND=A_mc ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py filter
2026-12-23T18:09:01+09:00 END filter_A_mc exit 0
2026-12-23T18:09:02+09:00 START filter_B_mc: PALO_BANK= PALO_COND=B_mc ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py filter
2026-12-23T18:10:06+09:00 END filter_B_mc exit 0
2026-12-23T18:10:06+09:00 START filter_C_mc: PALO_BANK= PALO_COND=C_mc ../../stage0/venv/Scripts/python.exe -B scripts/holdout.py filter
2026-12-23T18:11:14+09:00 END filter_C_mc exit 0
2026-12-23T18:11:17+09:00 START agg: PALO_BANK= PALO_COND= ../../stage0/venv/Scripts/python.exe -B scripts/agg.py
2026-12-23T18:11:19+09:00 END agg exit 0
2026-12-23T18:11:39+09:00 START posthoc_flip: PALO_BANK= PALO_COND= ../../stage0/venv/Scripts/python.exe -B scripts/posthoc_flip.py
2026-12-23T18:14:34+09:00 END posthoc_flip exit 0
2026-12-23T18:14:34+09:00 START posthoc_clean: PALO_BANK= PALO_COND= ../../stage0/venv/Scripts/python.exe -B scripts/posthoc_clean.py
2026-12-23T18:15:23+09:00 END posthoc_clean exit 0
```

입력 해시는 [input_sha256.txt](out/input_sha256.txt), 출력과 스크립트 해시는 [sha256.txt](out/sha256.txt)에 있다. 캐시는 FFD 해시별로 `cache/b29ae471_39729fe9`(기존), `cache/f88f80e0_8070ea2e`(새)로 나눴다.
