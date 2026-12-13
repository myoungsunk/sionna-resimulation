# 사전 고정 계획서: 수신 전력 제한 재보정의 held-out 주행 검증

작성 2026-12-14. 이 문서의 규칙·경계값·판정 기준은 held-out 주행의 재보정 결과를 보기 전에 고정한다. 실행 중에 바꾸지 않는다. 바꿔야 하면 실행을 멈추고 이유를 적는다.

기준 자료:
- 필터·주행 처리: `analysis/awpl-meas-ekf-bc2-20261211` (`fd350ad`)
- 재보정 구현: `analysis/awpl-rxlevel-recal-mw-20261213` (`d74370a`)
- κ_s 규칙과 추적 결과: `claude/project-thread-goeicc` (`f520877`)
- 보정 파라미터와 bench 중앙값: `analysis/awpl-rxlevel-recal-20261213` (`75b7f65`), `reference/`

## 1. 배경과 질문

- 수신 레벨 기준 재보정(PRIMARY)은 |dx| < 2 m에서 근거가 있다: bench 압축, LOSO 잔차 감소(near 15%, mid 11%), C2 개선.
- |dx| ≥ 2 m에서는 근거가 없다: LOSO가 나빠지고, B의 악화(+1.4°~+2.2°)가 이 구간의 M5 계수에서 나왔다.
- "far는 기존, 나머지는 PRIMARY" 조합은 B·C2 결과를 보고 고른 것이라 판정에 쓸 수 없다.

질문: 보정을 **수신 전력이 강한 거래에만** 적용하는 규칙을 지금 고정하면, 이번 재보정에 한 번도 쓰지 않은 주행에서 기존 보정보다 나은가.

경계값은 B·C2 결과가 아니라 bench에서 정한다. 다만 "전력으로 제한한다"는 발상 자체는 B 추적에서 나왔다. 그래서 B·C2는 판정에 쓰지 않고 held-out 주행만 쓴다.

## 2. 규칙 LEVEL (고정)

### 2.1 경계값

`L = −86.416 dBm` (raw 전체 수신 전력, `rx_dbm_uncorrected`).

근거: bench 전력 sweep에서 세 세트(in3, in4, in5)가 모두 있는 단계는 P0–P6이다. 강한 포트(port A)의 raw 전체 수신 전력 중앙값은 P0에서 −81.495, P6에서 −86.416 dBm이다(`reference/out_bench/bench_medians.csv`). 강한 포트가 이 범위 아래에 있는 수신에 대해서는 세 세트로 확인된 bench 측정이 없다.

### 2.2 적용 방법

거래 단위로 정한다. 한 거래의 두 포트에 항상 같은 가중치를 쓴다.

```
m  = max(mean_A(rx_dbm_uncorrected), mean_B(rx_dbm_uncorrected))   # 거래 안의 non-POLL 수신, 포트별 dB 평균 중 큰 값
w  = clip((m − (L − 1.0)) / 2.0, 0, 1)                             # L−1 dB 아래 0, L+1 dB 위 1, 사이는 선형
fp_LEVEL = w · fp_PRIMARY + (1 − w) · fp_CURRENT                    # 수신마다, dB 값끼리
```

- `fp_PRIMARY`: 인계서의 PRIMARY 파라미터(x0r −79.678, wr 7.989, x0f −84.693, wf 5.927, k 2.697, sr 0.05, sf 0.05).
- `fp_CURRENT`: 기존 `dw1000_power_dbm` 보정.
- ±1 dB 폭의 선형 전환은 경계에서 s가 끊기는 것을 막기 위한 것이다.
- 이후 계산(포트 평균 방식, 반올림, s 식, pose 선택, yaw)은 `d74370a`와 똑같이 한다. station sweep과 주행에 같은 규칙을 쓴다.
- 수신 전력값이 빠져 m을 구할 수 없는 거래는 `d74370a`와 같은 방식으로 제외한다.

### 2.3 민감도용 변형 (판정에는 PRIMARY·L만 쓴다)

