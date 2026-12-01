# FG-V1 검증 정리 보고서 (2026-11-28 ~ 2026-12-01)

- 저장소·브랜치: `myoungsunk/sionna-resimulation`, `research/fg-v1-test-20261128`, 폴더 `research/FG_V1_20261128`
- 목표: single-anchor dual-LP UWB heading (Goal 2)을 factor graph(FG)로 추정하고, integrity(NEES)와 초기 heading 포착을 확보
- 데이터: N1–N6 주행 RT 관측(packet z = RT 값, 추가 잡음 없음), 200-station yaw sweep(RT, 36 yaw), FFD 관측 모델(±45° bank)
- 재현·출처: `REPRO.md`, `MANIFEST.json`(코드·결과 sha256), `DATA_INPUTS.md`(커밋하지 않은 입력)
- 이 보고서의 모든 수치는 아래에 적은 결과 파일에서 가져왔다. 파일이 없는 판단은 "미검증"으로 표시했다.

---

## 0. 요약

1. **현재 최선 구조는 U1A+krig**다. U1A는 range ρ-space bias를 GM 상태로 두는 구조이고, mean은 200-station kriging을 쓴다. Snowball P4 FG의 floor ANEES는 route별 0.92–1.70이고 coverage는 0.977 이상이다. 사전 판정은 A 5/6, M1 통과, M2 불통과, S1·S2 미발동이다.
2. **초기 heading 실패는 상관 처리 문제가 아니다.** 진짜 heading에서 선형화한 batch 감사(Stage C)를 하면, S-E는 초기 구간에서 heading 정보가 충분하다(σ_δ @400 = 0.26–0.61°). 실제 잔차와도 일관되고(|z_proj| ≤ 0.11), −10° 출발도 선형 사후로는 회복된다.
3. **실패 기전은 s(ψ)의 fold(극값) 근처 출발에서 생기는 국소 heading 모호성이다.**
   - N3·N4·N6은 s ≈ −0.97 ~ −0.99에서 출발해 fold가 −2.5 ~ −6.5° 거리에 있다. 실패는 Jacobian 부호가 뒤집히는 쪽(−Δ)에 집중된다.
   - N3의 data cost는 25–50 packet 동안 0°와 −13°(fold 접힌 해)에 극소점이 두 개 있다. 그런데 EKF는 그 사이에 σ를 4.4° → 0.85°로 줄이며 −14.5°로 확정해 버린다.
4. **시도했지만 채택하지 않은 것:**
   - 시작 회전과 adaptive covariance(Stage H)
   - sweep tap-jump 제외 후 회전 재실행
   - kriging 분산을 s 잡음으로 쓰는 R_s(Stage K)
   - mean의 평가 위치·Jacobian 변경(Stage C)
   - 모두 사전 기준을 넘지 못했다.
5. **데이터 이상 발견:** sweep의 late first-path(tap jump) 23행 / 7 station이 있다. station 1.2_0.0에만 7행이 몰려 있고, regime detector는 이 행들을 하나도 잡지 못했다.
6. **다음 후보**는 "모호성이 풀리기 전에 확정하지 않는" 추정이다: 가설 은행(x0와 fold 접힌 해), 초기 window 전역 탐색, 확정 지연. 어떤 방법이든 최종 판정은 실측(TB3)으로 한다(§6).

---

## 1. 배경: FG-V1 구조와 용어

| 항목 | 내용 |
|---|---|
| 상태 | X = (x, y, ψ), odometry factor(rtm), UWB factor [r, s]. μ·R은 예측 pose에서 고정. iSAM2(lag ∞, QR, relinearizeThreshold 1e-3) |
| E 방식 | 상관을 분산 팽창 κ = (1+φ)/(1−φ)로 근사(대각). φ_s = exp(−D·g/L_s), D = 이동거리 |
| A 방식 | 상관을 단위 GM 상태로 증강. 모든 factor가 상태에 선형이라 noRelinKeys로 정확 처리 |
| U0 | 10-station μ, σ_r 4 bin, σ_s(elevation), E 상관, regime HMM, σ_α0 floor |
| U1 / U1A | ρ-space range bias b (σ_b 0.038 m, L2 2.2–3.1 m). U1 = E, U1A = GM 상태 |
| U1A+krig | U1A에 200-station kriging mean 적용 |
| 실패 정의 | heading NEES(floor) > 10.83이 50 packet 이상 연속 (VERIFY_HC_PLAN.md v2) |

