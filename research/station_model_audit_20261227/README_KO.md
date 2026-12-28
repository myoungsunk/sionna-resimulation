# s와 스테이션 모델이 안 맞는 검증 점검 (2026-12-27)

질문: 합성 s를 실측 스테이션 모델로 해석하거나 그 반대로 돌린 검증이 있는가. 코드와 실행 설정을 읽어 확인했고, EKF는 새로 돌리지 않았다. 기존 결과는 바꾸지 않았다.

**잘못 짝지어 돌려서 결론을 쓸 수 없는 항목은 4개, 일부가 어긋나 보류할 항목은 3개다. Paper 1에서는 찾지 못했다.** 전체 35개 항목 중 21개는 정상, 5개는 의도된 불일치, 2개는 PC에만 있어 확인하지 못했다.

## 1. 철회하거나 보류할 결론

1. **정책 검증 R1·R0 (48경로)와 3개 주행의 합성 관측.** RT 기반 s를 실측 22 station 모델(M4)로 해석했다. "편파가 해롭다(H1 3.38° < fixed 5.17°)"와 turn·both의 이득은 모두 쓸 수 없다. 키트가 station 파일을 해시로 고정해, 어떤 합성 입력을 넣어도 실측 모델이 쓰인다.
2. **Stage 3의 N2 절반.** 반대 방향의 불일치다. N2의 s는 RT(γ) + (실측 − RT(0°))라서 0°에서는 실측 s와 똑같은데, 이것을 RT 모델로 해석한다. 0° 기준값이 8.95/6.12/3.93°(Loop/B/Zigzag, Ma)로 나빠지고(실측 모델이면 5.36/3.79/2.03°), 모든 각도의 이득이 이 기준값에서 계산된다.
   - "네 조합 모두에서 유지 권고인 각도는 없다"와 "양·음 우열이 잡음 가정에 따라 뒤집힌다"는 N2가 있어서 나온 결론이다.
   - 짝이 맞는 N1만 보면 −20 ~ −27.5°가 두 모델 모두에서 "유지 권고"다. 다만 Mb에서는 잡음 10벌 중 2~5벌에서만 그렇게 나와 각도를 고를 근거로는 약하다. 결론은 "각도 없음"이 아니라 "아직 판정할 수 없음"이다.
   - N1만으로도 남는 것: +45°는 Zigzag에서 두 모델 모두 손실(−1.11, −2.31°), 영점 1° 오차의 손실 0.16~1.13°.
3. **Stage 5의 "편파의 설치 수 이득 0칸, 불리 2칸".** 합성 s에는 앵커마다 새로 뽑은 포트 편향이 들어 있는데, 필터 모델에는 그 앵커를 보정한 값이 없다. 편파 쪽만 불리한 비교다.
4. **Stage 4 각도 탐색(±22.5°, +45°).** 실측에서 맞춘 편향과 잔차를 s에만 더하고 RT 모델에는 넣지 않았다. 보고서도 각도 순위를 주장하지 않는다.

Stage 4A의 G5는 "합성이 실측을 대신할 수 있는가"를 보려고 일부러 실측 모델을 쓴 시험이라 그 뜻으로는 유효하다. 편파의 효과를 말하는 근거로는 쓸 수 없다.

원인 분석 P8의 "편파를 더하면 +12.9° 나빠진다"도 실측 s를 보정 없는 직접파 모델로 해석한 결과다. 12-22에 P8b가 이를 밝혀 문장을 "보정하지 않은 모델에서는"으로 이미 고쳤다.

## 2. 그대로 써도 되는 결론