| 이름 | 곡선 | 경계값 |
|---|---|---|
| LEVEL | PRIMARY | −86.416 |
| LEVEL_LO | PRIMARY | −87.416 |
| LEVEL_HI | PRIMARY | −85.416 |
| LEVEL_SENS | SENS (인계서 값) | −86.416 |

## 3. 데이터

### 3.1 판정용 held-out 주행 (5개)

`fd350ad`의 `out/ekf_rs_summary.csv`에서 basis = R2, included = True인 주행 중 B와 C2를 뺀 것이다.

| 주행 | 길이 (s) | 기존 H0 (°) | 기존 H2 (°) |
|---|---|---|---|
| A1_R19B | 271.8 | 5.07 | 5.14 |
| A2_R20 | 226.6 | 4.09 | 6.05 |
| B_SEAM055_R20 | 449.0 | 7.76 | 7.18 |
| C2S_R20 | 282.7 | 4.53 | 4.19 |
| S1_R18 | 299.4 | 7.16 | 5.13 |

- 시작 기준, truth, DR 입력, 포함 규칙은 `fd350ad`의 `run_rs.py`와 `rs/`를 그대로 쓴다.
- 수신별 원본(`tag_raw.rfb5`)의 위치는 실행자가 찾아 경로와 SHA-256을 기록한다.
- 원본을 찾지 못한 주행은 빼고 그 사실을 적는다. 남은 주행이 4개 미만이면 판정은 "판정 불가"다.

### 3.2 참고용 (판정에 쓰지 않는다)

- B, C2: 규칙을 만드는 데 영향을 줬으므로 결과만 적는다.
- A2_R19B(102.7 s), S2_R18(56.5 s): 포함 기준 미달. 결과만 적는다.
- `fd350ad`에서 처리하지 않은 나머지 주행: 같은 pipeline으로 처리할 수 있으면 별도 표로 적는다.

### 3.3 station sweep

26개 station 전체. pose 선택과 실제 yaw는 `d74370a`의 26-station 모델 fit과 같게 한다.

## 4. 실행 단계

순서를 기록에 남기기 위해 commit을 두 번으로 나눈다.

### 단계 A (필터를 돌리기 전에 commit)

1. **재현 gate**
   - `d74370a`의 CURRENT, PRIMARY station s와 B·C2 거래별 s를 다시 만들어 게시값과 비교한다. 통과 기준: |차이| < 1e-6.
   - held-out 5개 주행에서 CURRENT로 만든 거래별 s가 `fd350ad`가 쓴 값과 같은지 확인한다. 통과 기준은 같다.
   - held-out 5개 주행의 기존 필터 결과(위 표의 H0, H2)를 0.05° 이내로 재현한다.
2. **LEVEL 적용**: station sweep과 모든 주행(held-out 5개, 참고용 전부)에 네 변형을 적용한다.
3. **station model**: M4, M5 계수와 zone별 LOSO, σ_p를 변형별로 낸다.
4. **κ_s**: `f520877`의 `compute_kappa_rule.py` 규칙을 그대로 쓴다. 각 변형의 s와 M5 계수로 B, C2의 잔차 lag-1에서 구한다. held-out 주행은 κ_s 계산에 쓰지 않는다. CURRENT는 7.309 유지.
5. **가중치 분포 기록**: 변형·주행·zone별로 w = 0, 0 < w < 1, w = 1인 거래 비율을 적는다. station sweep도 station별로 적는다.
6. 여기까지의 표와 `kappa_rule.json`을 commit하고 push한다. commit 해시를 README에 적는다.

### 단계 B (단계 A commit 뒤에 실행)

7. **필터**: 설정은 `f520877`의 `run_recal_ekf_kappa.py` "rule" 구성과 같다(run_ekf5f variant A, ZUPT, NIS 10.83, f(|dy|) (1, 1.68, 1.27), R_rr와 range model 그대로, R_ss = κ_s · f · (변형의 LOSO² + 변형의 σ_p²), seed 10–29).
   - 시작 기준 R2, model M5(M4도 함께), arm H0, H1, H2, H2s.
   - 보정 5종: CURRENT, LEVEL, LEVEL_LO, LEVEL_HI, LEVEL_SENS.
