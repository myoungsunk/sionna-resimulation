# 가상 작업점 위치 오차 (L = 0, 0.5, 1, 2, 3 m): H0 / H1 / H2, 2026-12-21

> **이것은 가상 작업점 분석입니다. 실제 지게차(fork, end-effector) 실증이 아닙니다.** 기존 주행 기록의 추정 궤적과 reference 궤적에 같은 강체 lever arm을 붙여 계산한 값이고, mast 휨, 하중, 센서 장착 오프셋, 작업점의 높이 방향 오차는 들어 있지 않습니다.

질문: heading 개선이 로봇 본체에서 L m 앞에 있는 작업점의 위치 정확도에 얼마나 기여하는가. 추가 실측 없이 Paper 1 주행(Loop, Zigzag)과 보조 주행 B로 계산했습니다.

## 정의

각 RF epoch t, 각 seed에서

- 작업점: p_task = p_robot + R(ψ)[L, 0]ᵀ. 추정값은 (x̂, ŷ, ψ̂), 기준값은 reference 궤적 (x, y, ψ)로 계산합니다.
- 오차 벡터: e_task(L) = e_p + e_L
  - e_p = p̂ − p: 본체 위치 오차 (L = 0일 때의 작업점 오차와 같음)
  - e_L = L[u(ψ̂) − u(ψ)], u(a) = (cos a, sin a): heading 오차가 lever arm을 통해 만드는 오차. |e_L| = 2L|sin(e_ψ/2)| ≈ L|e_ψ|
- MSE 분해: |e_task|² = |e_p|² + |e_L|² + 2 e_p·e_L
- 진행 방향(종) / 측면(횡) 분해: 실제 heading ψ 기준으로 e_task를 나눕니다.
- seed별로 epoch 전체의 RMSE, median, p95를 구한 뒤 20 seed의 median과 IQR(25–75%)을 냅니다.

## 결과 요약

**Paper 1 두 주행 모두 모든 L에서 H2가 가장 작고, L = 3 m 작업점 RMSE는 Loop H0 0.81 m → H2 0.35 m, Zigzag 0.51 m → 0.18 m입니다.**

작업점 RMSE (seed median, m)

| Drive | Arm | L = 0 | 0.5 | 1 | 2 | 3 | p95 at L = 3 |
|---|---|---|---|---|---|---|---|
| Loop (paper) | H0 | 0.39 | 0.42 | 0.47 | 0.62 | 0.81 | 1.64 |
| | H1 | 1.03 | 1.11 | 1.28 | 1.77 | 2.35 | 4.62 |
| | H2 | 0.18 | 0.19 | 0.21 | 0.27 | 0.35 | 0.58 |
| Zigzag (paper) | H0 | 0.24 | 0.27 | 0.32 | 0.41 | 0.51 | 0.83 |
| | H1 | 0.22 | 0.26 | 0.29 | 0.37 | 0.45 | 0.70 |
| | H2 | 0.11 | 0.12 | 0.13 | 0.15 | 0.18 | 0.31 |
| B (supplementary) | H0 | 0.24 | 0.25 | 0.27 | 0.34 | 0.40 | 0.78 |
| | H1 | 0.35 | 0.37 | 0.41 | 0.55 | 0.72 | 1.31 |
| | H2 | 0.14 | 0.14 | 0.16 | 0.20 | 0.25 | 0.52 |

IQR, median, 종·횡 성분은 [task_point_summary.csv](results/task_point_summary.csv)에 있습니다. L = 0 값은 C6 kernel의 position RMSE와 같습니다(스크립트가 epoch 단위로 확인).

