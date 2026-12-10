# AWPL 기준 시스템 비교: ZUPT · 태그 2개 · 태그 측 PDoA (F6 복도 RT)

`awpl_swbc_ekf_rss_20261210`과 같은 관측·필터에 ZUPT와 stress 조건만 추가해, dual-LP(SWB-C + range, H2)를 DR+ZUPT, range+ZUPT와 6개 궤적에서 비교했다. **초기 heading 오차 3°와 이상적 ZUPT에서는 H1+ZUPT(2.6°)와 H2(2.5°)의 heading 차이가 없다.** H2의 이점은 조건 변화에 둔감하다는 점(9개 조건에서 2.5–3.7° / 11.6–13.0 cm)과 ZUPT가 필요 없다는 점이다. RT 결과이며 sweep과 주행이 같은 장면이다.

## 설정

- 입력: `F6_RF_PACKAGE_20261210` (원시 H 배열은 저장소에 없다). FP 규칙, SWB-C 식별, 구간 $R_{ss}$·$R_{rr}$, EKF 상태 $[x, y, \psi, b_g]$, 20 seed, packet 잡음(s 0.12 / range 0.07 m), gyro ARW 0.015°/√s는 기존 스크립트와 같다.
- 달라진 점: 난수를 벡터화했고 process 잡음을 arm 사이에 공유한다. 추가 전 재현값은 기존 표와 일치한다(A2 H2 1.45° / 13.6 cm, 기존 1.43° / 13.5 cm).
- **ZUPT(+Z):** 초기 gyro bias = 0이고 필터가 그 값을 안다(가장 유리한 가정). ZUPT가 없는 arm은 bias $\mathcal{N}(0, 0.01^\circ/\text{s})$ 미지.
- **주기적 ZUPT(+Zp):** 120 s마다 5 s 정지, bias 관측 $\sigma = \text{ARW}/\sqrt{5}$. 주행 데이터에 정지 구간이 없어 이렇게 모델링했다.
- **arm:** H0 DR, H1 +range, H2 +range +s.

| 조건 | 내용 | 근거 |
|---|---|---|
| I3 / I5 / I10 | 초기 heading 오차 크기 3 / 5 / 10°(seed마다 부호 무작위) | 가정 |
| RW1 | bias random walk 1.4e-5 °/s/√s | TB3 정지 Allan(gyro z, 171 s까지 bias 바닥 없음)의 상한 |
| RW2 / RW3 | 1e-4 / 1e-3 °/s/√s | stress 가정 |
| SLIP | 이동 step의 5 %에서 바퀴 거리 10–30 % 과대(필터 미반영) | stress 가정 |
| SF1 | gyro scale factor 오차 1 %(seed마다, 필터 미반영) | stress 가정 |
| ALL | I10 + RW2 + SLIP + SF1 | — |

## 결과 (6경로 평균, 20 seed 중앙값)

heading RMSE (°) / XY RMSE (cm) → [ZUPT_COMPARE_SUMMARY.csv](results/ZUPT_COMPARE_SUMMARY.csv)

| 조건 | DR+ZUPT | H1+ZUPT | H2 (ZUPT 없음) |
|---|---|---|---|
| I3 | 3.0 / 25.9 | 2.6 / 13.6 | 2.5 / 11.6 |
| I5 | 5.0 / 38.3 | 3.4 / 17.5 | 2.6 / 11.6 |
| I10 | 10.0 / 70.0 | 4.2 / 16.1 | 2.6 / 11.6 |
| RW1 | 2.9 / 25.6 | 2.6 / 13.5 | 2.5 / 11.6 |
| RW2 | 3.0 / 24.1 | 4.4 / 17.2 | 2.5 / 11.6 |
| RW3 | 18.9 / 65.9 | 18.6 / 51.6 | 3.7 / 13.0 |
| RW3 + 주기적 ZUPT | 3.7 / 27.6 | 3.9 / 16.9 | — |
| SLIP | 3.0 / 26.5 | 2.5 / 13.9 | 2.5 / 12.1 |
| SF1 | 14.2 / 77.4 | 10.9 / 40.9 | 2.5 / 11.7 |
| ALL | 21.1 / 113.0 | 11.0 / 36.9 | 2.8 / 12.4 |