- **Paper 1:** Table I(실측 s + 실측 station), Table II의 RT 열과 Table III의 RT 평균(RT s + 같은 RT의 sweep), IMU 등급 시험(실측 s + 실측 station).
- **정책 검증의 실측 재생:** turn +2.72/+1.45/−0.29°, both +1.37/+0.54/+0.01° (Loop/B/Zigzag). 0° 실주행의 Loop 판정 기준도 실측 재생에서 나온 값이라 영향이 없다.
- 희소 보정, Dual-LP 대 추가 앵커, RMSE 축별 진단, 회전 정보량, AWPL 최종 검증, P8b, 평균 방식·시계 점검.
- 앵커 ±2 m에서 RT와 실측의 s가 다르다는 결과. s끼리 비교한 것이라 station 모델과 무관하다.

## 3. 다시 돌릴 순서

Paper 1에서 다시 돌릴 것은 없다. PALO 결정에 미치는 영향이 큰 순서다.

1. **정책 검증 R0·R1:** 3개 주행과 48경로 (지금 재실행 중).
2. **Stage 3:** 먼저 저장된 N1 결과만으로 판정을 다시 쓴다(실행 필요 없음). 그다음 N2를 0° 모델 = M4, 각도 모델 = M4 + RT 변화분으로 다시 돌린다.
3. **Stage 5:** 앵커별로 보정한 station 모델을 넣어 다시 돌린다.
4. **Stage 4 각도 탐색:** 2번 결과를 보고 필요하면 돌린다.

재실행할 때 맞춰야 할 것 두 가지:

- **편향:** 생성기는 관측 한 벌마다 포트 편향을 새로 뽑는다(gen.py:109). station sweep도 그 벌과 같은 편향으로 만들어야 한다. 순수 RT sweep만 쓰면 편향이 빠진 부분 불일치가 남는다.
- **R_ss:** Stage 3·4·5와 정책 키트는 모두 실측 sweep의 V_s와 κ_s 8.76을 쓴다. station 모델을 RT로 바꾸면 R_ss도 같은 합성 sweep의 held-out 잔차로 다시 구해야 한다.

## 4. 확인하지 못한 것

- 정책 검증 48경로의 실행 결과는 PC에만 있다(`D:\SLAM_bot\research\palo_policy_validation_20261224`). 판정은 키트 코드와 실행 기록으로 했고, 결과 파일은 직접 열지 못했다.
- PALO 재검증(12-24)은 코드와 결과가 PC에만 있다(`D:\SLAM_bot\research\palo_revalidation_20261224`).
- 원인 분석 P8의 보조 시뮬(BLOCK_C)은 입력과 필터 코드가 PC의 `artifacts`에만 있다.
- 범위는 12-21 ~ 27의 검증과 Paper 1에 쓴 12-10 ~ 17의 결과다. 10~11월의 이전 PALO·EKF3 브랜치는 보지 않았다.

## 5. 전체 표

M4 = 실측 26 sweep을 22 station으로 합친 모델, Ma = 같은 식을 RT 중앙선 sweep에 맞춘 모델, Mb = 직접파 2D 모델.


### 결론 불가 (4)

| 검증 | s | station 모델 | R_ss·κ_s | 거리 | 걸린 결론 | 조치 |
|---|---|---|---|---|---|---|
| 정책 검증 R1 (48경로) | 합성: RT 전력 + 다른 실측 주행에서 맞춘 포트 편향·잔차·누락 | 실측 22 station (M4), 해시로 고정 | 실측 sweep | 합성(생성기) | H1 3.38° &lt; fixed 5.17°, turn +1.10°·both +0.38° 이득 | RT station 모델로 재실행 (진행 중). 결과 파일은 PC에만 있음 |
| 정책 검증 R0 (48경로) | RT 전력 그대로 | 실측 22 station (M4) | 실측 sweep | 합성(생성기) | fixed 3.16°, H1 3.35°, turn +0.11° 이득 | 재실행 (진행 중). 결과 파일은 PC에만 있음 |
| 정책 검증 2번: Loop·B·Zigzag 합성 관측, real_range | 합성 (R1과 같음) | 실측 22 station (M4) | 실측 sweep | 합성 또는 실측 | 합성에서 정책 이득이 재현되지 않음 | 재실행 (진행 중). real_s·real_all은 정상 |
| Stage 3, N2 잡음 (Ma·Mb) | RT(γ) + (실측 − RT(0°)). 0°에서는 실측 s와 같음 | RT 중앙선 sweep(Ma) / 직접파(Mb) | 실측 sweep | 실측 | "네 조합 모두에서 유지 권고인 각도 없음", "양·음 우열이 잡음 가정에 따라 뒤집힘" | N2를 빼고 다시 판정한 뒤, 0° 모델을 M4로 맞춘 N2를 재실행 |