---

## 2. 단계별 검증 기록

### 2.1 Stage U: 구조 개선 (U0 → U1 → U1A → U1A+krig)
- **질문:** range 잔차의 공간 bias가 radial NEES 과대(S1)의 원인인가?
- **결과 (P2, 600 run):** 사전 G1(component NEES 1.3)은 2/6 route만 통과했다. 사용자 승인 하에 사후 기준(1.51)을 적용해 5/6으로 계속 진행했다. 이 사실은 `STAGEU_SNOWBALL_MANIFEST_G1_OVERRIDE_20261130T061418Z.json`에 기록돼 있다.
- **P4 결과** (`STAGEU_SUMMARY_neval_B0_P4.json`, commit `1984a3b8`)

| U1A+krig FG (floor) | N1 | N2 | N3 | N4 | N5 | N6 |
|---|---|---|---|---|---|---|
| ANEES | 1.29 | 1.70 | 1.45 | 0.92 | 1.39 | 1.65 |
| coverage | 0.998 | 0.991 | 0.977 | 0.992 | 0.999 | 0.987 |
| heading NEES | 0.10 | 0.66 | **1.78** | 0.28 | 0.17 | 0.74 |
| radial NEES (S1 지표) | 0.62 | 0.65 | 0.71 | 0.37 | 0.82 | 0.62 |

- **판정:** A 5/6(N3가 heading NEES로 불통과), M1 통과, M2(yaw 정확도) 불통과, S1·S2 미발동.
- **의미:** U1A가 range S1 문제를 해결했다. 남은 문제는 heading 쪽(N3, 초기 포착, 정상 상태 yaw 정확도)이다.

### 2.2 상관 존재 확인 (GitHub Actions)
- 결과는 `results/corr_check/`에 있다(Actions run 46366886053, 로컬 재현으로 줄 단위 대조).
- s 오차는 (위치, yaw)의 장(field)이다.
  - static sweep 기준: L_pos 0.366 m, L_ψ 0.236 rad (`STAGEV_S_LENGTHS.json` S)
  - drive 기준 길이는 fold별로 따로 있다.
- 재방문 쌍의 상관은 mean 기준에 따라 크게 다르다(10-station 0.56–0.67, 200-station kriging 0.17–0.21; T3). "s에는 지속 bias가 없다"는 초기 판단은 정정됐다(§4).

### 2.3 S-all (200-station 잔차로 σ·κ 재적합)
EKF screen 결과다(`results/stageS/ekf_screen_*.json`, ANEES median).

| | N1 | N2 | N3 | N4 | N5 | N6 |
|---|---|---|---|---|---|---|
| S-all | 9.76 | 3.96 | 1.55 | 2.11 | 1.62 | 3.23 |
| S-all-Ad | 13.39 | 16.51 | 9.94 | 17.18 | 13.51 | 29.49 |
| U1A+krig | 3.80 | 1.87 | 1.13 | 0.89 | 1.46 | 1.46 |

**판정:** S-all은 과신이다. U1A의 분산 구조를 유지하고 mean만 바꾸는 쪽(U1A+krig)이 낫다.

### 2.4 VERIFY-HC-001 (Stage V): 초기 heading 포착과 상관 구조
가설 판정은 `STAGEV_SUMMARY.json`, 편차 기록은 `STAGEV_DEVIATION_V0_H5_20261130.json`에 있다.

