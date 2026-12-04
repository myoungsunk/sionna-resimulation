# VERIFY-LOS-001: 지도 없이 전이되는 s 관측 구조 — SWB-C 관측 모델과 LOS 성분 추출 (v1, 2026-12-04)

저장소 `myoungsunk/sionna-resimulation`, 브랜치 `research/fg-v1-test-20261128`, 폴더 `research/FG_V1_20261128`.
상태: **계획, 미실행**. v1에서 §9의 여섯 항목을 저장소 근거로 채웠다(사용자 확인 후 동결). §6에 로컬 실행 범위를 갱신했다. 데이터 확인 지시는 `SNOWBALL_HANDOFF_LOS_DATA_CHECK.md`.

---

## 1. 배경

### 1.1 출발점

- 현재 최선 구조 U1A+krig는 200-station kriging 평균에 맞춘 구조다. 지도 없는 기하 분산(G)과의 차이는 다음과 같다(EKF, ANEES median).

  | | N1–N6 | R2/R4/R5 | 출처 |
  |---|---|---|---|
  | ref (U1A+krig) | 0.90–3.80 | 1.25–1.40 | `results/stageQ/STAGEQ_SUMMARY.md`, `results/stageQT/STAGEQT_SUMMARY.md` |
  | G (지도 없음) | 1.78–4.46 | 2.68–3.99 | 같음 |

- 사용자 방향(2026-12-04): 공간 fit보다 **공간 전이가 되는 구조**로 전체를 설계한다. 수단은 (1) center-line station sweep(SWB-C)으로 편파 수신차 곡선을 만들고, (2) CIR에서 다중경로를 덜어 LOS 성분에 가까운 s를 읽는 것이다. 근거리 nadir 측정을 기준선으로 둔다.
- 초기 heading 실패(fold)는 이 계획의 대상이 아니다. 주행으로 회복되며(FG −15° 0/60, N3 data cost는 100 packet에서 극소점 하나), "일찍 확정하지 않기"로 따로 다룬다(`package_20261201/REPORT_VERIFICATION_20261201.md` §2.7, §7).

### 1.2 탐색 결과 (2026-12-04, 판정 아님)

`code/los_explore_sweep.py` → `results/LOS_EXPLORE_SWEEP.json`. 200-station sweep, late first-path 7행(station 1.2_0.0) 제외, `e_s = s_fp − h_FFD(truth)`.

**(a) 왜곡은 거리(고각)가 정하고, 횡방향 위치는 거의 무관하다.** e_s rms:

| ρ (고각) | y = 0 | \|y\| = 0.30 | \|y\| = 0.45 |
|---|---|---|---|
| 0–1.5 m (60.7–84.8°) | 0.0106 | 0.0092 | 0.0139 |
| 1.5–3 m (36.4–54.8°) | 0.0333 | 0.0295 | 0.0346 |
| 3–6 m (21.2–33.3°) | 0.0993 | 0.0870 | 0.1034 |
| ≥ 6 m (14.0–20.0°) | 0.1763 | 0.1612 | 0.1716 |

center line이 덜 왜곡된다는 근거는 없다. 근거리는 원거리의 약 1/16이다.

**(b) 근·중거리 오차는 대부분 s(ψ) 곡선의 2ψ 성분이다.** station별로 e_s를 [1, cos 2ψ, sin 2ψ]에 맞춘 분산 비율(center / 0.30 / 0.45):

| ρ | 2ψ 성분 | 나머지 |
|---|---|---|
| 0–1.5 m | 0.90 / 0.87 / 0.83 | 0.04 / 0.04 / 0.10 |
| 1.5–3 m | 0.77 / 0.76 / 0.72 | 0.19 / 0.21 / 0.24 |
| 3–6 m | 0.66 / 0.75 / 0.66 | 0.32 / 0.24 / 0.32 |
| ≥ 6 m | 0.44 / 0.55 / 0.56 | 0.55 / 0.43 / 0.42 |

즉 근·중거리에서 다중경로는 곡선의 진폭과 편파각을 조금 바꾸는 것으로 나타난다(station당 숫자 두 개).