### 부분 불일치, 보류 (3)

| 검증 | s | station 모델 | R_ss·κ_s | 거리 | 걸린 결론 | 조치 |
|---|---|---|---|---|---|---|
| Stage 4 각도 탐색 (a) | RT + 다른 주행의 실측 편향·잔차 | RT sweep(Ma) / 직접파(Mb), 편향이 빠져 있음 | 실측 sweep | 합성(생성기) | ±22.5° 가정 의존, +45° "강건한 손실" | station 모델에 같은 편향을 넣어 재실행 |
| Stage 4 각도 탐색 (b)(c) | RT + 같은 주행의 실측 0° 잔차장. 0°에서는 실측 s에 가까움 | RT sweep(Ma) / 직접파(Mb) | 실측 sweep | 합성(생성기) | 위와 같음 | 재실행. 보고서도 각도 순위를 주장하지 않음 |
| Stage 5 다중 앵커 배치 | 생성기 합성, 앵커마다 편향을 새로 뽑음 | 직접파(Mb), 앵커별 편향 보정 없음 | 실측 V_s를 외삽 | 합성(생성기), 필터의 거리 모델과 가까움 | "편파의 설치 수 이득 0칸, 불리 2칸" | 앵커별로 보정한 station 모델로 재실행. 편파 쪽만 불리한 비교 |

### 의도된 불일치 (5)

| 검증 | s | station 모델 | R_ss·κ_s | 거리 | 걸린 결론 | 조치 |
|---|---|---|---|---|---|---|
| 정책 검증 간이 시험 (toy) | 필터의 M4 + N(0, 0.04) | 실측 22 station (M4), s와 같은 모델 | 실측 sweep | 필터의 h_r + N(0, 0.06) | 배관 점검 | 정책 효과의 근거로 쓰지 않음 (자기 모델이라 유리함) |
| Stage 3, M0·N1 | RT 첫 경로 + 백색 잡음 | 실측 22 station (M4) | 실측 sweep | 실측 | 4.26/4.65/4.45° (보고서가 맥락용으로 표시, 판정에 안 씀) | 유지. 인용하지 않음 |
| Stage 4A 생성기 G5 | 합성: RT + 실측 적합 편향·잔차·누락 | 실측 22 station (M4) | 실측 sweep | 합성 / 실측 혼합 | "생성기가 실측 필터 결과를 재현하지 못함" (7.16/6.61/7.29°) | "실측을 대신하지 못한다"는 뜻으로만 유지. 편파가 해롭다는 근거로는 불가. G1~G4·G6·G7은 station 모델을 안 씀 |
| 원인 분석 P8 (P1~P5, SEP) | 실측 CURRENT | 보정 없는 직접파 FFD (L3) | 실측 정지 잔차 | 실측 | "편파를 더하면 6개 시험 주행 평균 +12.9° 나빠짐" | "보정하지 않으면 나빠진다"로만 유지. 12-22에 P8b로 이미 문장을 고침 |
| 원인 분석 P8 무편향 기준 (UNB·SHUF) | 필터의 L3 모델 + 잡음 | 보정 없는 직접파 FFD (L3), s와 같은 모델 | 0.09² 또는 실측 | 실측 | "정보는 부족하지 않다" | 상한값으로만 유지 (자기 모델이라 유리함) |

### 확인 불가 (2)

