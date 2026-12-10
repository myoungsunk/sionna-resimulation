# AWPL 식 (5) 계수로 완성한 식 (4) 관측 모델의 EKF 비교 (F6 복도 RT)

FFD 전이 없이 RT 중앙선 sweep만으로 구한 식 (5)의 포트 파라미터로 식 (4)의 세 계수 $(s_0,\eta,\psi_0)$를 만들고, 이를 편파 관측 함수 $h_s$로 EKF에 넣었다. 식 (4)를 station마다 직접 맞춘 SWB-C와 같은 조건에서 비교했다. **두 모델의 주행 정확도는 사실상 같았다.** 경로별 heading 차는 −0.04 ~ +0.25°, XY 차는 0.7 cm 이내이고, 거울해는 모두 0이다. 차이가 뚜렷한 곳은 복도 방향 직진이 편파 null 근처를 지나는 사각 loop B 하나다(+0.25°, 20 seed 모두). RT 결과이며 sweep과 주행이 같은 장면이다.

선행 분석: [../awpl_swbc_ekf_rss_20261210/](../awpl_swbc_ekf_rss_20261210/)(SWB-C → EKF → $R_{ss}$ 검증), 식 (5) 피팅은 `analysis/awpl-station-sweep-eq5-20261209` 브랜치(커밋 `a5b3b7e`)의 `station_fits.csv`.

## 모델

모두 식 (4) $s = s_0 + \eta\cos2(\psi-\psi_0)$ 형태다. 부호 있는 복도 좌표 $dx = x - x_a$를 따라 선형 보간하고 y는 불변으로 둔다. $\partial h_s/\partial x$는 보간 구간의 선형 기울기, $\partial h_s/\partial y = 0$이다.

| 모델 | 계수 출처 | 보간 변수 |
|---|---|---|
| `M4_cab` | 패키지 FP s에 station별 최소제곱 $c_0 + a\cos2\psi + b\sin2\psi$ (선행 분석의 SWB-C) | $(c_0, a, b)$ |
| `M5_eq5` | `station_fits.csv`의 `source=sim` 26행, `eq5_s0`, `eq5_eta`, `eq5_psi0_deg` | $(s_0, \eta, \psi_0)$ |
| `M4_sp` | 같은 파일의 `free_*`(식 (4) 자유 fit) | $(s_0, \eta, \psi_0)$, 보간 형태 대조군 |

`station_fits.csv`의 RT s(`s_sim`)는 이 패키지에서 같은 FP 규칙으로 뽑은 s와 RMSE 0.0099로 일치한다. 각 모델의 $R_{ss}$는 그 모델 자신의 station 제외(LOSO) 잔차를 구간(|dx| < 0.8, 0.8–2.0, ≥ 2.0 m)별로 구하고 packet 분산 $0.12^2$를 더했다 → [EQ5_MODEL_ZONES.csv](results/EQ5_MODEL_ZONES.csv)

| 모델 | LOSO near | mid | far |
|---|---:|---:|---:|
| M4_cab | 0.0468 | 0.1111 | 0.1648 |
| M5_eq5 | 0.0465 | 0.1112 | 0.1570 |
| M4_sp | 0.0465 | 0.1111 | 0.1570 |

range 모델($\mu_r$, $R_{rr}$), EKF $[x, y, \psi, b_g]$, 잡음, 20 seed(10–29), B0와 L2_GYRO_ARW 조건은 선행 분석과 같다.

## 결과

H2(range + s), B0, 20 seed 중앙값. heading (°) / XY (cm). 짝지은 차이는 같은 seed에서 M5_eq5 − M4_cab의 중앙값과 부트스트랩 95 % 구간이다 → [EQ5_EKF_SUMMARY.csv](results/EQ5_EKF_SUMMARY.csv), [EQ5_VS_M4_PAIRED.csv](results/EQ5_VS_M4_PAIRED.csv)

| 경로 | M4_cab | M5_eq5 | M4_sp | heading 차 M5 − M4 [95 % CI] | M5가 나은 seed |
|---|---|---|---|---|---:|
| A1 | 2.90 / 16.4 | 2.85 / 16.2 | 2.92 / 16.3 | −0.021 [−0.045, −0.007] | 16 |
| A2 | 1.43 / 13.3 | 1.43 / 13.8 | 1.42 / 13.6 | −0.022 [−0.036, +0.005] | 13 |
| B | 4.86 / 17.3 | 5.12 / 18.0 | 4.98 / 17.7 | +0.248 [+0.234, +0.261] | 0 |
| C | 2.32 / 8.8 | 2.35 / 8.8 | 2.31 / 8.8 | +0.036 [+0.031, +0.042] | 0 |
| C2 | 1.48 / 6.5 | 1.46 / 6.5 | 1.47 / 6.5 | −0.022 [−0.025, −0.019] | 20 |
| D | 1.56 / 5.9 | 1.56 / 5.9 | 1.56 / 5.9 | −0.000 [−0.003, +0.002] | 11 |

- 거울해 seed는 세 모델, 두 조건, 6경로 모두 0이다.
- L2_GYRO_ARW에서도 같다. B는 +0.22°, 나머지 경로는 ±0.04° 이내다.
- s 갱신 NIS(B0, 6경로 평균): M4_cab 1.09 / 1.03 / 0.80, M5_eq5 1.09 / 1.04 / 0.85 → [EQ5_EKF_NIS.csv](results/EQ5_EKF_NIS.csv)
- B의 차이: B는 복도 방향 직진이 편파 null 근처를 지나므로, 식 (5) 1차 근사가 만드는 작은 $\psi_0$ 차(RT에서 최대 약 0.4°)가 heading에 그대로 옮겨진다. M4_sp(같은 보간, 자유 fit)는 B에서 중앙값 기준 +0.12°로 그 사이에 있어, 차이의 약 절반은 보간 형태, 나머지는 식 (5) 근사에서 온다.

## 해석과 범위

- **쓸 수 있는 문장:** FFD 전이 없이 sweep만으로 구한 식 (5) 계수로 완성한 식 (4)는, 식 (4)를 직접 맞춘 모델과 EKF 정확도에서 차이가 없다(경로별 heading ≤ 0.25°, XY ≤ 0.7 cm, 거울해 0).
- **한계:** RT에서는 식 (5) 계수가 자유 fit과 거의 같아서($\psi_0$ 차 ≤ 0.4°, $\eta$ 차 ≤ 0.02) 이 결과는 "같은 세계에서 동등"까지다. 실측 sweep에는 $\rho_\pm$가 상한에 붙는 station 6곳과 1차 근사가 깨지는 station(P019/P004, $\psi_0=+47^\circ$)이 있으므로, 실측 계수에서의 동등성은 실측 주행으로 따로 확인해야 한다. white packet 잡음 주입, DR 파라미터 고정, y 불변 가정은 선행 분석과 같다.

## 재실행

```bash
python -m pip install numpy pandas
python swbc_eq5_ekf.py <F6_RF_PACKAGE_20261210 폴더> <station_fits.csv> results_replay
```

스크립트를 새 폴더에 두 번 실행해 `results/`의 CSV 5개가 바이트 단위로 같은지 확인했다. 입력·스크립트·출력 해시는 [results/run_info.json](results/run_info.json), 공개 파일 해시는 [PACKAGE_SHA256.json](PACKAGE_SHA256.json)에 있다.
