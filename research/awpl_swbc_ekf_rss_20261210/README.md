# AWPL 중앙선 SWB-C → EKF → R_ss 검증 (F6 복도 RT)

앵커를 지나는 중앙선 station sweep(24 station)만으로 편파 관측 모델 $h_s$와 구간별 관측 분산 $R_{ss}(\theta)$, 거리 보정 $\mu_r$을 식별하고, 같은 복도의 RT 주행 6개 경로에서 EKF로 검증했다. **SWB-C + range(H2)는 6개 경로 모두에서 DR과 range-only보다 heading·위치 오차가 작고 거울해가 없었다.** 구간별 $R_{ss}$는 주행 중 s innovation의 NIS를 구간마다 1 근처로 맞췄다. 필터 전체의 integrity(NEES, Pose95)는 성립하지 않았고, 주원인은 시간 상관된 range 오차였다. RT 결과이며 sweep과 주행이 같은 장면이다.

## 입력과 관측

| 항목 | 내용 |
|---|---|
| 데이터 | `F6_RF_PACKAGE_20261210.zip` (zip·파일 해시는 [run_info.json](results/run_info.json)). 원시 H 배열은 용량 때문에 올리지 않았다 |
| 식별용 | `CENTERLINE_STATION_SWEEP` (26 station, 1,106 pose). 4점뿐인 P025와 중복인 P008(superseded)을 빼서 24 station |
| 평가 경로 | A1·A2 REPEAT(y = ±0.3 m 정지 sweep 포함), B(사각 loop), C·C2·D(지그재그) |
| FP 관측 | H(257 bin)에 Hann 창, 4배 zero-padding IFFT, $\lvert c_A\rvert^2+\lvert c_B\rvert^2$ 진폭 30 % leading edge. TX0, $s=(P_B-P_A)/(P_A+P_B)$(A/B swap). 패키지의 `s_sim`과 RMSE 0.0099. range = $c\,\tau_\text{edge}$ |
| 앵커 | (5.3564, 0, 1.8) m, 경로 표의 참 거리에서 역산 |

## 모델과 필터

- **SWB-C:** station마다 $s=c_0+a\cos2\psi+b\sin2\psi$를 맞추고 계수를 부호 있는 $dx$를 따라 선형 보간한다. y 방향은 불변으로 둔다.
- **분산:** station 하나를 빼고 만든 모델의 잔차(LOSO)로 구간(|dx| < 0.8, 0.8–2.0, ≥ 2.0 m)별 RMS를 구하고, 주입한 packet 잡음 분산을 더한다 → [SWBC_ZONE_TABLE.csv](results/SWBC_ZONE_TABLE.csv)

| 구간 | LOSO s RMS | LOSO range RMS (m) | $R_{ss}$ | $R_{rr}$ (m²) |
|---|---:|---:|---:|---:|
| near | 0.0468 | 0.0413 | 0.0166 | 0.0066 |
| mid | 0.1111 | 0.0585 | 0.0267 | 0.0083 |
| far | 0.1648 | 0.0429 | 0.0416 | 0.0067 |

- **EKF:** 상태 $[x, y, \psi, b_g]$, 20 seed(10–29), 바퀴 1 %, gyro bias $\mathcal{N}(0, 0.01^\circ/\text{s})$, 초기 오차 0.1 m / 3°, 주입 packet 잡음 s 0.12 / range 0.07 m(실측 station sweep 값), 스칼라 NIS gate 10.83. 조건 B0(ARW 0.015°/√s)와 L2_GYRO_ARW(0.060°/√s).
- **arm:** H0 DR, H1 +range, H2s +s만, **H2 +range +s(구간 $R_{ss}$)**, H2c(단일 $R_{ss}$), H2p(packet 잡음만의 $R_{ss}$).

## 결과 (B0, 20 seed 중앙값)

heading (°) / XY (cm). 거울해(|heading 오차| > 30°가 시간의 10 % 초과) seed 수는 H1 B만 20/20이고 H2 계열은 모두 0 → [SWBC_EKF_SUMMARY.csv](results/SWBC_EKF_SUMMARY.csv)