| 가설 | 판정 |
|---|---|
| H1 관측성 vs 오차장 | 혼재: N3 s10 −10°, N6 s10 −15°, N3 s14는 e_s를 제거해도 실패(관측성 쪽). 나머지 4건은 e_s 장이 필요 |
| H2 상관 구조가 원인 | 지지 안 됨 |
| H3a / H3b | H3a false / H3b 미결정 (S-Ad 미실행) |
| H5 정확한 GM 처리가 G1 통과 | 실패. 사용자 결정(2026-11-30 23:28 KST)으로 V1–V3는 S-white·S-E로 제한해 진행. 사후 임계값 변경 없음 |
| H6 P0 | false |
| H7 mirror 포착 | 907 trace 중 3.4% |

V1의 조밀한 Δ grid에서 실패한 Δ 목록이다(`STAGEV_SUMMARY_V1.json`, S-E).

| route | EKF, P0 5° | EKF, P0 15° | FG, P0 5° | FG, P0 15° |
|---|---|---|---|---|
| N1 | −15, +10, +12.5, +15 | −15, +10, +12.5, +15 | – | – |
| N3 | −15, −12.5, −10 | – | −15, −12.5, −10 | – |
| N4 | −15, +15 | – | −15, +15 | – |
| N6 | −15, −12.5 | −15, −12.5 | −15 | – |
| N2, N5 | – | – | – | – |

- **FG + P0 15°는 실패가 0건이다.** 다만 정확도 비용이 있다(N4 Δ0 yaw 1.48 → 3.51°, Stage V 기록).
- s 상태 증강의 대수 자체는 단위시험으로 확인했다(`results/stageV/TEST_FGV_UNITS.log`, commit `ebd65fbd`).

### 2.5 Stage H: 시작 회전(1번)과 adaptive covariance(3번)
EKF, U1A+krig, 출발 station은 kriging에서 제외, 6 route × 8 case.

| variant (실패 13건 기준) | 고침 | 새로 실패 | Δ0 yaw 배율 | Δ0 ANEES |
|---|---|---|---|---|
| rot (S-E 그대로) | 6 | 0 | 0.95 | 1.01 |
| adapt | 1 | 1 | 1.00 | 0.94 |
| rot + adapt | 8 | 0 | 0.95 | 1.01 |
| rot + yaw 상관(회전 구간) | 12 | 9 | 3.09 | 3.91 |

출처는 `results/stageH/STAGEH_SUMMARY_screen.md`, commit `aaf92f39`.

- **S-E 회전은 정보가 거의 없다.** 제자리 회전에서는 φ_s가 0.99, κ가 199가 된다.
- **yaw 상관을 넣으면 출발점 잔차장이 바이어스를 만든다.** Δ0 회전 직후 먼 출발점 N2·N5·N6에서 heading σ는 1.7–2.6°인데 실제 오차는 6.4–10.8°로, z가 3.7–4.2다. N3·N4는 z가 2.5·2.0이다.
- **tap jump 발견:** station 1.2_0.0의 e_s rms 0.68은 200 station 중 최대다. 36 yaw 중 7개에서 first-path tap이 57–62 대신 74–75로 잡혔다(e_r 2.5–2.7 m, |e_s| 1.3–1.6). 이를 빼면 rms는 0.24다.
- **jump 제외 재실행** (`--jump drop`, oracle 검출; `STAGEH_SUMMARY_jdrop.md`, commit `0a676651`)

| variant (기준 base+jdrop, 실패 12건) | 고침 | 새로 실패 | Δ0 yaw 배율 | Δ0 ANEES |
|---|---|---|---|---|
| rot | 5 | 0 | 1.01 | 1.02 |
| rot + yaw 상관 | 11 | 2 | 1.99 | 2.40 |

**판정:** 피해는 크게 줄었지만 Δ0 정확도 비용이 1.99배로 사전 기준(≤ 1.25)을 넘는다. N5(jump 없음)에도 +6.4° 회전 바이어스가 남는다. 채택하지 않는다.