**(c) s를 읽는 tap.** `ds_±k`는 FP에서 k tap(0.499 ns) 떨어진 곳의 s에서 FP의 s를 뺀 값이다(frozen `series_dump.taps`). `e_s + ds_k`의 rms:

| ρ | tap −2 | tap −1 | FP | tap +1 | tap +2 | tap +4 |
|---|---|---|---|---|---|---|
| 0–1.5 m | 0.0384 | 0.0168 | **0.0116** | 0.0144 | 0.0206 | 0.0398 |
| 1.5–3 m | 0.0945 | 0.0424 | **0.0324** | 0.0476 | 0.0731 | 0.1464 |
| 3–6 m | 0.1125 | **0.0772** | 0.0963 | 0.1360 | 0.1874 | 0.3068 |
| ≥ 6 m | 0.1719 | **0.1323** | 0.1685 | 0.2483 | 0.3407 | 0.4912 |

- 뒤 tap일수록 모든 거리에서 나빠진다(다중경로가 뒤에서 들어온다).
- 3 m 안쪽은 FP가 가장 좋다. 3 m 밖은 한 tap 앞이 20–22% 낫고, 두 tap 앞은 다시 나빠진다.
- 기하 계산과 맞는다: 바닥 반사의 초과 지연은 ρ = 1 / 3 / 6 / 10 m에서 2.8 / 2.0 / 1.2 / 0.8 ns(anchor 2.65 m, tag 0.45 m)이고 500 MHz 대역의 분해능은 약 2 ns다. 시간 창만으로는 원거리를 분리하지 못한다.

이 표는 E1·E3의 개발 자료와 같은 sweep에서 나왔으므로 **확인 근거가 아니다.** 확인은 N1–N6에서 한다.

### 1.3 선행 연구에서 확인한 것

- Tag-Compass(INFOCOM'17, ToN'20): LOS를 분리하지 않는다. 편파 외 효과를 안테나별 상수 하나로 묶어 fit하고, reader 안테나 5개를 150 cm 위에 두고 tag를 ±100 cm 안에 둔다(고각 약 47° 이상). 거리별 오차 곡선은 없다. <https://par.nsf.gov/servlets/purl/10301439>
- UWB에서 LOS가 편파를 보존한다는 가정으로 방향을 추정한 연구(수신기 4개 이상), first-path 창만 쓰는 방식, 다중 경로를 fit해 직접 경로를 남기는 방식, dual-polarized SAGE로 경로별 XPR을 구하는 방식이 있다. 읽은 범위에서는 원거리·저고각에서 LOS를 분리해 편파를 쓴 사례를 찾지 못했다. 조사는 완결이 아니다(일부는 초록만 확인).

### 1.4 이 계획에 걸리는 기존 사실

- center 10 station의 조화 평균을 FFD 위에 얹었을 때 나머지 190 station의 e_s 분산을 1.5%만 설명했다(`results/STAGEU_MODEL.json`, `psi_prime.heldout_190_stations`). 왜곡의 **평균**은 station에서 다른 위치로 전이되지 않는다.
- 품질 지표의 순위 예측력은 전이되지만(Spearman 0.58–0.77), 분산 크기는 전이되지 않는다(G의 평균 z²: R 1.42, Office LOS 0.59; `results/STAGEQT_TRANSFER.json`).
- 실측에는 FFD가 없다. 관측 모델 h는 station 측정에서 나와야 한다.

## 2. 목적

지도 없는 구조의 세 부품을 각각 판정한다.

| 부품 | 질문 | 실험 |
|---|---|---|
| 관측 모델 | SWB-C(center station yaw sweep)만으로 만든 h가 FFD를 대신할 수 있는가 | E1 |
| 불확도 | station 곡선의 흩어짐이 주행 오차 분산을 거리대별로 예측하는가 | E2 |
| LOS 추출 | tap 규칙, 2-경로 fit이 s 오차를 줄이는가. 어느 거리대에서인가 | E3, E4 |
| 전체 | 세 부품을 합친 구조가 G와 ref 사이의 차이를 얼마나 메우는가 | E5 |

결과에 따른 다음 단계:

| 결과 | 다음 |
|---|---|
| E1 통과 | 실측에서 FFD 없이 SWB-C로 h를 만든다. TB3 station sweep 사양이 여기서 정해진다 |
| E1이 원거리에서만 실패 | s 사용을 그 거리 안으로 제한한다(고각 기준 regime) |
| E1이 근·중거리에서 실패 | SWB-C만으로는 안 된다. 안테나 모형(FFD 측정)이 따로 필요하다 |
| E3·E4에서 원거리 개선 없음 | 원거리 s는 분산으로만 다룬다. LOS 추출은 접는다 |

## 3. 가설

| id | 가설 | 실험 |
|---|---|---|
| L1 | center station 곡선 계수를 고각의 매끄러운 함수로 둔 모델이 h_FFD를 재현한다 | E1 |
| L2 | station 계수의 매끄러운 fit 주위 흩어짐이 주행 e_s 분산을 예측한다 | E2 |
| L3 | "3 m 안 FP, 3 m 밖 FP − 1 tap" 규칙이 held-out에서 원거리 e_s를 줄이고 근거리를 해치지 않는다 | E3 |
| L4 | LOS + 바닥 반사 2-경로 fit이 원거리 e_s를 L3보다 더 줄인다 | E4 |
| L5 | L1–L4 중 통과한 부품으로 만든 지도 없는 구조가 G–ref 차이의 절반 이상을 메운다 | E5 |

## 4. 정의

- 거리 bin: ρ ∈ [0, 1.5), [1.5, 3), [3, 6), [6, ∞) m. 고각 ε = atan(2.2 / ρ).
- 기준 s: `h_FFD(truth)`. RT에서 LOS-only s와 같다.
- late first-path 행(`e_r > 1 m`): 모델 fit에서 제외하고, 필터 실행에는 포함한다.
- 데이터 역할:

  | 역할 | 데이터 |
  |---|---|
  | fit | sweep center line (y = 0, 40 station × 36 yaw) |
  | 모델 선택 | sweep 비-center (\|y\| = 0.30, 0.45; 160 station) |
  | 판정 | N1–N6 (6,389 packet) |
  | 전이 | R2/R4/R5, Office LOS |

- station 수 K: 40(center 전체), **18(판정, §9-1)**, 10(U0의 station), 5(ρ가 고르게 퍼지도록 10개 중 하나 걸러). center line은 x = 1.2–18.75 m, 0.45 m 간격 40 station이다.
- δ = ln 1.15, 경로 단위 판정, seed 10–19. 기존 규칙과 같다.

## 5. 실험 (사전 규칙)

**E0 — 데이터 확인** (Snowball, `SNOWBALL_HANDOFF_LOS_DATA_CHECK.md`)
- sweep과 N1–N6의 Full 채널(H_full), direct-only 채널, 경로 목록의 존재를 확인한다.
- E1·E2·E5(a)는 특징표만으로 실행하므로 E0를 기다리지 않는다. E3의 N 판정과 E4는 E0 결과에 따른다.

**E1 — SWB-C 관측 모델 (L1)**
- station별 fit: `s_fp(ψ) = c + a cos 2ψ′ + b sin 2ψ′`. FFD와 truth pose의 e_s는 쓰지 않는다(station 위치와 yaw는 측량값으로 본다).
- 고각 의존: c, a, b를 sin ε의 3차 이하 다항식으로 fit한다(K = 5는 2차 이하).
- yaw 기준 ψ′ 후보(비-center station으로 하나를 고른다):
  - M-a: ψ′ = ψ (방위 무시)
  - M-b: ψ′ = ψ − β, β는 tag에서 anchor를 보는 방위. center line에서는 2β가 0이라 M-a와 같아진다
  - M-c: anchor LP 축을 LOS에 수직인 면에 사영한 편파각을 기준으로 삼는다(짧은 dipole 가정)
- 지표: `h_SWBC(pose) − h_FFD(pose)`의 rms, bin별.
- 규칙: N1–N6 pose에서 bin별 모델 오차 rms ≤ 0.5 × 그 bin의 e_s rms. 네 bin 모두면 L1 지지. 가까운 두 bin만 통과하면 "근·중거리 한정 지지".
- K = 40, 18(양쪽), 10, 5를 모두 보고한다. 판정은 §9-1의 K = 18(+x 쪽)로 한다.