- I3에서 경로 B는 H2(5.0°)가 DR+ZUPT(3.0°)와 H1+ZUPT(3.9°)보다 나쁘다.
- 초기 heading 오차는 ZUPT가 못 잡는다. I10의 후반부 heading RMSE는 H1+ZUPT 3.5°, H2 1.7°다.
- bias random walk는 주기적 ZUPT로 회복되므로 차별점으로 약하다. 측정 근거가 있는 RW1은 I3과 같다.
- 휠 슬립은 heading이 gyro에서 오므로 세 방식 모두 거의 변하지 않는다.
- SF1은 A1·A2(순회전 8640°)에서 DR+ZUPT가 34°까지 커진 결과다. B·C·C2·D에서는 3.0–5.4°다.
- H2에 ZUPT를 더해도 거의 같다(2.3–3.6°).

## 패킷당 heading 오차 하한 (°)

h = 1.568 m, $\sigma_r$ = 0.07 m, $\sigma_s$ = 0.12, $\eta$는 station sweep 값(0.86–0.98). 방위는 각 방식의 최적 조건 → [HEADING_BOUND_PER_PACKET.csv](results/HEADING_BOUND_PER_PACKET.csv)

- Dual-LP: $\sqrt{R_{ss}}/(2\eta)$ (구간 $R_{ss}$, 모델 오차 포함)
- 태그 2개: $\sqrt{2}\sigma_r/(L\sin\theta)$
- 태그 측 PDoA: $\sigma_\text{AoA}/\sin\theta$ ($\sigma_\text{AoA}$ = 2.4°, 5°)

| 수평 거리 (θ) | Dual-LP | 태그 2개 L=0.16 m | 태그 2개 L=0.30 m | PDoA 2.4° | PDoA 5° |
|---|---:|---:|---:|---:|---:|
| 0 m (0°) | 3.8 | 발산 | 발산 | 발산 | 발산 |
| 0.5 m (18°) | 3.8 | 116.7 | 62.2 | 7.9 | 16.5 |
| 1.2 m (37°) | 4.9 | 58.3 | 31.1 | 3.9 | 8.2 |
| 2.0 m (52°) | 6.3 | 45.0 | 24.0 | 3.0 | 6.4 |
| 5.0 m (73°) | 6.5 | 37.2 | 19.8 | 2.5 | 5.2 |

- 태그 2개는 8 m 안에서 Dual-LP를 넘지 못한다.
- 태그 측 PDoA는 수평 거리 0.89 m(AoA 2.4°)–2.07 m(AoA 5°) 밖에서 Dual-LP보다 정밀하다. 6개 궤적 packet의 21–34 %가 0.9 m 안, 54–76 %가 2.0 m 안이다.
- PDoA는 $\phi - \psi$를 관측하므로 heading을 얻으려면 위치가 필요하다.

## 한계

- RT 단일 장면(sweep과 주행 동일), white packet 잡음 주입.
- RW2·RW3·SLIP·SF1은 측정 근거가 없는 stress 값이다.
- 정지 Allan은 gyro z 출력이 3개 값으로 양자화되어 있어 실제 잡음을 과소평가할 수 있다.
- 패킷당 하한은 CRLB 유도가 아니라 위 식에 실측 잡음을 넣은 값이다. PDoA의 AoA 정확도(2.4°, 5°)는 문헌·제조사 수치다.
- seed별 결과(`ZUPT_COMPARE_PERSEED.csv`, 702 kB)는 올리지 않았다. 아래 명령으로 다시 만든다.

## 재실행

```bash
python -m pip install numpy pandas
python run_zupt_compare.py <F6_RF_PACKAGE_20261210 폴더> results
```

2026-12-10 실행: numpy 2.2.6, pandas 2.3.3. `results/`의 CSV 2개는 그 실행의 출력과 sha256이 같다.
