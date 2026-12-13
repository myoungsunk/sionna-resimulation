# 실행인계서: 수신 레벨 기준 FP 재보정 후 station model·필터 재실행

작성 2026-12-13. 기준 코드: `analysis/awpl-meas-ekf-bc2-20261211` (`fd350ad`), 폴더 `research/awpl_meas_ekf_bc2_20261211/`.

## 1. 목적

DWM1000 수신기는 수신이 강할 때 CIR 진폭이 눌린다. 현재 보정(`dw1000_power_dbm`: raw > −88 dBm이면 raw + 2.3334·(raw + 88))은 꺾이는 점 하나와 고정 기울기로 이것을 근사해서, anchor 바로 아래에서는 덜 펴지고 0.9–1.5 m에서는 과하게 펴진다.

이 인계서는 보정을 "수신 레벨 기준 보정"으로 바꿔 station sweep과 B·C2 주행의 s를 다시 만들고, 같은 필터로 재실행해 heading 정확도가 달라지는지 확인하는 절차다.

판단 기준(6절)은 실행 전에 고정한다. 결과를 보고 바꾸지 않는다.

## 2. 지금까지 확인된 것 (재현 대상)

9개 station(|dx| ≤ 1.23 m)에서 현재 보정과 새 보정을 비교한 값이다. station별 cos 2ψ fit 기준.

| station | dx (m) | η 현재 | η 새 보정 | 6ψ 성분 현재 | 6ψ 성분 새 보정 |
|---|---|---|---|---|---|
| campaign/P009 | −0.90 | 0.95 | 0.95 | −0.06 | −0.05 |
| campaign/P010 | −0.60 | 0.65 | 0.77 | +0.05 | 0.00 |
| campaign/P011 | −0.29 | 0.77 | 0.85 | +0.17 | +0.09 |
| campaign_p012/P001 | 0.00 | 0.76 | 0.92 | +0.21 | +0.05 |
| campaign_p012/P002 | +0.28 | 0.82 | 0.92 | +0.15 | +0.04 |
| campaign_p013/P001 | +0.32 | 0.80 | 0.85 | +0.15 | +0.09 |
| campaign_p013/P002 | +0.62 | 0.86 | 0.86 | +0.04 | +0.01 |
| campaign_p013/P003 | +0.93 | 1.03 | 0.99 | −0.12 | −0.08 |
| campaign_p013/P004 | +1.23 | 1.02 | 0.97 | −0.04 | +0.01 |

9개 station 요약: η 평균 0.852 → 0.897, η 표준편차 0.120 → 0.066, |6ψ| 평균 0.110 → 0.046, fit 잔차 평균 0.168 → 0.129.

주의: 위 값은 yaw를 station별 첫 각도와 마지막 각도 사이 등간격으로 넣어 계산했다. 실제 yaw로 계산하면 η가 ±0.03 안에서 달라질 수 있다.

## 3. 보정 정의 (고정)

기호: `rx` = `rx_dbm_uncorrected`, `fp` = `fp_dbm_uncorrected` (둘 다 수신 1건의 값, dBm).

```
fwd(x; x0, w, s) = x − (1 − s)·w·ln(1 + exp((x − x0)/w))

1) x  = fwd(·; x0r, wr, sr)의 역함수를 rx에 적용      # 실제 입력 레벨 추정
2) u  = x − k
3) fp_new = fp + (u − fwd(u; x0f, wf, sf))             # 그 레벨에서 FP가 눌린 양을 더함
```

파라미터는 bench 전력 sweep(`RF_LP_SELECTED_7_DATASETS_20261002`, absorber 세트 3·4·5, 송신 단계 명목 2 dB)에서만 fit했다. station sweep과 주행 데이터는 쓰지 않았다.

| 이름 | x0r | wr | x0f | wf | k | sr | sf | 용도 |
|---|---|---|---|---|---|---|---|---|
| PRIMARY | −79.678 | 7.989 | −84.693 | 5.927 | 2.697 | 0.05 | 0.05 | 본 실행 |
| SENS | −84.875 | 6.041 | −87.194 | 4.721 | 2.670 | 0.30 | 0.20 | 민감도 확인 |

참조 구현:

```python
import numpy as np
P = {"PRIMARY": (-79.678, 7.989, -84.693, 5.927, 2.697, 0.05, 0.05),
     "SENS":    (-84.875, 6.041, -87.194, 4.721, 2.670, 0.30, 0.20)}
_xg = np.linspace(-140.0, 20.0, 16001)

def fwd(x, x0, w, s):
    return x - (1 - s) * w * np.logaddexp(0, (x - x0) / w)

def fp_recal(fp_unc, rx_unc, name="PRIMARY"):
    x0r, wr, x0f, wf, k, sr, sf = P[name]
    x = np.interp(rx_unc, fwd(_xg, x0r, wr, sr), _xg)   # 역함수
    u = x - k
    return fp_unc + (u - fwd(u, x0f, wf, sf))

def fp_current(fp_unc):                                  # 기존 보정, 재현 확인용
    return np.where(fp_unc > -88, fp_unc + 2.3334 * (fp_unc + 88), fp_unc)
```

s 계산은 기존과 같다.

- 성공한 거래(`ok == true`)의 non-POLL 수신만 쓴다. 포트는 `ctrl == 1`이 A, `ctrl == 0`이 B.
- 수신마다 `fp_recal`을 적용한 뒤, 거래별·포트별 dB 평균을 낸다.
- D = A − B, s = tanh(D·ln10/20).
- station sweep은 pose별 s 평균, 거래 15개 이상인 pose만 남긴다. 주행은 거래별 s를 그대로 쓴다.

## 4. 입력

| 항목 | 위치 | 비고 |
|---|---|---|
| station sweep 원본 | `D:/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/pi_rf_retrieval_P001_P024_20261206/`, P025는 `pi_rf_retrieval_P025_static2_20261206/` | `tag_raw.rfb5` 안의 `"event":"RESULT"` JSON, `rx[]`의 수신별 값 |
| B·C2 주행 원본 | 위치 미확인. 실행자가 찾아 기록한다 | 수신별 `fp_dbm_uncorrected`, `rx_dbm_uncorrected`, `ctrl`, `type`, 거래 `ok`가 필요 |
| 필터 코드·설정 | 기준 브랜치 그대로 | `ekf_v2.py`, `v5common.py`, `rs/common_rs.py`, `model.py`, `run_v4.py` |
| yaw, 좌표 | `analysis/awpl-station-sweep-eq5-20261209`의 `station_sweep_points.csv` | pose 키는 (station, rf_dir). `_R2` 재측정 pose 처리는 기존 규칙을 따른다 |

`rf_txn_B.csv`, `rf_txn_C2.csv`에 `rx_dbm_uncorrected`가 없으면 주행 원본에서 다시 뽑아야 한다. 현재 보정을 역산해서 쓰지 않는다(거래 평균 뒤에는 역산이 정확하지 않다).

## 5. 실행 단계

### S0. 기존 결과 재현 (통과해야 다음으로 간다)

1. station sweep 원본에서 `fp_current`로 s를 만들어 `station_sweep_points.csv`의 `s_meas`와 비교한다. 통과 기준: 모든 pose에서 |차이| < 1e-6. (nadir station 36 pose에서는 이미 0.0으로 확인됨.)
2. 주행 원본에서 `fp_current`로 거래별 s를 만들어 `rf_txn_B.csv`, `rf_txn_C2.csv`의 s와 비교한다. 통과 기준은 같다.
3. 필터를 기존 데이터로 돌려 `out/ekf_rs_summary.csv`의 B·C2 값(R2 기준 H0, H1, H2)을 0.05° 이내로 재현한다.

### S1. station sweep 재보정

1. 26개 station 전체에 PRIMARY를 적용해 pose별 s를 만든다.
2. 2절의 9개 station 표를 재현한다. 통과 기준: η 차이 0.03 이내, 6ψ 성분 차이 0.03 이내.
3. station model을 다시 만든다: station별 M4(c0, a, b)와 M5(s0, η, ψ0 → e0, ea, eb). 형식은 `out/station_model.csv`와 같게 한다.
4. LOSO 잔차를 zone별(near |dx| < 0.8, mid < 2.0, far)로 다시 계산해 `zone_table.csv` 형식으로 낸다. σ_p(패킷 noise)도 새 s로 다시 잰다.

### S2. 주행 재보정

1. B, C2 주행에 PRIMARY를 적용해 거래별 s를 만든다. range 열은 건드리지 않는다.
2. 새 station model 대비 잔차를 zone별로 낸다(rms, lag-1 상관). 기존 값(rms 0.21–0.23, lag-1 0.73–0.79)과 나란히 적는다.