**E2 — 흩어짐으로 분산 예측 (L2)**
- station 계수에서 E1의 매끄러운 fit을 뺀 편차 (Δc, Δa, Δb)의 공분산을 bin별로 구하고, 임의 yaw에서의 s 분산으로 옮긴다. 2ψ로 설명되지 않는 station 내 잔차 분산을 더한다.
- 규칙: N1–N6에서 `Var(s_fp − h_SWBC) / 예측 분산`이 [0.5, 2]인 bin이 3/4 이상이면 L2 지지. truth로 맞춘 scale은 쓰지 않는다.
- 참고 보고: R2/R4/R5와 Office LOS에 같은 예측을 적용한 z².

**E3 — tap 규칙 (L3)**
- 후보(고정): FP(native30), "ρ̂ ≥ 3 m이면 FP − 1", native20, joint30. ρ̂는 측정 range와 높이차로 계산한다.
- range를 읽는 tap은 바꾸지 않는다. s를 읽는 tap만 바꾼다.
- sweep 비-center station에서 후보를 비교해 하나를 고르고, N1–N6에서 판정한다.
- N 판정에는 FP ± 1, ± 2 tap의 s가 필요하다. `results/pulse_n1n6_v2`에는 native20·joint30·joint20만 있으므로 Snowball에서 열을 추가 추출한다(E0에서 D2 확인 후).
- 규칙: N1–N6에서 e_s rms가 [3, 6)과 [6, ∞) 두 bin 모두 15% 이상 줄고, 가까운 두 bin에서 5% 넘게 늘지 않으면 L3 지지.

**E4 — 2-경로 fit (L4)** (E0에서 D1 또는 D2가 있을 때만)
- 모델: FP 주변 주파수 응답을 두 경로의 합으로 본다. 지연 τ0(LOS)과 τ0 + Δτ_g(바닥 반사), 포트별 복소 진폭 4개. Δτ_g는 anchor·tag 높이와 측정 range로 계산한다(공간 치수는 쓰지 않는다). τ0는 1차원 탐색, 진폭은 선형 최소제곱.
- s_LOS = LOS 경로의 포트별 전력으로 계산한다.
- RT에는 잡음이 없으므로 first-path SNR 25 dB의 복소 백색 잡음을 더한 조건을 판정 조건으로 한다. 잡음 없는 조건과 35 dB는 보고한다.
- 규칙: N1–N6에서 [6, ∞) bin의 e_s rms가 E3에서 고른 규칙보다 25% 이상 줄고, 어느 bin도 5% 넘게 늘지 않으면 L4 지지.
- 경로 목록(D6)이 있으면 FP 창 안에 실제로 들어오는 반사의 종류와 지연을 bin별로 보고한다(바닥 반사 가정의 검증).

**E5 — 필터 (L5)** (EKF screen, N1–N6, seed 10–19, 전체 경로; 기존 `stageQ_run.py` 틀)

| arm | h | s 분산 | s tap | 지도 |
|---|---|---|---|---|
| ref | FFD | U1A | FP | 200-station kriging |
| G | FFD | 고각 4 bin (N LORO) | FP | 없음 |
| T-a | SWB-C (E1) | E2 예측 | FP | 없음 |
| T-b | SWB-C | E2 예측 | E3 규칙 | 없음 |
| T-c | SWB-C | E2 예측 | E4 | 없음 |

- T-b는 L3, T-c는 L4가 지지될 때만 만든다. 상관 처리(κ), range 모델, regime은 모든 arm에서 U1A와 같다.
- 규칙 (a) 대체 가능성: T-a가 G와 등가(|Δ log ANEES| ≤ δ, yaw RMSE 비 ≤ 1.15)인 경로가 4/6 이상이면 "SWB-C가 FFD를 대신한다". T-a는 G보다 좋아질 이유가 없으므로 개선이 아니라 등가를 본다.
- 규칙 (b) 차이 메우기: (G − T) / (G − ref)를 ANEES median과 yaw RMSE median 각각에 대해 계산한다. 둘 다 0.5 이상인 경로가 4/6 이상이고 heading 실패 수가 G보다 늘지 않으면 L5 지지.
- 통과한 arm 하나만 FG로 확인하고, 그 뒤 R2/R4/R5에 한 번 적용한다. R은 Stage QT에서 이미 EKF로 본 데이터이므로 봉인 검증이 아니라 전이 확인으로 적는다.