### 2.6 Stage K: kriging 분산을 s 잡음으로 (R_s = c·var_krig·κ)
LORO 보정 결과다(`STAGEK_CALIB.json`, drive RT 잔차, 평균 z² = 1이면 정확).

| 모델 | 전체 평균 z² | 분산 5분위별 평균 z² | 판정 |
|---|---|---|---|
| 현재 σ_s,geo² | 0.58 | 0.40–0.88 | 보수적 |
| c·var_krig | 1.03 | 0.55–1.48 | 사전 기준 통과 |

EKF screen 결과다(`STAGEH_SUMMARY_kvar.md`, 기준 base+jdrop).

| variant | 고침 | 새로 실패 | Δ0 yaw 배율 | 전체 yaw RMSE median |
|---|---|---|---|---|
| base + kvar | 2 | 3 | 1.15 | 2.11° (기준 2.84°) |
| rot + kvar | 5 | 2 | 0.86 | 1.69° |
| rot + yaw 상관 + kvar | 9 | 17 | 2.67 | 2.36° |

- **판정:** 초기 heading 대책이 아니다.
- 출발 60 packet에서 실제 잔차² / 현재 R_s는 N3 0.06, N4 0.56, N6 0.31이다. 즉 현재 R_s가 이미 실제보다 크다. 따라서 "R_s 과소로 인한 과신"이라는 가설은 기각한다.
- kvar는 정상 상태 정확도 개선 후보로 분리한다. FG·전체 route 검증은 미실행이다.

### 2.7 Stage C: 상관 처리 감사와 fold 기전
**선형 batch 감사** (`STAGEC_AUDIT.json`): filter와 같은 provider 공분산을 쓰고 U1A range GM을 포함했다. 진짜 pose에서 선형화했다.

| S-E | N1 | N2 | N3 | N4 | N5 | N6 |
|---|---|---|---|---|---|---|
| σ_δ @100 (°) | 0.57 | 1.47 | 0.77 | 4.64 | 1.14 | 2.32 |
| σ_δ @400 (°) | 0.50 | 0.32 | 0.44 | 0.61 | 0.26 | 0.55 |
| z_proj @400 | −0.07 | −0.11 | 0.08 | −0.02 | 0.06 | −0.04 |
| −10° 출발 선형 사후 오차 @400 (°) | 0.13 | −0.35 | −0.08 | −0.19 | −0.13 | −0.38 |

사전 기준(|z| ≤ 2, N = 400)으로 일관성을 판정하면 S-E와 S-Ag-S는 통과, S-white와 S-Ag-L은 탈락이다.

**fold 위치** (FFD, 출발 pose)

| route | s(출발) | fold | 부호가 뒤집히는 쪽 | V1 실패 쪽 (S-E) |
|---|---|---|---|---|
| N1 | −0.906 | +3.5° | +Δ | +10, +12.5, +15 (그리고 −15) |
| N2 | −0.993 | −2.5° | −Δ | 없음 |
| N3 | −0.968 | −6.5° | −Δ | −10, −12.5, −15 |
| N4 | −0.994 | −2.5° | −Δ | −15 (그리고 +15) |
| N5 | −0.752 | +9.0° | +Δ | 없음 |
| N6 | −0.994 | −2.5° | −Δ | −12.5, −15 |

**비선형 data cost 프로파일** (S-E, Δp = 0으로 고정, 각 시점의 극소점)
- N3: 25 packet {−13°, −0.5°}, 50 packet {−13°, 0°}, 100 packet {0°}
- N6: −5 → −6.5 → {−10, −3.5} → −0.5°
- N4: 1.5 → {−10.5, 5} → 2.5 → −1.5°

**EKF가 실제로 한 일 (N3, −10° 출발):** heading 오차는 −9.8°(k=0) → −14.5°(k=50) → −12.1°(k=100)로 갔고, σ는 4.43° → 1.80° → 0.85°로 줄었다.

**배제한 후보 (`results/stageC/`, EKF)**

