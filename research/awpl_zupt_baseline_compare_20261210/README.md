# AWPL 기준 시스템 비교: ZUPT · 태그 2개 · 태그 측 PDoA (F6 복도 RT)

`awpl_swbc_ekf_rss_20261210`과 같은 관측·필터에 ZUPT와 stress 조건만 추가해, dual-LP(SWB-C + range, H2)를 DR+ZUPT(H0+Z), range+ZUPT(H1+Z)와 6개 궤적에서 비교했다. **주 근거는 ZUPT가 관측하지 못하는 초기 heading 오차다: 후반부 heading RMSE가 H2는 초기 오차 3·5·10°에서 모두 1.71°이고, H1+Z는 2.9–3.5°, H0+Z는 3.0–10.0°다.** 전체 구간 RMSE는 초기 오차 3°에서 H1+Z 2.6°, H2 2.5°로 차이가 없다. RT 결과이며 sweep과 주행이 같은 장면이다.

## 설정

- 입력: `F6_RF_PACKAGE_20261210` (원시 H 배열은 저장소에 없다). FP 규칙, SWB-C 식별, 구간 $R_{ss}$·$R_{rr}$, EKF 상태 $[x, y, \psi, b_g]$, 20 seed, packet 잡음(s 0.12 / range 0.07 m), gyro ARW 0.015°/√s는 기존 스크립트와 같다.
- 달라진 점: 난수를 벡터화했고 process 잡음을 arm 사이에 공유한다. 추가 전 재현값은 기존 표와 일치한다(A2 H2 1.45° / 13.6 cm, 기존 1.43° / 13.5 cm).
- **ZUPT(+Z):** 초기 gyro bias = 0이고 필터가 그 값을 안다($P_{bb} = (10^{-4}\,^\circ/\text{s})^2$, 가장 유리한 가정). ZUPT가 없는 arm은 bias $\mathcal{N}(0, 0.01^\circ/\text{s})$ 미지.
- **주기적 ZUPT(+Zp):** 120 s마다 5 s 정지, bias 관측 $\sigma = \text{ARW}/\sqrt{5}$. 주행 데이터에 정지 구간이 없어 이렇게 모델링했다.
- **arm:** H0 DR, H1 +range, H2 +range +s. 본문 비교는 H0+Z / H1+Z / H2로 한다(H2+Z는 아래 "H2+Z" 절 참조).

| 조건 | 내용 | 근거 |
|---|---|---|
| I3 / I5 / I10 | 초기 heading 오차 크기 3 / 5 / 10°(seed마다 부호 무작위) | 가정 |
| RW1 | bias random walk 1.4e-5 °/s/√s | TB3 정지 Allan(gyro z, 171 s까지 bias 바닥 없음)의 상한 |
| RW2 / RW3 | 1e-4 / 1e-3 °/s/√s | stress 가정 |
| SLIP | 이동 step의 5 %에서 바퀴 거리 10–30 % 과대(필터 미반영) | stress 가정 |
| SF1 | gyro scale factor 오차 1 %(seed마다, 필터 미반영) | stress 가정 |
| ALL | I10 + RW2 + SLIP + SF1 | — |

## 주 결과: 초기 heading 오차 (6경로 평균, 20 seed 중앙값)

heading RMSE (°), 전체 구간 / 후반 절반 → [ZUPT_COMPARE_SUMMARY.csv](results/ZUPT_COMPARE_SUMMARY.csv)

| 조건 | H0+Z | H1+Z | H2 (ZUPT 없음) |
|---|---|---|---|
| I3 | 2.99 / 2.97 | 2.64 / 2.92 | 2.47 / 1.71 |
| I5 | 4.98 / 4.97 | 3.41 / 3.54 | 2.57 / 1.71 |
| I10 | 9.98 / 9.97 | 4.19 / 3.53 | 2.64 / 1.71 |

XY RMSE (cm), 전체 구간: I3 25.9 / 13.6 / 11.6, I5 38.3 / 17.5 / 11.6, I10 70.0 / 16.1 / 11.6.

