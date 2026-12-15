# C6 EKF · B Loop & C2 Zigzag · H0 / H1 / H2

[전체 결과](summary.csv) · [시드별 결과](per_seed.csv) · [짝지은 비교](paired.csv) · [재현 코드](scripts/replay.py) · [입력과 실행 기록](manifest.json)

**C6에서 거리 관측에 편파를 추가하니 두 궤적 모두 방위와 위치 오차가 줄었습니다.** PRIMARY 기준으로 방위 RMSE는 B Loop에서 50.2%, C2 Zigzag에서 63.6% 줄었고 위치 RMSE는 각각 43.4%, 51.1% 줄었습니다.

![H1 대비 H2의 방위 및 위치 RMSE 감소율](figure.svg)

### H0·H1·H2 재실행 결과

논문과 같은 R2 시작점에서 초기값 시드 20개(10~29)를 짝지어 비교했습니다. 표는 시드별 RMSE의 중앙값입니다. H0는 바퀴 오도메트리와 자이로를 쓰고 정지 시 자이로 바이어스를 보정합니다. H1은 여기에 UWB 거리를, H2는 H1에 편파 관측값 \(s\)를 추가합니다.

| 궤적 | 조건 | 방위 RMSE | 위치 RMSE | 마지막 60초 방위 RMSE | NEES₃ 중앙값 |
|---|---|---:|---:|---:|---:|
| B Loop | H0 공통 | 5.02° | 24.69 cm | 8.83° | 2.31 |
| B Loop | H1 공통 | 7.70° | 24.55 cm | 11.85° | 5.51 |
| B Loop | H2 CURRENT | **3.77°** | **13.46 cm** | 5.82° | 7.39 |
| B Loop | H2 PRIMARY | 3.83° | 13.89 cm | **4.51°** | 6.87 |
| C2 Zigzag | H0 공통 | 7.47° | 31.12 cm | 11.08° | 3.71 |
| C2 Zigzag | H1 공통 | 5.80° | 23.80 cm | 8.09° | 4.66 |
| C2 Zigzag | H2 CURRENT | 3.41° | 13.89 cm | **0.90°** | 5.43 |
| C2 Zigzag | H2 PRIMARY | **2.11°** | **11.63 cm** | 1.52° | 3.78 |

### H1 대비 편파 관측의 효과

| 궤적 | H2 보정 | 방위 RMSE 감소 | 위치 RMSE 감소 | 두 지표 모두 개선된 시드 |
|---|---|---:|---:|---:|
| B Loop | CURRENT | 3.93° (51.0%) | 11.09 cm (45.2%) | 19/20 |
| B Loop | PRIMARY | 3.87° (50.2%) | 10.66 cm (43.4%) | 19/20 |
| C2 Zigzag | CURRENT | 2.38° (41.1%) | 9.91 cm (41.6%) | 20/20 |
| C2 Zigzag | PRIMARY | 3.69° (63.6%) | 12.16 cm (51.1%) | 20/20 |

감소율은 반올림 전 중앙값으로 계산했습니다.

**B Loop에서는 CURRENT가 근소하게 앞섰습니다.** 전체 구간에서 방위 RMSE가 PRIMARY보다 0.06°, 위치 RMSE가 0.43 cm 낮았습니다. 다만 마지막 60초에는 PRIMARY의 방위 RMSE가 20개 시드 모두에서 더 낮았습니다. B에서는 거리만 추가한 H1의 방위 오차가 H0보다 커졌기 때문에 편파의 효과를 해석할 때 H0도 함께 봐야 합니다. H2 PRIMARY는 H0보다도 방위 RMSE가 23.6%, 위치 RMSE가 43.7% 낮았습니다.

**C2에서는 PRIMARY가 앞섰습니다.** CURRENT보다 방위 RMSE가 1.30°(38.2%), 위치 RMSE가 2.26 cm(16.2%) 낮았습니다. 방위는 20개 시드 모두에서, 위치는 18개 시드에서 개선됐습니다. 마지막 60초 방위는 CURRENT가 더 좋았습니다.

C6의 M5 모델, 22개 스테이션, 연속 분산, \(\kappa_r=6.98\), \(\kappa_s=7.309\)를 고정했습니다. H0·H1은 두 보정에서 시드별 오차 시계열이 일치했고 H2 PRIMARY도 기존 C6 결과를 재현했습니다. CURRENT와 PRIMARY는 각각의 편파 관측값·스윕 모델·분산을 함께 적용했습니다. 평가 시작점을 `box`로 바꿔도 전체 구간 순위는 같았습니다. 각 궤적의 주행 기록은 하나씩이며 20개 시드는 초기값에 따른 차이를 확인하는 데 썼습니다.

## Reproduction

This snapshot extends [the original C6 archive](../cir_ekf_b_c2_20261215) and uses the [CURRENT and PRIMARY calibration tables](../awpl_rxlevel_recal_mw_20261213). The source commit is [b4209d8](https://github.com/myoungsunk/sionna-resimulation/commit/b4209d8d1e39ef1cbf40d0d8b30711d3edf6f5c7). No additional CIR purification is applied. The 6.98 multiplier is fixed for this comparison.

To check the tables alone, run `python -B scripts/check.py` in this directory with Python 3.11 or newer. No raw logs or third-party packages are needed for this step.

For the full replay, use a trusted checkout with Git LFS. The upstream code loads archived pandas pickle files. Use a short checkout path and LF line endings. The following commands start in the repository root. The archived Python environment is recorded in [manifest.json](manifest.json).

```sh
git lfs pull --include="research/cir_ekf_b_c2_20261215/stage/**,research/awpl_rxlevel_recal_mw_20261213/**"
cd research/c6_polarization_b_c2_20261215
python -m pip install -r ../cir_ekf_b_c2_20261215/requirements.txt
python -B -X utf8 scripts/check.py
python -B -X utf8 scripts/replay.py B R2
python -B -X utf8 scripts/replay.py C2 R2
python -B -X utf8 scripts/replay.py B box
python -B -X utf8 scripts/replay.py C2 box
```

Each replay prints medians, checks all 120 seed rows for its route and window, and leaves the published tables unchanged. The original UTC times in the manifest refer to the first run. All four replay commands were checked against those saved values. The package contains implementation checks only. Uploading these results does not establish independent validation or manuscript adoption.

### Reading the tables

- [summary.csv](summary.csv) has 24 conditions. Each row gives the median and worst value over 20 initializations. Range and polarization counts are per seed. Rejection counts sum over all seeds.
- [per_seed.csv](per_seed.csv) has 480 rows. The key is `run, basis, arm, calibration, seed`. Heading is in degrees, horizontal position in centimeters, and NEES uses the three pose components.
- [paired.csv](paired.csv) has 16 comparisons. The percentage is 100 × (1 − candidate median / baseline median). Positive values indicate lower RMSE. The paired median columns instead take the median of the 20 within-seed differences. Wins require a strictly lower error.
- [figure.svg](figure.svg) uses only R2 H1-to-H2 percentage reductions from [paired.csv](paired.csv). The box analysis changes both initialization time and evaluation interval. Each route is one partial R13 record.