| 시험 | 결과 |
|---|---|
| μ를 참 pose에서 계산 | N3 −10° 실패 |
| μ 제거 | N3 −10° 실패 |
| μ의 pose Jacobian을 H에 추가 | N3 −10°만 통과. N3 −15°, N4 −15°, N6 −12.5/−15°, N1 −15°는 실패 |

**결론**
- 실패는 상관 처리가 아니라 비선형 관측(fold)에서 나온다. 데이터가 두 해를 가르기 전에 단일 Gaussian으로 확정하는 것이 원인이다.
- 이는 H1에서 "e_s를 제거해도 실패"한 사례(관측성 쪽)와도 맞는다.

---

## 3. 회의 결정 사항

| 날짜 (KST) | 결정 |
|---|---|
| 11-29 | 반례 arm은 성공 구조가 나온 뒤에 돌린다. 빠른 검증(로컬 EKF screen)을 먼저 하고, FG는 후보에만 쓴다. 무거운 실행은 Snowball, 빠른 분석은 GitHub Actions로 한다 |
| 11-29 | 방법은 "그냥 적용"하지 않고, 구체적이고 적절한 적용 방식을 정해서 쓴다 |
| 11-30 | P2에서 G1 사후 기준 1.51 적용(사용자 승인, 기록 파일 있음) |
| 11-30 23:28 | V0 H5 실패 후 V1–V3를 S-white·S-E로 제한해 진행. 임계값 변경 없음 |
| 12-01 | 1번(회전)과 3번(adaptive)을 시험 → 미채택. (a) jump 제외 재실행과 (b) kvar를 병행 → 둘 다 초기 heading 대책 아님 |
| 12-01 | 상관 처리 논의를 재개해 검증 → 상관은 초기 heading의 주요 원인이 아님. 실측 검증을 검토 사항에 추가 |

---

## 4. 정정 이력 (분석 과정에서 Claude가 틀렸던 판단)

| 처음 주장 | 정정 | 근거 |
|---|---|---|
| s에는 range 같은 지속 공간 bias가 없다 | s는 (위치, yaw)의 장이다. 0.05–0.5 m 거리, |Δψ| ≤ 5°로 재방문한 쌍의 상관은 10-station mean 기준 0.56–0.67이다(판정은 route 수 부족). 200-station kriging mean 기준으로는 0.17–0.21로 떨어진다 | `corr_check/CORR_CHECK.json` T3, `STAGEV_S_LENGTHS.json` |
| P0가 generator와 맞지 않는다 | P0 5°는 generator와 일치한다. seed 14는 2.7σ tail draw | Stage V 기록 |
| FG가 seed 14를 고칠 것이다 | FG도 실패했다(P0 5°) | `STAGEV_SUMMARY_V1.json` |
| 회전 바이어스의 "부호가 반대" | 출력 코드가 −δ를 찍은 실수. 바로잡으면 6/6 일치 | 대화 기록 |
| 회전 후 "확신을 갖고 받아들인다"(계산 없이 주장) | 사후 계산으로 z 2–4 확인 | 대화 기록 |
| 1.2_0.0의 큰 잔차는 multipath다 | first-path 검출 jump 7행 때문. 이를 빼면 0.24 | 이번 조사 |
| 원인은 R_s(국소 분산)의 과소평가 | 출발 구간에서 R_s는 이미 과대. 원인은 fold 비선형 | `STAGEK_CALIB.json`, `STAGEC_AUDIT.json` |
| N1 실패는 fold로 설명되지 않는다 | V1 조밀 grid에서 N1 실패는 주로 +Δ(fold 쪽). −15°만 예외 | `STAGEV_SUMMARY_V1.json` |

**실행 결함:** Stage H 재실행 job 목록의 줄 끝 공백 때문에 `xargs -L1`이 줄을 합쳤다. 의도한 run 약 190개가 빠졌고, 공백 제거 후 다시 채웠다. 의도하지 않은 12 run은 저장하지 않았다.

---

## 5. 미해결 사항과 위험