### S3. 필터 재실행

설정은 v5 그대로 둔다. 바뀌는 것은 s 관측값, station model, R_ss의 LOSO 항뿐이다.

| 항목 | 값 |
|---|---|
| 필터 | `run_ekf5f`, variant A, ZUPT 켬, NIS gate 10.83 |
| κ_s | 7.309 고정 (새 잔차로 다시 구한 값은 참고로만 적는다) |
| f(\|dy\|) | 1 / 1.68 / 1.27 그대로 |
| R_ss | κ_s · f(\|dy\|) · (새 LOSO² + 새 σ_p²) |
| R_rr, range model | 그대로 |
| model | M5 (M4도 함께 낸다) |
| 시작 기준 | R2, 박스(B: P01 + 49.8 s, C2: P01 + 41.7 s) |
| arm | H0, H1, H2, H2s |
| seed | 10–29 (20개) |
| 주행 | B, C2. B는 박스 기준 lap별(경계 P01 + 544.2 s)도 낸다 |

같은 실행을 세 가지 s로 한다: 기존 보정(대조), PRIMARY, SENS. SENS는 station model과 주행 s를 모두 SENS로 만든 것이다.

짧은 주행 7개(`ekf_rs_summary.csv`에 포함된 것)는 원본을 찾으면 같은 방식으로 추가한다. 필수는 아니다.

## 6. 판단 기준 (사전 고정)

동률 폭은 0.5°로 한다(기존 재실행 계획서와 같다).

- **station model**: near와 mid zone의 LOSO s 잔차가 각각 기존보다 10% 이상 줄면 "모델 개선"으로 적는다.
- **필터**: R2 기준 H2 heading RMSE를 기존 보정과 비교한다.
  - B와 C2 중 하나 이상에서 0.5°보다 크게 좋아지고, 나머지가 0.5°보다 크게 나빠지지 않으면 "채택".
  - 둘 다 ±0.5° 안이면 "차이 없음".
  - 하나라도 0.5°보다 크게 나빠지면 "채택 안 함".
- **민감도**: SENS의 판정이 PRIMARY와 다르면 "곡선 위쪽에 의존, 보류"로 적는다.
- H0(DR)는 s를 쓰지 않으므로 세 실행에서 같아야 한다. 다르면 실행 오류다.

## 7. 산출물

기존 파일은 수정하지 않는다. 새 폴더에 둔다(예: `research/awpl_rxlevel_recal_20261213/`).

- `recal.py`: 3절 구현과 원본 파서.
- `out/station_sweep_points_recal.csv`: pose별 s (기존, PRIMARY, SENS).
- `out/station_model_recal.csv`, `out/zone_table_recal.csv`.
- `out/rf_txn_B_recal.csv`, `out/rf_txn_C2_recal.csv`.
- `out/ekf_recal_summary.csv`: 주행 × 시작 기준 × arm × model × 보정 3종. 열은 `ekf_rs_summary.csv`와 같게.
- `out/recal_judgement.txt`: 6절 기준 적용 결과.
- `README.md`: S0 재현 수치, 입력 경로, 주행 원본 위치, 기준에서 벗어난 점.

## 8. 알려진 한계 (README에 그대로 옮긴다)

- bench 송신 단계가 실제로 2 dB인지 확인되지 않았다.
- anchor 바로 아래의 raw 전체 수신 전력(−80.8 dBm)이 bench 최대값(−81.5 dBm)보다 0.7 dB 위다. 이 구간은 외삽이다.
- 보정 곡선은 bench 한 거리(1.04 m), 한 쌍의 보드에서 얻었다.
- station sweep과 주행의 anchor 송신 전력이 같다고 가정한다. 다르면 같은 곡선을 쓸 수 없다.
- campaign/P010(−0.60 m)은 새 보정에서도 η가 0.77에 머문다. 원인은 확인되지 않았다.
- |dx| ≥ 2 m의 낮은 η(0.5–0.7)는 이 보정의 대상이 아니다.

## 9. 실행자가 보고할 것

- S0의 세 재현이 통과했는지와 수치.
- B·C2 주행 원본의 위치와 형식.
- 6절 판정.
- 인계서와 다르게 한 것이 있으면 무엇을 왜 바꿨는지.