| 검증 | s | station 모델 | R_ss·κ_s | 거리 | 걸린 결론 | 조치 |
|---|---|---|---|---|---|---|
| 원인 분석 P8 보조 시뮬 (BLOCK_C) | 다른 복도 RT Full | 확인하지 못함 | 확인하지 못함 | 시뮬 | 시뮬에서는 편파가 이득 | 입력과 필터 코드가 PC의 artifacts\EKF3_ROBUST_FUSION_20261013, RA_SWFG_TRACK_B_V3_20261211에만 있음 |
| PALO 재검증 (12-24) | 실측 (보고서 기준). H2 Mb 행은 실측 s + 직접파 모델 | 실측 station 부분집합 (보고서 기준) | Round 9 설정 | 실측, 추가 앵커는 합성 | 0° 보정 축소, 앵커 비교 | 코드와 결과가 PC의 D:\SLAM_bot\research\palo_revalidation_20261224에만 있음 |

### 정상 (21)

| 검증 | s | station 모델 | R_ss·κ_s | 거리 | 걸린 결론 | 조치 |
|---|---|---|---|---|---|---|
| 정책 검증 실측 재생 (Loop·B·Zigzag) | 실측 PRIMARY | 실측 22 station (M4) | 실측 sweep | 실측 | turn +2.72/+1.45/−0.29°, both +1.37/+0.54/+0.01° (Loop/B/Zigzag) | 유지 |
| Stage 3, N1 잡음 (Ma·Mb) | RT 첫 경로 + 백색 잡음 | RT 중앙선 sweep(Ma) / 직접파 2D(Mb) | 실측 sweep (RT 자체 잔차보다 큼) | 실측 | 각도별 손실 | 유지. 잡음 SD가 약 0.70으로 실제 잔차 0.21보다 큼 |
| Stage 0·1·2, Stage 4 도구 점검 | EKF 없음 (직접파 계산, RT 후처리, 산술 점검) | 해당 없음 | 해당 없음 | 해당 없음 | 설계 식, 직접파 유리 각도, RT 관측 생성 | 유지 |
| Paper 1 Table I (Loop·Zigzag) | 실측 PRIMARY | 실측 26 sweep → 22 station (M4) | 실측 sweep | 실측 | H2 5.36° / 2.03° | 유지 |
| Paper 1 Table II RT 열 | RT 첫 경로 + N(0, 0.12) | 같은 RT의 중앙선 sweep | RT LOSO + 0.12² | RT + N(0, 0.07) | B 8.15/38.27/4.83°, C2 10.03/5.52/1.48° | 유지 |
| Paper 1 M5 대 M4 (RT) | RT 첫 경로 | 같은 RT sweep의 M4 / 식 (5) sim 적합 | RT LOSO | RT | M5와 M4 비교 | 유지 |
| Paper 1 Table III RT 6경로 평균 (ZUPT) | RT 첫 경로 + 잡음 | 같은 RT sweep | RT LOSO | RT | ZUPT 대비 비교 | 유지 |
| Paper 1 Table III IMU 등급 | 실측 (자이로에만 잡음 추가) | 실측 station (M4·M5) | 실측 sweep | 실측 | IMU 등급별 RMSE | 유지 |
| 실측 궤적 RT 대 실측 (12-13) | 실측 / RT 각각 | 실측 s에는 실측, RT s에는 RT sweep | 각각의 sweep. κ_s만 실측 공통 | 각각 | 같은 궤적에서 RT 대 실측 비교 | 유지. 올바른 설정의 기준 예 |
| F6 RT 95% 포함률 (12-17) | RT | 실측 모델(RT_as_is)과 RT sweep 모델 둘 다 실행 | 실측 (공통) | RT / 실측 | RT 모델 기준 포함률 70.66%, 88.52% | 유지. RT_as_is 60.13%는 불일치 대조군 |
| Dual-LP 대 추가 앵커 | 실측 (E2는 잡음 추가) | 실측 22 station (M4) | 실측 sweep | A1 실측, 추가 앵커는 필터의 h_r + 잡음 | Dual-LP가 앵커 몇 대에 해당하는지 | 유지. 추가 앵커 거리가 자기 모델이라 거리 앵커 쪽이 유리함 |
| RMSE 축별 진단, 작업점 오차 | 실측 | 실측 22 station (M4) | 실측 sweep | 실측 | 축별 오차, 작업점 오차 | 유지 |
| 회전 정보량 | 실측 / RT 각각 | 실측에는 M4, RT에는 RT sweep, LoS는 FFD | 실측 sweep (공통) | 해당 없음 | 거리·각도별 정보량 | 유지. RT 정보량에도 실측 R_ss를 쓴 점만 주의 |
| 희소 보정 (Loop·Zigzag·6개 주행) | 실측 | 실측 station 부분집합. FFD 기반 모델도 계수는 실측으로 맞춤 | 선택한 station에서 다시 계산 | 실측 | 양 끝 3개 규칙은 보조 기여 | 유지 |
| AWPL 최종 검증 Stage 0~3 | 실측 | 실측 22 station (M4) | 실측 sweep | 실측. "perfect"만 필터의 거리 모델 | 기준 궤적 의존성, Loop H1 악화 원인 | 유지 |
| PC 근거: 평균 방식 A·B, 시계 이동, Loop 거리 원인 | 실측 | 실측 22 station (A는 같은 방식으로 다시 보정) | 실측 sweep | 실측. "perfect"만 필터의 거리 모델 | 평균 방식·시계 영향이 작음 | 유지. LiDAR 약화 시험은 s를 새로 해석하지 않음 |
| 원인 분석 P8b (Table I 재현, 6개 주행) | 실측 PRIMARY | 실측 22 station (M4) | 실측 sweep | 실측 | Table I 재현, 시험 6개 평균에서 DR과 비김(+0.0°) | 유지 |
| 원인 분석 P0~P7 | EKF 없음 (s끼리 비교) | 해당 없음 | 해당 없음 | 해당 없음 | RT 다중경로 0.032, 실측 차이 0.34~0.35 | 유지 |
| 3구역 LUT5, 사무실 Track 2·3 (12-10) | 3구역은 실측 / 사무실은 RT Full + 가상 포트 왜곡 | 실측 sweep에 맞춘 계수 / 같은 왜곡을 넣은 복도 RT | 각각의 검증 잔차 | 사무실 RT | 복도 → 사무실 전이 | 유지. 다른 장소로 옮기는 시험이 목적 |
| F6 causal dx (12-13) | 실측 | 실측 sweep에 맞춘 FFD·LUT5. M0만 보정 없음(대조군) | 실측 정지 LOSO | 실측 | 먼 구간 편파 차단의 이득 | 유지. 앵커 회전 시뮬은 RT s + RT 모델이고 본 실행은 막혀서 하지 않음 |
| LEVEL 재보정 held-out (12-14) | 실측 (보정 방식별) | 같은 보정 방식으로 만든 실측 station | 실측 sweep | 실측 | LEVEL 채택 안 함 | 유지 |