- 가설 은행 등 "확정 지연" 방식은 아직 시험하지 않았다.
- Stage C의 선형·프로파일 분석은 odometry 잡음을 뺐고, 프로파일은 Δp = 0으로 고정했다. Stage H/K/C는 seed 10(그리고 seed 14·15 자연 x0)만 썼다.
- N1의 −15° 실패와 N4의 +15° 실패는 fold 쪽이 아니다. 원인은 미확인이다.
- odometry의 체계적 성분(300-step 합 분산이 모델의 1.3–1.6배, seed별 평균 +0.05–0.1σ)의 출처는 sensor_v2에서 아직 찾지 못했다. 모든 arm에서 radial NEES 과대로 나타난다.
- regime detector(log power 기반)는 late first-path를 놓친다. 실제 주행 데이터에서도 그런지는 미확인이다.
- kvar의 FG·전체 route integrity는 미실행이다.
- V5(Actions)는 아직 실행하지 않았다.
- U1A+krig의 station 수 축소 곡선(200 → 10)은 제안만 했고 시작하지 않았다.

---

## 6. 실측 검증 요구사항 (2026-12-01 추가)

방법은 실측에서 바로 적용 가능한 것에 한정하지 않는다. 다만 채택 판정은 실측 측정으로 한다.

| 항목 | 내용 | 무엇을 판정하나 |
|---|---|---|
| 출발점 s(ψ) 실측 | TB3 yaw sweep(출발 / dock 위치) | fold 위치와 접힌 해 예측이 FFD와 맞는지 |
| 초기 heading 오차 분포 | 실제 정렬 방식(dock 등)에서 반복 측정 | 부호가 뒤집히는 쪽으로 출발하는 빈도 |
| 첫 1–2 m 참 heading | mocap 또는 lidar SLAM | 포착 성공/실패의 직접 판정 |
| 잔차 상관·분산 재추정 | 실측 잔차(참 pose 기준) | E/A/kvar 모델의 실측 이전 가능성 |
| 검출기 event | 실측 first-path jump의 빈도와 양상 | regime detector와 jump 처리 규칙 |
| 선택 규칙 | 가설 은행의 NIS/cost 선택을 실측 잔차장 아래에서 시험 | 시뮬레이션 성공은 필요조건일 뿐 |

---

## 7. 다음 단계 후보

1. **가설 은행 초기화:** x0 heading과 fold 접힌 해(2ψ* − ψ₀)를 병렬로 돌린다. ψ*는 x0 위치의 h로 계산하므로 truth가 필요 없다. 약 100 packet에서 누적 NIS/cost로 하나를 선택한다. EKF screen 후 FG에서 확인한다.
2. **FG 초기 window 전역 탐색:** 첫 100–200 packet을 batch로 놓고 δ를 grid 탐색한 뒤 iSAM2를 초기화한다.
3. **확정 지연:** 접힌 해가 기각될 때까지 P_ψψ에 하한을 둔다.
4. **출발 동작 설계:** fold에서 벗어나도록 출발한다. 회전 실험에서 본 잔차장 바이어스에 주의해야 한다.
5. **관측 물리:** dual-LP s는 2ψ에 대해 cos형이다. 직교 성분(포트 간 상대 위상 등)을 함께 관측하면 fold 모호성 자체가 사라진다. 측정·하드웨어 변경이 필요하다.

---

## 8. 커밋 기록 (이 기간, 이 폴더)

`88c2b8cf` Stage U → `7a700aa5` U1 → `9043598b` s bias 확인 → `12476ba8`/`0724f97a` 상관 확인 → `96d02abe` P2 → `2d097a60`…`031ec28e` VERIFY-HC 계획·구현 → `a2c8cca7` S-all → `476ae52a`/`1984a3b8` P4 → `4b100b56` V0 편차 → `ebd65fbd` 단위시험 → `a6b3aaf9`/`b72ff6c7` V1–V4 → `aaf92f39` Stage H → `0a676651` Stage H 재실행 + Stage K → `0a1a7fea` Stage C → (본 패키지)