| 경로 | H0 DR | H1 range | H2s s만 | H2 SWB-C + range |
|---|---|---|---|---|
| A1 | 9.21 / 46.1 | 11.16 / 68.9 | 3.07 / 14.2 | **2.90 / 16.4** |
| A2 | 9.21 / 47.2 | 9.38 / 32.3 | 1.73 / 14.8 | **1.43 / 13.5** |
| B | 8.14 / 32.9 | 38.27 / 99.2 | 3.77 / 44.5 | **4.83 / 17.3** |
| C | 8.84 / 39.4 | 5.46 / 16.1 | 2.51 / 19.7 | **2.33 / 8.8** |
| C2 | 10.03 / 45.5 | 5.52 / 15.8 | 1.57 / 15.4 | **1.48 / 6.5** |
| D | 9.48 / 41.6 | 5.03 / 13.2 | 1.76 / 17.3 | **1.56 / 5.9** |

L2_GYRO_ARW에서도 H2는 heading 1.52–5.22°, XY 6.7–18.8 cm로 같은 순서다.

### 역할 분담

- H2s(s만)의 heading은 H2와 비슷하지만 XY가 14–44 cm다. range는 위치를 맡는다.
- H2에서 갱신이 heading 정보($1/P_{\psi\psi}$ 증가)에 더한 몫의 94–99 %가 s 갱신이다 → [SWBC_EKF_NIS_INFO.csv](results/SWBC_EKF_NIS_INFO.csv) `info_*` 열.
- 지그재그 C·C2·D에서는 s heading 정보의 41–47 %가 |dx| < 0.8 m에서 나온다(그 구간 관측 25–32 %). 사각 loop B는 16 %(관측 27 %)이고 heading 오차가 가장 크다. 복도 방향 직진이 편파 null 근처라는 앞선 분석과 일치한다.

### $R_{ss}$ 고리

| s 갱신 NIS (B0, 6경로 평균) | near | mid | far |
|---|---:|---:|---:|
| 구간 $R_{ss}$ (H2) | 1.09 | 1.03 | 0.80 |
| 단일 $R_{ss}$ (H2c) | 0.58 | 0.88 | 1.04 |
| packet 잡음만 (H2p) | 1.28 | 1.92 | 2.30 |

- 구간 $R_{ss}$는 s innovation을 구간마다 calibration한다. 단일 값은 근거리를 과대, 원거리를 과소 평가한다.
- 정확도는 $R_{ss}$ 선택에 둔감하다(H2, H2c, H2p의 heading 차 0.6° 이내).

### integrity

- H2의 NEES3는 11.9–33.3(목표 3), Pose95는 0.04–0.42다.
- $R_{ss}$를 5배, 20배로 키워도 Pose95는 0.06–0.64에 머문다. s가 주원인이 아니다.
- sweep $\mu_r$ 보정 후 경로별 range 잔차의 lag-1 자기상관이 0.69–0.90이다. $R_{rr}$을 20배로 키우면 Pose95 0.28–0.76, NEES3 6.4–20.1로 좋아지고 정확도는 유지된다 → [SWBC_EKF_DIAG_PERSEED.csv](results/SWBC_EKF_DIAG_PERSEED.csv)
- 따라서 integrity 병목은 시간 상관된 range 오차다(Paper 2 범위).

## 논문에 적용할 범위

- **AWPL:** 중앙선 sweep만으로 식별한 $h_s$·$R_{ss}(\theta)$로 중앙선 밖(y = ±0.3 m)을 포함한 RT 주행 6경로에서 heading 8–10° → 1.4–4.8°, XY 33–47 cm → 6–17 cm, 거울해 0. 구간 $R_{ss}$는 s innovation을 calibration한다(NIS 0.8–1.1).
- **쓰지 않는다:** "$R_{ss}$로 필터 integrity를 보장한다".
- **한계:** RT 단일 장면(sweep과 주행 동일), white packet 잡음 주입, DR 파라미터는 고정 가정, s 모델의 y 불변 가정. 실측 주행 검증은 별도다.

## 재실행

```bash
python -m pip install numpy pandas
python swbc_ekf_rss_verify.py <F6_RF_PACKAGE_20261210 폴더> results_replay
```

같은 패키지로 다시 실행해 `results/`의 CSV 6개가 바이트 단위로 같은지 확인했다. 입력·스크립트·출력 해시는 [results/run_info.json](results/run_info.json), 공개 파일 해시는 [PACKAGE_SHA256.json](PACKAGE_SHA256.json)에 있다.
