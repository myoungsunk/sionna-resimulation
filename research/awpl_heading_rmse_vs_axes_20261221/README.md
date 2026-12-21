# Heading RMSE vs 주행 거리·경과 시간·누적 회전량·앵커 거리 (H0 / H1 / H2), 2026-12-21

질문: 기존 DR 시스템(H0)은 주행이 길어질 때 실제로 어떻게 나빠지고, DR + Range(H1), DR + Range + Dual-LP(H2)는 같은 조건에서 어떤가.

## 결과 요약

**Loop에서 H0 heading RMSE는 처음 1 m 구간 2.4°에서 29–30 m 구간 25.1°로 커졌고, H2는 같은 구간에서 2.1° → 5.3°였으며 전 구간 최대 8.0°였습니다.**

| Drive | 길이 | H0 첫 bin → 마지막 bin | H1 첫 → 마지막 | H2 첫 → 마지막 (최대) | H0 증가율 |
|---|---|---|---|---|---|
| Loop (paper) | 29.7 m, 1446 s, 1835° | 2.4° → 25.1° | 2.3° → 73.3° | 2.1° → 5.3° (8.0°) | 0.76°/m, 0.94°/min, 1.26°/100° |
| Zigzag (paper) | 6.6 m, 368 s, 431° | 3.0° → 9.9° | 3.0° → 7.1° | 2.0° → 1.9° (2.7°) | 1.19°/m, 1.28°/min, 1.76°/100° |
| B (supplementary) | 15.4 m, 787 s, 874° | 2.4° → 9.8° | 2.4° → 17.1° | 2.9° → 6.5° (6.5°) | 0.57°/m, 0.69°/min, 1.06°/100° |

(거리 축 1 m bin 기준. 증가율은 bin 중앙값의 직선 기울기, [growth_slopes.csv](results/growth_slopes.csv).)

- **H0는 세 주행 모두 거리·시간·회전량에 따라 거의 단조 증가합니다.** 신호 있는 오차(seed별 signed error)를 시간 하나로 직선 맞춤하면 잔차 RMS가 Loop 1.0°, Zigzag 0.4°, B 0.5°로 작아서, DR heading 오차는 대부분 일정한 기울기의 drift입니다(Loop −0.97°/min, Zigzag +1.46°/min, B −0.83°/min, [signed_error_fit.csv](results/signed_error_fit.csv)). 부호가 주행(세션)마다 다릅니다.
- **H2는 주행이 길어져도 커지는 추세가 없습니다.** H2 기울기는 Loop 0.13°/m, Zigzag 0.02°/m, B 0.00°/m입니다. 다만 bin 사이 변동은 커서(Loop 0.4°–8.0°) 구간에 따라 오르내립니다.
- **초반에는 H2가 H0보다 나쁜 구간이 있습니다.** Loop는 1–5 m(60–300 s), B는 0–7 m(0–360 s)에서 H2 median이 H0보다 큽니다. H0가 아직 초기 오차(σ 3°) 수준일 때 H2는 RF 관측 오차가 바로 들어오기 때문으로 보입니다. Zigzag는 모든 bin에서 H2 < H0입니다.
- **H1(range만 추가)은 Loop와 B에서 H0보다 나빠집니다.** Loop는 1 m, B는 3 m 이후 모든 bin에서 H0보다 크고, 차이는 둘 다 6 m 무렵부터 뚜렷합니다. Loop에서 mirror 해(bin RMSE > 30°)로 간 seed가 11 m에서 2개, 30 m에서 19/20개입니다. 이것은 C6 Table I의 Loop H1 40.35°와 같은 현상입니다.
- **앵커 수평 거리 축에서는 H0·H1이 거의 평평합니다.** 각 거리 bin에 주행 전체 시간대의 epoch가 섞이기 때문에, 시간에 따라 커지는 H0 오차가 모든 bin에 고르게 들어갑니다. 이 축은 H2의 거리 의존성을 보는 용도로만 읽어야 합니다. Loop H2는 0.25–1.75 m에서 4.9–5.1°, 2.0–2.25 m에서 6.0°로 먼 곳에서 조금 커집니다. Zigzag H2는 1.25–1.75 m에서 0.8–1.0°로 가장 작고 근거리(0.5–1.0 m)에서 2.5–2.8°입니다.

## 그림