## 6. 실행

| 단계 | 내용 | 어디서 | 필요 데이터 |
|---|---|---|---|
| E0 | 데이터 확인 (sweep·N의 H) | Snowball | — |
| E1, E2 | 모델 fit과 판정 | **로컬** (특징표 + `corr_check/N_HFFD.csv.gz`, Office는 `OFFICE_SWEEP_FEATURES`) | 있음 |
| E3 선택 | sweep 비-center에서 후보 비교 | **로컬** (`ds_±k`) | 있음. native20·joint30의 sweep 값은 D1 필요 |
| E3 전이 | R2/R4/R5·Office에서 같은 규칙 | **로컬** | 있음: release 채널 6개(`fp-sc-original-npz-20261108` R*_online.npz, `office-m0-rf-20261026-complete` O0*_M0.tar.gz)를 PALO zip의 sha256으로 확인해 내려받았다(커밋하지 않음) |
| E3 판정 | N의 FP ± 1, ± 2 tap s | Snowball | D2 (`snowball_pulse_n1n6.py`에 열 추가로 처리 가능) |
| E4 전이·개발 | 2-경로 fit, R2/R4/R5·Office | **로컬** | 위 release 채널 (Office는 direct-only `H_DIRECT_LOS`도 있음) |
| E4 판정 | 2-경로 fit, N1–N6 | Snowball | D1, D2 |
| E5 | EKF screen → FG 확인 | 로컬 → Snowball | E1–E4 결과 |

로컬에서 판정까지 끝낼 수 있는 것은 E1, E2이고, E3·E4는 N 판정만 Snowball이 필요하다. N과 sweep의 원시 채널(H)은 이 저장소와 release에 없다.

모든 출력은 `"x"` mode(덮어쓰지 않음)로 쓰고 manifest(argv, UTC, 코드·입력 sha256)를 붙인다. 커밋은 `research/FG_V1_20261128` 아래에만 한다. 사전 규칙은 결과를 본 뒤 바꾸지 않는다. 바꾸면 편차 기록 파일을 남긴다.

## 7. 절차와 관문

1. E0 지시를 Snowball에 넘긴다(병행).
2. E1 → 규칙 판정. 근·중거리에서 실패하면 **중단**하고 보고한다(§2 표).
3. E2.
4. E3 선택(sweep) → E0 결과가 오면 N 판정.
5. E4 (D1 또는 D2가 있고, E3 뒤에도 [6, ∞) bin의 e_s rms가 [3, 6) bin보다 클 때만).
6. E5 (a) → (b) → FG 확인 → R 전이.
7. 요약: `results/STAGEL_SUMMARY.json`에 L1–L5 판정과 채택 구조.

## 8. 한계

- RT에는 잡음과 시간 변동이 없다. E4만 잡음 조건을 넣었다. 실측의 CIR은 대역 제한과 잡음이 다르다.
- 복도 하나다. center line에서는 anchor 방위가 0°/180°뿐이라 방위 의존은 비-center station과 N 경로로만 검증된다.
- §1.2의 탐색표는 개발 자료에서 나왔다. 확인 근거는 N 판정뿐이다.
- yaw step이 10°라 2ψ보다 높은 조화 성분은 station당 36점으로만 본다.
- fold(초기 heading 모호성)는 h의 형태에서 오므로 이 계획으로 없어지지 않는다.
- E5는 EKF screen이 먼저다. EKF에서만 보이는 결과는 채택 근거로 쓰지 않는다.

## 9. 실행 전에 정할 항목 — v1 결정 (근거 포함, 사용자 확인 후 동결)