- **Heading 항은 L에 비례해서 커지고, 기울기가 곧 heading RMSE(rad)입니다.** L 1 m당 heading 항 RMS: Loop H0 0.22 m, H1 0.68 m, H2 0.09 m / Zigzag 0.11, 0.09, 0.04 m / B 0.10, 0.20, 0.07 m. H2는 Loop에서 H0 대비 1 m당 0.13 m를 줄입니다.
- **L이 커질수록 H2와 H0의 차이가 벌어집니다.** H0 − H2 감소량: Loop L = 0에서 0.21 m, L = 3에서 0.46 m / Zigzag 0.13 → 0.33 m / B 0.10 → 0.14 m.
- **비율로 보면 Paper 주행에서는 L이 커질수록 H2 이득이 조금 커지고, B에서는 조금 작아집니다.** 같은 seed끼리 H2/H0 RMSE 비: Loop 0.46 → 0.44, Zigzag 0.41 → 0.33, B 0.57 → 0.66 (L = 0 → 3 m, [paired_ratio.csv](results/paired_ratio.csv)). L이 크면 비율이 heading RMSE 비(Loop 0.42, Zigzag 0.31, B 0.68)에 가까워지기 때문입니다. B는 H2가 heading보다 본체 위치를 더 많이 줄인 주행입니다. H2가 H0보다 작은 seed 수는 모든 경우 20/20이고, Zigzag L ≥ 2 m만 19/20입니다.
- **H1(range만 추가)은 Loop와 B에서 L이 클수록 더 나빠집니다.** Loop H1 L = 3 m RMSE 2.35 m(p95 4.62 m)는 H0의 2.9배입니다. heading 진단에서 본 앵커 중심 전역 회전(Loop H1 heading RMSE 40.35°)이 lever arm을 타고 그대로 커진 결과입니다. Zigzag에서는 H1이 H0보다 조금 작습니다.
- **Heading 항이 본체 항과 같아지는 L(break-even)은 약 1.5–3 m입니다** ([break_even_L.csv](results/break_even_L.csv)): Loop H0 1.7, H1 1.5, H2 1.9 m / Zigzag 2.8, 2.2, 3.2 m / B 2.5, 1.7, 2.0 m. 이 거리보다 먼 작업점에서는 heading 오차가 본체 위치 오차보다 큰 몫을 차지합니다. L = 3 m에서 heading 항(|e_L|²)이 MSE의 36–74%입니다.
- **두 항은 서로 상쇄되지 않고 더해집니다.** 교차항 2e_p·e_L의 seed median이 모든 경우 양수이고 MSE의 4–40%입니다(Zigzag가 가장 큼: H0 29%, H1 40%, H2 23% at L = 3). DR에서는 heading drift가 본체 위치를 같은 쪽으로 밀어내기 때문으로 보입니다.
- **늘어나는 오차는 거의 전부 측면(횡) 방향입니다.** Loop H0의 횡 RMSE는 L = 0에서 0.28 m, L = 3에서 0.78 m이고 종 RMSE는 0.27 → 0.22 m로 거의 그대로입니다. H2 횡 RMSE는 0.11 → 0.32 m입니다.
- **주행 초반에는 H2가 H0보다 큰 구간이 있습니다.** 거리 bin 기준 Loop는 L = 0, 1 m에서 0–2 m, L = 3 m에서 0–1 m와 2–5 m이고, B는 L = 3 m에서 0–4 m입니다. Heading RMSE 분석에서 본 초반 구간(H0 오차가 아직 초기 σ 3° 수준일 때)과 같은 현상이 lever arm으로 커진 것입니다. Zigzag는 모든 bin에서 H2 ≤ H0입니다.

## 해석상 주의

- **분해는 기하학적 분해이지 원인 분해가 아닙니다.** DR과 EKF에서 본체 위치 오차 e_p 자체도 과거 heading 오차가 적분되어 생긴 부분이 큽니다. 따라서 "heading 항"은 현재 heading 오차가 lever arm으로 만드는 몫만 뜻합니다. H2의 본체 항 감소 중 일부도 heading 개선에서 올 수 있으므로, heading 항 감소만으로 heading 개선의 전체 효과를 읽으면 작게 잡힙니다.
- Reference 점은 필터가 추정하는 로봇 기준점(LiDAR map reference 궤적의 점)이고, 작업점은 그 점에서 로봇 진행 방향으로 L m입니다. 실제 fork 끝의 위치·높이와는 다릅니다.
- 평가는 RF epoch(약 0.3 s 간격)에서만 합니다.

## 그림