## 6. 근거 코드 위치

브랜치 이름은 myoungsunk/sionna-resimulation 기준이다. 줄마다 해당 코드가 있는지 스크립트로 대조했다.

- **정책 검증 R1 (48경로):** `PALO-policy-kit/policy_replay.py:121`, `PALO-policy-kit/policy_replay.py:46`, `PALO-policy-kit/bridge.py:45`, `research/palo_validation_20261222/stage4/gen/scripts/gen.py:109` (PALO-policy-kit (12-24 zip), analysis/palo-validation-20261222@64173c5)
- **정책 검증 R0 (48경로):** `PALO-policy-kit/policy_replay.py:121`, `PALO-policy-kit/bridge.py:45` (PALO-policy-kit (12-24 zip))
- **정책 검증 2번: Loop·B·Zigzag 합성 관측, real_range:** `PALO-policy-kit/bridge.py:46`, `PALO-policy-kit/policy_replay.py:121` (PALO-policy-kit (12-24 zip))
- **정책 검증 실측 재생 (Loop·B·Zigzag):** `PALO-policy-kit/policy_replay.py:121` (PALO-policy-kit (12-24 zip))
- **정책 검증 간이 시험 (toy):** `PALO-policy-kit/make_routes.py:105`, `PALO-policy-kit/make_routes.py:106` (PALO-policy-kit (12-24 zip))
- **Stage 3, N1 잡음 (Ma·Mb):** `research/palo_validation_20261222/stage3/scripts/common.py:144`, `research/palo_validation_20261222/stage3/scripts/common.py:42`, `research/palo_validation_20261222/stage3/scripts/runs.py:26` (analysis/palo-validation-20261222@64173c5)
- **Stage 3, N2 잡음 (Ma·Mb):** `research/palo_validation_20261222/stage3/scripts/common.py:144`, `research/palo_validation_20261222/stage3/scripts/runs.py:26` (analysis/palo-validation-20261222@64173c5)
- **Stage 3, M0·N1:** `research/palo_validation_20261222/stage3/scripts/runs.py:26` (analysis/palo-validation-20261222@64173c5)
- **Stage 4A 생성기 G5:** `research/palo_validation_20261222/stage4/gen/scripts/holdout.py:15`, `research/palo_validation_20261222/stage4/gen/scripts/holdout.py:19` (analysis/palo-validation-20261222@64173c5)
- **Stage 4 각도 탐색 (a):** `research/palo_validation_20261222/stage4/explore/scripts/explore.py:61`, `research/palo_validation_20261222/stage4/explore/scripts/explore.py:42` (analysis/palo-validation-20261222@64173c5)
- **Stage 4 각도 탐색 (b)(c):** `research/palo_validation_20261222/stage4/explore/scripts/explore.py:42`, `research/palo_validation_20261222/stage4/explore/scripts/explore.py:61` (analysis/palo-validation-20261222@64173c5)
- **Stage 5 다중 앵커 배치:** `research/palo_validation_20261222/stage5/est/scripts/est.py:22`, `research/palo_validation_20261222/stage5/est/scripts/est.py:115`, `research/palo_validation_20261222/stage5/est/scripts/est.py:9` (analysis/palo-validation-20261222@64173c5)
- **Paper 1 Table I (Loop·Zigzag):** `research/awpl_c6_range_error_20261217/code/ekf.py:66`, `research/awpl_c6_range_error_20261217/code/calibrate.py:65` (analysis/awpl-c6-range-error-20261217@1c66685)
- **Paper 1 Table II RT 열:** `research/awpl_swbc_ekf_rss_20261210/swbc_ekf_rss_verify.py:65`, `research/awpl_swbc_ekf_rss_20261210/swbc_ekf_rss_verify.py:88`, `research/awpl_swbc_ekf_rss_20261210/swbc_ekf_rss_verify.py:152` (analysis/awpl-swbc-ekf-rss-20261210@0f52ea7)
- **Paper 1 M5 대 M4 (RT):** `research/awpl_swbc_eq5_ekf_20261210/swbc_eq5_ekf.py:67`, `research/awpl_swbc_eq5_ekf_20261210/swbc_eq5_ekf.py:116` (analysis/awpl-swbc-ekf-rss-20261210@0f52ea7)
- **Paper 1 Table III RT 6경로 평균 (ZUPT):** `research/awpl_zupt_baseline_compare_20261210/zupt_compare_lib.py:48`, `research/awpl_zupt_baseline_compare_20261210/zupt_compare_lib.py:119` (analysis/awpl-zupt-baseline-compare-20261210@91bda81)
- **Paper 1 Table III IMU 등급:** `research/awpl_meas_ekf_bc2_20261211/exp_imu.py:27`, `research/awpl_meas_ekf_bc2_20261211/model.py:10`, `research/awpl_meas_ekf_bc2_20261211/model.py:16` (claude/project-thread-goeicc@a2e46e6)
- **실측 궤적 RT 대 실측 (12-13):** `research/awpl_rt_vs_meas_20261213/meastraj_rt_filter/run_meastraj_filter.py:131`, `research/awpl_rt_vs_meas_20261213/meastraj_rt_filter/run_meastraj_filter.py:86` (analysis/awpl-rt-vs-meas-xpol-20261213@911d8c1)
- **F6 RT 95% 포함률 (12-17):** `research/cir_ekf_v7_coverage_20261217/work/simcov/replay.py:80`, `research/cir_ekf_v7_coverage_20261217/work/simcov/replay.py:83` (analysis/cir-ekf-b-c2-20261215@147a95e)
- **Dual-LP 대 추가 앵커:** `research/awpl_dlp_vs_anchors_20261221/code/run_compare.py:172`, `research/awpl_dlp_vs_anchors_20261221/code/run_compare.py:114` (claude/project-thread-lqgkqi@7a82dd8)
- **RMSE 축별 진단, 작업점 오차:** `research/awpl_heading_rmse_vs_axes_20261221/code/run_diag.py:67`, `research/awpl_heading_rmse_vs_axes_20261221/code/run_diag.py:67` (claude/project-thread-25c1mz@4d93b47, claude/project-thread-nx1y8h@ace6813)
- **회전 정보량:** `research/awpl_rotation_info_20261221/code/rt_drive.py:84`, `research/awpl_rotation_info_20261221/code/rt_drive.py:46` (claude/project-thread-9nxcuw@a0274f1)
- **희소 보정 (Loop·Zigzag·6개 주행):** `research/CLOUD_VALIDATION_20261227/sparse_calibration_20261224/code/calib.py:11`, `research/CLOUD_VALIDATION_20261227/sparse_calibration_20261224/code/other_drives.py:7` (claude/project-thread-3l9a15@54237ef)
- **AWPL 최종 검증 Stage 0~3:** `research/awpl_palo_final_validation_20261222/code/ekf_diag.py:20`, `research/awpl_palo_final_validation_20261222/stage3/stage3.py:45` (claude/project-thread-r715kg@d2bd942)
- **PC 근거: 평균 방식 A·B, 시계 이동, Loop 거리 원인:** `data/awpl-pc-evidence-20261222/02_fusion_fafb13/AVG_MODE_COMPARE_AB_20261222/ab.py:137`, `data/awpl-pc-evidence-20261222/02_fusion_fafb13/LOOP_RANGE_CAUSE_20261222/cause.py:17` (claude/awpl-pc-evidence-20261222@43ff39a)
- **원인 분석 P8 (P1~P5, SEP):** `P8/code/common.py:82`, `P8/code/run_main.py:18` (analysis/pol-heading-causal-20261221@50e5d94)
- **원인 분석 P8 무편향 기준 (UNB·SHUF):** `P8/code/run_main.py:13` (analysis/pol-heading-causal-20261221@50e5d94)
- **원인 분석 P8b (Table I 재현, 6개 주행):** `P8b/code/run_all.py:8`, `P8b/code/awpl.py:70` (analysis/pol-heading-causal-20261221@50e5d94)
- **원인 분석 P0~P7:** `P6/code/residuals.py:47` (analysis/pol-heading-causal-20261221@50e5d94)
- **3구역 LUT5, 사무실 Track 2·3 (12-10):** `research/awpl_3zone_lut5_20261210/run_station_transfer_3zone.py:126`, `research/awpl_office_track2_20261210/run_office_transfer_track2.py:235` (analysis/awpl-office-track2-20261210@e355d58)
- **F6 causal dx (12-13):** `research/f6_causal_dx_fair_stress_20261213/run_measured_ffd_ekf.py:322` (analysis/f6-causal-dx-fair-stress-20261213@96dc794)
- **LEVEL 재보정 held-out (12-14):** `research/awpl_level_recal_heldout_20261214/level_recal.py:137` (claude/project-thread-goeicc@a2e46e6)