- H0+Z는 초기 오차가 그대로 남는다. H1+Z는 일부만 회복한다. H2의 후반부 오차는 초기 오차와 무관하다.
- 예외: 경로 B(사각 loop)는 I3에서 H2 후반부 4.49°가 H0+Z 2.92°보다 크다(H1+Z 5.11°). I10에서는 H2 4.53°, H0+Z 9.92°, H1+Z 5.84°다.
- 이 근거의 크기는 실제 초기 heading 오차에 달려 있다. 초기 오차가 3° 이하로 보장되면 H1+Z와의 차이는 후반부 1.2°, XY 2 cm다.

## 보조 결과: stress 조건

heading RMSE (°) / XY RMSE (cm), 전체 구간. RW2·RW3·SLIP·SF1은 측정 근거가 없는 값이므로 본문 근거로 쓰지 않는다.

| 조건 | H0+Z | H1+Z | H2 (ZUPT 없음) |
|---|---|---|---|
| RW1 | 2.9 / 25.6 | 2.6 / 13.5 | 2.5 / 11.6 |
| RW2 | 3.0 / 24.1 | 4.4 / 17.2 | 2.5 / 11.6 |
| RW3 | 18.9 / 65.9 | 18.6 / 51.6 | 3.7 / 13.0 |
| RW3 + 주기적 ZUPT | 3.7 / 27.6 | 3.9 / 16.9 | — |
| SLIP | 3.0 / 26.5 | 2.5 / 13.9 | 2.5 / 12.1 |
| SF1 | 14.2 / 77.4 | 10.9 / 40.9 | 2.5 / 11.7 |
| ALL | 21.1 / 113.0 | 11.0 / 36.9 | 2.8 / 12.4 |

- bias random walk는 주기적 ZUPT로 회복된다. 측정 근거가 있는 RW1은 I3과 같다.
- 휠 슬립은 heading이 gyro에서 오므로 세 방식 모두 거의 변하지 않는다.
- SF1은 A1·A2(순회전 8640°)에서 H0+Z가 34°까지 커진 결과다. B·C·C2·D에서는 3.0–5.4°다.

## H2+Z

- +Z arm은 $b_g$를 거의 고정한다($P_{bb}$와 $Q_{bb}$가 모두 작다). SF1에서 H2는 $b_g$의 사전 분산(0.01°/s)으로 scale factor 오차 일부를 흡수해 거울해가 0이고, H2+Z는 A1·A2에서 거울해가 2 seed씩 나온다(heading 5.2° / 4.0°, H2는 2.8° / 1.8°).
- $Q_{bb}$ 하한을 넣은 민감도 → [ZUPT_QBB_SENSITIVITY.csv](results/ZUPT_QBB_SENSITIVITY.csv). 6경로 평균 heading (°), 거울해 seed 합(120 중):

| 조건 | 하한 (°/s/√s) | H1+Z | H2+Z |
|---|---|---|---|
| I3 | 1e-4 | 4.2, 0 | 2.4, 0 |
| I3 | 1e-3 | 17.4, 39 | 3.6, 0 |
| SF1 | 1e-4 | 10.5, 25 | 2.8, 2 |
| SF1 | 1e-3 | 18.1, 44 | 3.6, 0 |
| ALL | 1e-4 | 11.1, 31 | 3.0, 2 |
| ALL | 1e-3 | 21.9, 46 | 3.9, 0 |

- 하한 1e-3에서 H2+Z의 거울해는 없어지지만 I3 heading이 2.25° → 3.6°로 나빠지고, H1+Z는 발산한다(I3 17.4°). 하한 1e-4는 거울해를 줄이지 못한다(SF1 4 → 2 seed).
- 따라서 $Q_{bb}$ 하한은 채택하지 않고 본문 비교를 H0+Z / H1+Z / H2로 둔다. H0+Z는 관측이 없어 하한의 영향을 받지 않는다.

## 패킷당 heading 오차 하한 (°)

h = 1.568 m, $\sigma_r$ = 0.07 m, $\sigma_s$ = 0.12, $\eta$는 station sweep 값(0.86–0.98) → [HEADING_BOUND_PER_PACKET.csv](results/HEADING_BOUND_PER_PACKET.csv)