| # | 항목 | 결정 | 근거 |
|---|---|---|---|
| 1 | 판정 K | **18**: center line의 연속 18 station, x = 10.2–17.85 m (ρ 0.2–7.85 m, 0.45 m 간격). 반대편 x = 2.1–9.75 m 18개와 K = 40, 10, 5는 보고만 한다 | 실측 track18_A는 0.45 m step 18 station 직선이다(TB3 플랫폼). sweep center line도 정확히 0.45 m 간격이라 실측 표본 배치를 그대로 재현한다. 판정용 한쪽은 결과를 보기 전에 +x로 고정. ρ > 7.85 m(경로 최대 약 8.8–10 m)는 외삽이 되며, 실측도 같은 조건이므로 그대로 둔다 |
| 2 | M-c(dipole 사영) 포함 | **포함.** anchor LP 축 = world (1, −1, 0)/√2 (수평면 −45°), anchor boresight = −z | FFD 모델 코드: anchor는 `LP_plus45` bank(local 편파 (1, 1, 0)/√2)에 `ANCHOR_ROTATION = diag(1, −1, −1)`을 적용한다(`native/research/FFD_P0P3_20261016/source_model.py`, `qclean_uwb/scenarios/corridor.py`). Office도 같은 규약(office_transfer `REPORT_KO.md`). 실측에서는 anchor 장착 방향을 측정해 넣어야 한다 |
| 3 | E4 판정 SNR | **first-path SNR 25 dB** (판정), 35 dB·무잡음 보고 | `results/DETECTOR_COMPARE.json`에서 25 dB 조건이 B 검출기의 잡음 취약성(복도 896/3,136 오검출)을 드러냈고 joint30은 1건이었다. 같은 조건으로 맞춘다. 실측 장비의 first-path SNR을 알면 그 값으로 바꾸고 편차 기록을 남긴다 |
| 4 | s와 range를 다른 tap에서 읽기 | **허용.** range는 native30 FP 그대로 | Stage QD(`results/stageQD/`, commit `997a75c7`)가 이 방식으로 실행됐다. range 모델(σ_r, U1A bias, FFD range offset −0.532 m)은 native30 기준으로 적합돼 있어 range tap을 바꾸면 range 쪽 재적합이 따로 필요하다 |
| 5 | direct-only·경로 목록이 없을 때 RT 재실행 | **판정을 위해서는 재실행하지 않는다.** 기전 확인은 Office로 한다 | 판정 기준 s는 `h_FFD(truth)` = LOS-only s다(sweep 8e−7, 복도 R의 Full−LoS 라벨과 상관 1.0, `results/STAGEQT_TRANSFER.json`). Office는 `H_DIRECT_LOS`와 경로별 계수(release `office-m0-rf-20261026-complete`, PALO zip `physical/office_path_ablation.csv`)가 있어 반사 종류·지연 확인이 가능하다. N에서 경로 목록이 꼭 필요해지면 그때 별도 결정 |
| 6 | Office 전이 범위 | **한정하지 않는다.** Office에는 station yaw sweep이 있다 | `dist_unc_m8/office_transfer/OFFICE_SWEEP_FEATURES.csv.gz`: 35 station × 36 yaw (1.5 m 격자, 10곳 기하상 NLoS), `ds_±k` 포함. 두 가지를 보고한다: (a) corridor 곡선을 그대로 적용한 z², (b) Office LoS station으로 같은 절차를 다시 fit(방법 전이). 이전 Office 결과는 "방법은 전이되고 보정값은 전이되지 않는다"였다(office_transfer `REPORT_KO.md`) |

추가 사항 (v1):
- E1 fit 데이터에서 station 1.2_0.0의 late first-path 7행은 이미 제외 대상이다(§4). K = 18 판정 set(x ≥ 10.2)에는 해당 station이 없다.
- release 채널 6개의 sha256은 PALO zip `pulse/fetch_inputs.py`의 값과 일치했다(R2 `39b3001f…`, R4 `1a52c3b0…`, R5 `78627ecb…`, O01 `77f257b7…`, O02 `5bcab3ee…`, O03 `e5ab3a76…`).