- [전체 4×3](figures/heading_rmse_vs_axes_all.png) ([PDF](figures/heading_rmse_vs_axes_all.pdf))
- 축별: [주행 거리](figures/heading_rmse_vs_distance_m.png), [경과 시간](figures/heading_rmse_vs_elapsed_s.png), [누적 회전량](figures/heading_rmse_vs_rotation_deg.png), [앵커 수평 거리](figures/heading_rmse_vs_anchor_dist_m.png) (각각 PDF 있음)

선은 20 seed bin RMSE의 median, 띠는 IQR(25–75%)입니다. y축은 log입니다. 회색 점선 H0, 파랑 H1, 빨강 H2.

## 설정

- **Filter와 calibration**: Paper 1 C6 release 그대로 ([analysis/awpl-c6-range-error-20261217](https://github.com/myoungsunk/sionna-resimulation/tree/analysis/awpl-c6-range-error-20261217/research/awpl_c6_range_error_20261217), commit 1c66685). PRIMARY, M4 station model(22 stations), fixed b0 range model, κ_r 7.16, κ_s 8.76, DYF off, ZUPT off, NIS gate 10.83. 필요한 파일만 [c6_snapshot](c6_snapshot)에 복사했고, release의 SHA256SUMS와 byte 단위로 같은 것을 확인했습니다.
- **같은 조건**: 세 arm 모두 같은 입력, 같은 seed 10–29(초기 위치 σ 0.1 m, heading σ 3°), 같은 box 시작점, 같은 평가 epoch(RF transaction마다 하나)입니다. 스크립트가 epoch 배열이 세 arm에서 같은지 확인합니다.
- **재현 확인**: Loop·Zigzag의 전체 구간 heading RMSE median이 C6 Table I과 소수 둘째 자리까지 같습니다(Loop 12.67 / 40.35 / 5.36°, Zigzag 6.51 / 5.33 / 2.03°). 스크립트가 assert로 확인합니다.
- **Ground truth**: C6 입력의 reference 궤적(map 기준 LiDAR ICP).

### 축 정의 (각 RF epoch t에서)

| 축 | 정의 | 출처 |
|---|---|---|
| 주행 거리 | 시작점 이후 Σ\|ds\| | wheel odometry (필터 입력 U) |
| 경과 시간 | t − t0 | 필터 시간 |
| 누적 회전량 | 시작점 이후 Σ\|½(ω_k + ω_{k−1})Δt\| | gyro (필터가 적분하는 증분과 같음). 제자리 회전 포함 |
| 앵커 수평 거리 | reference (x, y)와 앵커 (3.311, 0.010) m 사이 거리 | reference 궤적 |

### Bin 폭

| 축 | 폭 | 근거 |
|---|---|---|
| 주행 거리 | 1 m | 가장 짧은 Zigzag(6.6 m)도 7개 bin. Loop 평균 속도 약 2 cm/s라 1 m ≈ 40–90 s, bin당 99–305 epoch |
| 경과 시간 | 60 s | Zigzag 368 s에 6개 bin, bin당 약 200 epoch(0.3 s 간격) |
| 누적 회전량 | 90° | Zigzag 431°에 5개 bin, bin당 76–542 epoch |
| 앵커 수평 거리 | 0.25 m | 앵커 기준 거리 범위(Loop 0.25–2.25 m, Zigzag 0–2.75 m)에 8–11개 bin |

30 epoch(약 9 s) 미만 bin은 버립니다. 각 bin에서 seed별로 heading error의 RMSE를 구한 뒤 20 seed의 median과 IQR을 냅니다. epoch 수는 [binned_heading_rmse.csv](results/binned_heading_rmse.csv)의 `n_epochs`에 있습니다.

## 주행 데이터

| 이름 | 구분 | 기록 | 시작점 | 입력 |
|---|---|---|---|---|
| Loop | Paper 1 | R30 b_loop3 | box (C6 `win[0]`) | C6 `inputs/Loop.npz` |
| Zigzag | Paper 1 | R13 C2 | box (C6 `win[0]`, 첫 꼭짓점) | C6 `inputs/Zigzag.npz` |
| B | 보조 (논문 기준 아님) | R13 b_loop3, 2026-12-10, 두 번째 바퀴 일부 포함 | box: reference x > 1.25 m 첫 시점([start_box_20261214/box.py](https://github.com/myoungsunk/sionna-resimulation/tree/analysis/awpl-c6-range-error-20261217)의 b_loop3 규칙). p01 + 48.9 s로 기존 BOX_OFFSET 49.8 s와 0.9 s 차이 | [code/prep_B.py](code/prep_B.py)가 C6가 Zigzag를 만든 방식 그대로(rosbag /imu·/odom, map ICP truth, `rf_txn_B_recal.csv`의 s_PRIMARY) [supplementary_inputs/B.npz](supplementary_inputs) 생성 |

B에는 Paper 1 C6 calibration을 그대로 적용했습니다. B의 기존 결과([c6_polarization_b_c2_20261215](https://github.com/myoungsunk/sionna-resimulation/tree/analysis/awpl-c6-range-error-20261217/research/c6_polarization_b_c2_20261215))는 R2 시작, M5, κ 6.98/7.309 조건이라 숫자가 다릅니다.

**넣지 않은 실측 주행**: R30 c2orig, c2a, c2s, c2t, b_seam055와 12/11 short-route 7개(S1/S2 R18, A1/A2 R19B, A2/C2S/B_SEAM R20). RF transaction 표(`rf_txn_r30_*_v6.csv`)와 reference 궤적(`*_rf_map.csv`)은 저장소에 있지만, odometry·gyro 입력은 commit 1690fb5b의 drive log(rosbag)에서 새로 뽑아야 하고 box 시작점 규칙도 정해져 있지 않습니다. 대부분 몇 분짜리 짧은 주행이라 "길어질 때" 질문에는 Loop·B가 더 직접적입니다. 필요하면 같은 방식으로 추가할 수 있습니다.

## 한계

- 주행 기록은 경로마다 하나입니다. 20 seed는 초기값만 바꾸므로 IQR은 초기값 민감도이고, 주행 반복에 따른 변동이 아닙니다.
- 한 주행 안에서 거리·시간·회전량은 모두 시간에 따라 증가하므로 서로 분리되지 않습니다. Loop와 B는 시간과 signed 회전량의 상관이 −0.995, −0.980이라 gyro bias와 scale factor를 나눠 추정할 수 없습니다([signed_error_fit.csv](results/signed_error_fit.csv)의 `t_rot_*` 열은 Zigzag(상관 0.14)에서만 의미가 있습니다). 주행 간 H0 증가율도 °/m, °/min, °/100° 어느 단위로도 1.7–2.1배 차이가 나서, 이 세 주행만으로 어느 축이 원인인지 말할 수 없습니다.
- H2 시계열은 bin 사이 변동이 커서 직선 기울기는 추세 요약일 뿐입니다.
- 앵커 거리 축은 위 요약의 이유로 H0·H1 해석에 쓰지 않습니다.
- signed_error_fit은 H0에 대해서만 물리적 의미(drift)가 있습니다. H1·H2 행은 참고용입니다.

## 재현

```sh
python -m pip install numpy==2.2.4 pandas==2.2.3 matplotlib
python -B code/run_axes.py      # 9 runs (3 drives × 3 arms), results/
python -B code/plot_axes.py     # figures/
# B 입력을 다시 만들 때만 (scipy 필요, LFS pull 된 C6 branch checkout 경로):
python -B code/prep_B.py <checkout of analysis/awpl-c6-range-error-20261217>
```

Linux, Python 3.13, NumPy 2.2.4, pandas 2.2.3에서 실행했습니다. 저장소의 Git LFS 용량이 초과되어 있어서, 이 폴더의 입력 NPZ 3개(합계 약 1.1 MB)는 폴더 안의 `.gitattributes`로 LFS를 끄고 일반 Git 파일로 올렸습니다. 따라서 LFS 없이 clone만 해도 재현됩니다.

## 파일

| 파일 | 내용 |
|---|---|
| [results/binned_heading_rmse.csv](results/binned_heading_rmse.csv) | route × axis × bin: epoch 수, arm별 median, q25, q75, mirror seed 수(bin RMSE > 30°) |
| [results/whole_drive_summary.csv](results/whole_drive_summary.csv) | 전체 구간 heading RMSE와 주행 길이 |
| [results/growth_slopes.csv](results/growth_slopes.csv) | bin median의 직선 기울기, 첫·마지막·최대 bin |
| [results/signed_error_fit.csv](results/signed_error_fit.csv) | signed heading error의 seed별 직선 맞춤(시간, 시간 + 회전량) median |
| results/epochs_{Loop,Zigzag,B}.csv | epoch별 네 축 값과 arm별 seed-median \|error\| |
| (생성만) results/heading_error_{Loop,Zigzag,B}.npz | `run_axes.py --save-errors`로 만드는 epoch × seed signed heading error (deg). 커밋하지 않음 |
| [results/receipt.json](results/receipt.json) | 입력 hash, bin 설정, run별 median과 gate hash |
| [SHA256SUMS](SHA256SUMS) | 이 폴더 파일의 SHA-256 |