- Dual-LP: $\sqrt{R_{ss}}/(2\eta\lvert\sin 2\Delta\rvert)$ (구간 $R_{ss}$, 모델 오차 포함)
- 태그 2개: $\sqrt{2}\sigma_r/(L\sin\theta\lvert\sin\alpha\rvert)$
- 태그 측 PDoA: $\sigma_\text{AoA}/(\sin\theta\lvert\sin\alpha\rvert)$ ($\sigma_\text{AoA}$ = 2.4°, 5°)
- 위치 결합(+pos): 위치 오차 $\sigma_\perp$ = 0.10 m를 제곱합으로 더한다. PDoA는 $\phi(\mathbf{p}) - \psi$를 관측하므로 $\sigma_\perp/\rho$, Dual-LP는 $\sigma_\perp\lvert\partial\psi_a/\partial x\rvert$(station sweep의 정렬 heading 기울기)다. 0.10 m는 H2의 XY RMSE(11.6 cm) 수준이다.

| 수평 거리 (θ) | Dual-LP 최적 | Dual-LP Δ=22.5° | Dual-LP +pos | 태그 2개 L=0.16 m | PDoA 2.4° | PDoA 2.4° +pos | PDoA 5° | PDoA 5° +pos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 m (0°) | 3.8 | 5.3 | 3.8 | 발산 | 발산 | 발산 | 발산 | 발산 |
| 0.5 m (18°) | 3.8 | 5.4 | 3.8 | 116.7 | 7.9 | 13.9 | 16.5 | 20.1 |
| 1.2 m (37°) | 4.9 | 7.0 | 4.9 | 58.3 | 3.9 | 6.2 | 8.2 | 9.5 |
| 2.0 m (52°) | 6.3 | 8.9 | 6.3 | 45.0 | 3.0 | 4.2 | 6.4 | 7.0 |
| 3.0 m (62°) | 6.4 | 9.1 | 6.4 | 40.0 | 2.7 | 3.3 | 5.6 | 6.0 |

각주:

1. Dual-LP "최적"은 $\lvert\sin 2\Delta\rvert = 1$이다. $\Delta = 22.5^\circ$에서는 $\sqrt{2}$배이고, 360° 안에 감도 null이 4개($\sin 2\Delta = 0$) 있다.
2. 태그 2개와 PDoA도 $\lvert\sin\alpha\rvert = 1$ 기준이다. 기선이 anchor 방향과 45°를 이루면 $\sqrt{2}$배이고, null이 2개($\sin\alpha = 0$) 있다.
3. PDoA가 Dual-LP(최적)보다 정밀해지는 수평 거리: 위치 결합 없이 0.89 m(2.4°) / 2.07 m(5°), 위치 결합을 넣으면 1.56 m / 2.48 m. Dual-LP를 $\Delta = 22.5^\circ$로 두고 PDoA를 최적 방위로 두면 1.05 m / 1.93 m다.
4. 6개 궤적 packet의 37–56 %가 1.5 m 안, 71–98 %가 2.5 m 안이다.
5. 태그 2개(L ≤ 0.30 m)는 8 m 안에서 Dual-LP를 넘지 못한다.
6. Dual-LP의 위치 결합 항은 0.2–0.7°로 작다. 다만 SWB-C가 y 방향 불변을 가정하므로 y 방향 의존성은 이 항에 없다. 5.0 m 행은 sweep 범위(−3.31–3.65 m) 밖이라 표에서 뺐다(CSV에는 끝 station 값으로 채워져 있다).

## 한계

- RT 단일 장면(sweep과 주행 동일), white packet 잡음 주입.
- 초기 heading 오차 3–10°는 가정이다. 실제 초기화 절차의 오차로 바꿔야 주 근거의 크기가 정해진다.
- 정지 Allan은 gyro z 출력이 3개 값으로 양자화되어 있어 실제 잡음을 과소평가할 수 있다.
- 패킷당 하한은 CRLB 유도가 아니라 위 식에 실측 잡음을 넣은 값이다. PDoA의 AoA 정확도(2.4°, 5°)는 문헌·제조사 수치다.
- seed별 결과(`ZUPT_COMPARE_PERSEED.csv`, 702 kB)는 올리지 않았다. 아래 명령으로 다시 만든다.

## 재실행

```bash
python -m pip install numpy pandas
python run_zupt_compare.py <F6_RF_PACKAGE_20261210 폴더> results
```

2026-12-10 실행: numpy 2.2.6, pandas 2.3.3. `results/`의 CSV 3개는 그 실행의 출력과 sha256이 같다.