8. **H0·H1 동일성 확인**: 보정을 바꿔도 H0, H1이 같아야 한다. 다르면 실행 오류다.
9. 6절의 판정을 적용해 결과와 함께 commit한다.

## 5. 지표

주 지표: R2 시작, H2, M5의 heading RMSE(seed별 RMSE의 중앙값). 주행별로 Δ = LEVEL − CURRENT.

함께 적는 값: xy RMSE, NEES, mirror seed 수, last-60 s RMSE, H2s, M4, 그리고 주행 잔차(model 대비 s 잔차 rms와 lag-1)의 zone별 값.

## 6. 판정 기준 (사전 고정)

동률 폭은 0.5°다.

### 6.1 station model 조건 (둘 다 만족해야 한다)

- near와 mid의 M5 LOSO 잔차가 CURRENT보다 각각 5% 이상 줄어든다.
- far의 M5 LOSO 잔차가 CURRENT보다 1% 넘게 늘지 않는다.

### 6.2 필터 조건 (held-out 5개 주행, 모두 만족해야 한다)

- 개선(Δ < −0.5°)된 주행 수 − 악화(Δ > +0.5°)된 주행 수 ≥ 2.
- 어떤 주행도 1.0°보다 크게 나빠지지 않는다.
- Δ의 중앙값이 0보다 작다.

### 6.3 판정

| 결과 | 판정 |
|---|---|
| 6.1과 6.2를 모두 만족 | **채택**: 기준 데이터를 LEVEL로 바꾼다 |
| 6.2의 모든 주행이 ±0.5° 안 | **차이 없음**: 기존 보정을 유지한다 |
| 그 밖 | **채택 안 함**: 기존 보정을 유지한다 |

### 6.4 민감도 조건

LEVEL이 "채택"일 때만 본다. LEVEL_LO, LEVEL_HI, LEVEL_SENS 가운데 하나라도 6.2에서 "채택 안 함"이 나오면 최종 판정은 **보류**(경계값 또는 곡선에 의존)다.

### 6.5 판정에 쓰지 않는 것

- B, C2의 결과.
- RT와의 차이. 참고로 적을 수 있지만 판정 근거가 아니다.
- 실행 후에 떠올린 조합이나 경계값. 필요하면 별도 계획서로 새 데이터에서 다시 한다.

## 7. 산출물

기존 파일은 수정하지 않는다. 새 폴더(예: `research/awpl_level_recal_heldout_20261214/`)에 둔다.

- 이 계획서 사본과 그 SHA-256.
- `level_recal.py`: 2절 구현.
- 단계 A: `gate_*.csv`, `station_sweep_points_level.csv`, `station_model_level.csv`, `zone_table_level.csv`, `kappa_rule.json`, `weight_distribution.csv`, 주행별 `rf_txn_<run>_level.csv`.
- 단계 B: `ekf_level_summary.csv`(열은 `ekf_rs_summary.csv`와 같게, `calibration` 열 추가), `level_judgement.txt`.
- `README.md`: 두 commit 해시, 원본 경로와 해시, 재현 gate 수치, 판정, 계획서와 다르게 한 점.

## 8. 한계 (README에 그대로 옮긴다)

- 경계값 L은 bench에서 정했지만, 전력으로 제한한다는 선택은 B 추적 결과를 본 뒤에 나왔다.
- held-out 주행은 5개이고 길이가 227–449 s다. 판정의 통계적 힘은 약하다.
- held-out 주행은 B·C2와 같은 복도, 같은 anchor, 같은 날짜대의 측정이다. 다른 환경으로 일반화되지 않는다.
- bench 송신 단계가 실제로 2 dB인지 확인되지 않았다. anchor 바로 아래는 bench 범위보다 0.7 dB 위라 외삽이다.
- κ_s는 B·C2 잔차에서 구한 값을 held-out 주행에 그대로 쓴다.
- station sweep과 주행의 anchor 송신 전력이 같다고 가정한다.