- [작업점 RMSE vs L](figures/task_point_rmse_vs_L.png) ([PDF](figures/task_point_rmse_vs_L.pdf)): 실선·점선은 전체 RMSE, 가는 점선(속 빈 marker)은 heading 항만. L = 0의 전체 값이 본체 위치 RMSE입니다.
- [MSE 분해 (L = 1, 3 m)](figures/task_point_mse_split.png) ([PDF](figures/task_point_mse_split.pdf)): 본체 |e_p|², heading |e_L|², 교차항 비율. 막대 위 숫자는 작업점 RMSE.
- [주행 거리 bin](figures/task_point_rmse_vs_distance_m.png), [경과 시간 bin](figures/task_point_rmse_vs_elapsed_s.png) (각각 PDF 있음): L = 0, 1, 3 m, 1 m / 60 s bin. 선은 20 seed bin RMSE의 median, 띠는 IQR입니다.

색과 선은 heading RMSE 분석과 같습니다: 회색 점선 H0, 파랑 H1, 빨강 H2.

## 설정

- **필터 실행**: [awpl_heading_rmse_vs_axes_20261221](../awpl_heading_rmse_vs_axes_20261221) (브랜치 claude/project-thread-25c1mz, commit 4d93b47)의 C6 snapshot과 run_diag.py의 값 복사 전용 patch를 그대로 import합니다. Paper 1 C6 설정: PRIMARY, M4 station model(22 stations), DYF off, ZUPT off, 같은 seed 10–29, box 시작점. 새 EKF 설정을 만들거나 CURRENT로 돌리지 않았습니다.
- **스크립트가 확인하는 것**: (1) patch한 실행의 heading 오차 배열과 seed별 RMSE가 원본 ekf.run과 bit 단위로 같음, (2) Loop·Zigzag heading RMSE median이 C6 Table I과 같음(Loop 12.67 / 40.35 / 5.36°, Zigzag 6.51 / 5.33 / 2.03°), (3) 여기서 다시 계산한 위치 오차와 heading 오차가 kernel이 내는 오차와 1e−9 이내로 같음, (4) epoch 배열이 원 분석의 epochs CSV와 같음.
- **Reference**: kernel과 같은 보간(LiDAR map reference x, y, yaw의 np.interp, yaw는 unwrap된 값으로 저장됨).
- **Bin**: 거리 1 m, 시간 60 s, 30 epoch 미만 bin 제외 (원 분석과 같음).

## 재현

```
pip install numpy==2.2.4 pandas==2.2.3 matplotlib
cd research/awpl_task_point_error_20261221
python -B code/run_task_point.py     # results/ (약 40 s)
python -B code/plot_task_point.py    # figures/
sha256sum -c SHA256SUMS
```

원 분석 폴더 [awpl_heading_rmse_vs_axes_20261221](../awpl_heading_rmse_vs_axes_20261221)가 같은 브랜치에 있어야 합니다. 입력 파일의 SHA256은 [receipt.json](results/receipt.json)에 있습니다.

## 파일

| 파일 | 내용 |
|---|---|
| [code/run_task_point.py](code/run_task_point.py) | 필터 실행, 작업점 오차, 분해, bin, break-even, paired ratio |
| [code/plot_task_point.py](code/plot_task_point.py) | 그림 |
| [results/task_point_summary.csv](results/task_point_summary.csv) | 주행 × arm × L: RMSE, median, p95, 본체·heading·교차항, 종·횡 RMSE (seed median, q25, q75) |
| [results/task_point_per_seed.csv](results/task_point_per_seed.csv) | seed별 값 |
| [results/task_point_binned.csv](results/task_point_binned.csv) | 거리·시간 bin별 작업점 RMSE |
| [results/break_even_L.csv](results/break_even_L.csv) | heading 항 = 본체 항이 되는 L |
| [results/paired_ratio.csv](results/paired_ratio.csv) | 같은 seed의 H2/H0, H2/H1 RMSE 비 |
| [results/epochs_*.csv](results) | epoch별 seed median \|e_task\| (arm × L) |
| [results/receipt.json](results/receipt.json) | 입력 SHA256, 버전, 실행별 heading·position RMSE |
