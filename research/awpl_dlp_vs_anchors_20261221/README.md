# Dual-LP 편파 관측 vs 앵커 추가 설치 (DR / DR+1R / DR+1R+Dual-LP / DR+2·3·4R), 2026-12-21

질문: 같은 배치 조건·측정 주기·통신 점유율·거리 오차 환경에서, Dual-LP 편파 관측(s)이 range 앵커 몇 개에 해당하는가.

## 결과 요약

**답은 주행과 환경에 따라 다릅니다. Zigzag에서는 heading 기준 Dual-LP가 모든 환경에서 앵커 4개보다 좋았고, Loop에서는 실측 잡음(E0) 기준 앵커 약 2개(추가 앵커 약 1개)에 해당했습니다.**

Heading RMSE, 같은 통신 점유율(ranging transaction 0.6 s당 1회, 1.63 slot/s), 무작위 배치 8개 median. 단위 deg.

| Drive | 환경 | DR | DR+1R | DR+1R+DLP | DR+2R | DR+3R | DR+4R | DLP 등가 앵커 수 |
|---|---|---|---|---|---|---|---|---|
| Loop | E0 실측 잡음 | 12.67 | 40.35 | **4.04** | 3.58 | 2.94 | 2.80 | 1.99 (추가 1.0개) |
| Loop | E1 Gaussian LOS | 12.67 | 19.95 | **6.21** | 2.69 | 2.09 | 1.97 | 1.80 (추가 0.8개) |
| Loop | E2 harsh | 12.67 | 78.76 | **4.65** | 12.24 | 7.46 | 5.29 | > 4 |
| Zigzag | E0 실측 잡음 | 6.51 | 5.33 | **2.12** | 3.93 | 3.60 | 3.83 | > 4 |
| Zigzag | E1 Gaussian LOS | 6.51 | 3.83 | **1.98** | 3.69 | 3.66 | 3.33 | > 4 |
| Zigzag | E2 harsh | 6.51 | 8.46 | **3.15** | 8.12 | 6.53 | 5.78 | > 4 |

Position RMSE (m), 같은 조건:

| Drive | 환경 | DR | DR+1R | DR+1R+DLP | DR+2R | DR+3R | DR+4R | DLP 등가 앵커 수 |
|---|---|---|---|---|---|---|---|---|
| Loop | E0 | 0.393 | 1.026 | **0.149** | 0.133 | 0.118 | 0.119 | 1.98 |
| Loop | E1 | 0.393 | 0.545 | **0.192** | 0.106 | 0.084 | 0.079 | 1.81 |
| Loop | E2 | 0.393 | 1.784 | **0.228** | 0.342 | 0.232 | 0.167 | 3.05 |
| Zigzag | E0 | 0.237 | 0.220 | **0.111** | 0.130 | 0.119 | 0.124 | > 4 |
| Zigzag | E1 | 0.237 | 0.142 | **0.109** | 0.111 | 0.108 | 0.108 | 2.64 |
| Zigzag | E2 | 0.237 | 0.408 | **0.201** | 0.330 | 0.271 | 0.265 | > 4 |

"등가 앵커 수"는 range 앵커 총수입니다(실측 앵커 A1 포함). 추가 앵커 수 = 등가 − 1. 정의는 아래 [등가 앵커 수](#등가-앵커-수)에 있습니다. 전체 표는 [equivalence.csv](results/equivalence.csv).

- **Loop에서 앵커가 2개 이상이면 DR+1R의 실패가 사라집니다.** Loop DR+1R은 E0에서 20 seed 중 15개가 mirror 해(heading RMSE > 30°)로 갔고, E2에서는 8개 잡음 realization 중 6개가 20/20 seed mirror였습니다. A1과 일직선이 아닌 앵커를 하나만 더해도 앵커 중심 전역 회전이 고정되어 E0 3.6°, E1 2.7°로 내려갑니다. Dual-LP도 같은 실패를 없애지만(4.0°) 두 번째 앵커만큼은 아닙니다.
- **복도 중심선에만 앵커를 더하면 그 효과가 약합니다.** Loop E0에서 중심선(line) 배치는 DR+2R 6.5°, DR+3R 4.6°라서 Dual-LP 등가가 3.5개(추가 2.5개)입니다. 벽 쪽 엇갈림(stagger) 배치는 2.0개입니다.
- **Zigzag에서는 앵커를 더해도 heading이 3.3–3.9°에서 거의 줄지 않습니다.** 위치는 앵커 수에 따라 좋아지지만 heading은 앵커 4개에서도 Dual-LP(2.0–2.1°)보다 큽니다. 무작위 배치 8개 각각과 짝지어 비교해도 E0·E1에서는 8/8 배치에서 Dual-LP가 앵커 2·3·4개보다 heading이 작거나 같았습니다([paired_layout_wins.csv](results/paired_layout_wins.csv)).
- **거리 오차가 커지고 NLOS 편향이 섞이면(E2) Dual-LP가 상대적으로 유리해집니다.** Loop E2 heading은 DLP 4.6°, DR+4R 5.3°입니다. 같은 E2에서 위치는 DR+3R(0.232 m)이 DLP(0.228 m)와 비슷합니다.
- **E1(무편향 Gaussian range)에서는 앵커 쪽이 가장 유리합니다.** 이 환경은 range 잡음이 필터 모델과 정확히 맞고 s는 실측이라서 비교가 앵커 쪽으로 기울어 있습니다(아래 한계 참고). 이 조건에서도 Zigzag heading은 DLP가 앵커 4개보다 좋았습니다.
- **통신 점유율을 바꿔도 결론은 같습니다.** 앵커마다 1.67 Hz로 측정해 점유율이 앵커 수에 비례하게 늘어나는 경우(rate, DR+4R 6.5 slot/s)와 실측 방식대로 s를 모든 RF epoch에서 쓰는 Dual-LP(3.28 slot/s)를 비교해도 Loop E0 heading 등가 1.96, Zigzag는 모든 환경에서 > 4입니다([fig_heading_rate.png](figures/fig_heading_rate.png)).
- **실측 데이터에서는 s를 ranging slot에만 써도 성능이 같거나 좋았습니다.** Loop E0 heading 4.04°(s_rng, 1.63 slot/s) vs 5.36°(s_all, 실측 방식, 3.28 slot/s), Zigzag 2.12° vs 2.03°. 즉 Dual-LP는 DR+1R과 같은 통신 점유율에서 이 성능을 냅니다.

정리하면, 이 복도·이 두 주행 기준으로 Dual-LP의 가치는 "회전 모호성을 푸는 두 번째 앵커 하나"(Loop, 양호한 range)에서 "앵커 4개 이상"(Zigzag 전체, Loop harsh)까지입니다. 차이를 만드는 조건은 (1) 단일 앵커 range가 전역 회전 실패를 일으키는 주행인가, (2) 추가 앵커가 A1과 일직선인가, (3) range에 NLOS 편향이 있는가입니다.

## 그림

- [Heading, 같은 점유율](figures/fig_heading_budget.png) ([PDF](figures/fig_heading_budget.pdf)) · [Position, 같은 점유율](figures/fig_position_budget.png) ([PDF](figures/fig_position_budget.pdf))
- [Heading, 앵커당 1.67 Hz](figures/fig_heading_rate.png) ([PDF](figures/fig_heading_rate.pdf)) · [Position, 앵커당 1.67 Hz](figures/fig_position_rate.png) ([PDF](figures/fig_position_rate.pdf))
- [앵커 배치](figures/fig_layouts.png) ([PDF](figures/fig_layouts.pdf))

행 = 주행(Loop, Zigzag), 열 = 환경(E0, E1, E2). x축 = range 앵커 수(DR = 0). 파랑 선과 띠는 무작위 배치 8개의 median과 IQR, 주황은 복도 중심선 배치, 초록은 벽 쪽 엇갈림 배치, 검은 점선과 별은 DR+1R+Dual-LP입니다. Heading은 y축 log입니다.

## 실측과 시뮬레이션의 구분

| 구성 | E0 | E1, E2 |
|---|---|---|
| DR | **실측** (wheel odometry, gyro, LiDAR ICP reference) | 같음 (환경과 무관) |
| DR+1R | **실측** (실제 천장 앵커 A1의 range) | A1 range를 합성 (reference + 환경 잡음) |
| DR+1R+Dual-LP | **실측** (A1 range + s, PRIMARY 보정) | A1 range 합성, s는 실측 (E2는 s에 합성 잡음 추가) |
| DR+2R, 3R, 4R | A1 실측 + 앵커 2–4 **합성** | 모든 앵커 합성 |

- E0의 DR, DR+1R, DR+1R+DLP(s_all)는 Paper 1 C6 Table I과 같은 run입니다. 스크립트가 heading RMSE median(Loop 12.67 / 40.35 / 5.36°, Zigzag 6.51 / 5.33 / 2.03°)을 assert로 확인하고, 일반화한 kernel이 C6 kernel과 epoch별 heading·위치 오차까지 bit 단위로 같은 것도 확인했습니다.
- 합성 앵커의 range: z_j = h_r(reference x, y; 앵커 j) + n_j. h_r은 C6 range model(ℓ + b0 + b1 d²/ℓ², b0 0.8813 m, b1 0.326 m, 높이차 1.568 m)을 그대로 앵커 j 위치에 적용했습니다.
- 앵커 2–4의 실측은 없으므로, "편파 관측의 가치가 앵커 몇 개에 해당하는가"는 이 합성 모델을 전제로 한 조건부 결과입니다.

## 통제한 조건

### 거리 오차 환경

| 환경 | range 잡음 n_j | s |
|---|---|---|
| E0 실측 잡음 | A1의 실제 residual r(t) = z_A1 − h_r(reference)를 앵커마다 다른 양만큼 원형 시간 이동해서 재사용. A1 자신은 실측 range. 실제 편향·분산·자기상관·drop-out이 그대로 들어감 | 실측 |
| E1 Gaussian LOS | 평균 0 AR(1) Gaussian. σ_j = √V_r(d_j)(C6 정적 station sweep calibration, 0.12–0.21 m), lag-1은 주행별 실측 residual 값 | 실측 |
| E2 harsh | mean(r) + 2(r_shift − mean(r)) + NLOS burst. NLOS는 2-state Markov(시간의 20%, 평균 지속 10 s, burst마다 +0.3–1.0 m 균일) | 실측 s + AR(1) Gaussian(실측 s residual std의 √3배, 총 잡음 약 2배) |

실측 A1 residual ([noise_stats.csv](results/noise_stats.csv)):

| Drive | 평균 | std | lag-1 (0.6 s) | drop-out | s residual std | s lag-1 (0.3 s) |
|---|---|---|---|---|---|---|
| Loop | −0.227 m | 0.158 m | 0.58 | 0 / 2351 | 0.202 | 0.80 |
| Zigzag | −0.084 m | 0.078 m | 0.44 | 3 / 604 | 0.227 | 0.80 |

E1·E2는 잡음 realization 8개를 돌렸습니다. 무작위 배치 rnd_i는 realization i와 짝지어지고, DR+1R·DLP도 같은 realization 8개를 돌려 A1 잡음이 구성 사이에 같습니다. E2 NLOS 수치(20%, 10 s, 0.3–1.0 m)는 이 분석에서 정한 가정이고 측정값이 아닙니다.

### 측정 주기와 통신 점유율

실측 RF 표는 0.3 s마다 transaction 1회이고, range는 그중 0.6 s 간격(짝수 transaction)에만, s는 모든 transaction에 있습니다. 한 앵커와의 transaction 1회를 slot 1개로 셉니다.

| Schedule | 정의 | slot/s |
|---|---|---|
| budget (같은 점유율) | ranging epoch(0.6 s)마다 transaction 1회. 앵커는 round-robin, 앵커당 1.67/K Hz | DR+kR 모두 1.63 |
| rate (앵커당 같은 주기) | ranging epoch마다 모든 앵커를 측정, 앵커당 1.67 Hz | DR+kR 1.63 k |
| DLP s_rng | s를 ranging slot에서만 사용 (DR+1R과 같은 transaction) | 1.63 |
| DLP s_all | 실측 방식, s를 모든 RF epoch에서 사용 | 3.28 |

본문 첫 표는 budget과 s_rng(둘 다 1.63 slot/s)의 비교입니다. rate와 s_all의 비교는 [equivalence.csv](results/equivalence.csv)와 rate 그림에 있습니다. 4가지 조합 모두 csv에 있습니다.

### 앵커 배치

천장, A1과 같은 높이. 복도 벽은 y ≈ ±1.0 m이고 두 주행은 x 0.8–5.9 m, y ±0.43 m 범위입니다.

| 배치 | 앵커 2, 3, 4 (drive frame, m) |
|---|---|
| line (복도 중심선, 2.5 m 간격) | (0.81, 0), (5.81, 0), (8.31, 0) |
| stagger (벽 쪽 엇갈림) | (1.31, 0.9), (5.31, −0.9), (1.31, −0.9) |
| rnd0–rnd7 | x 0–7 m, y −0.9–0.9 m 균일, 앵커 사이 1 m 이상 ([layouts.csv](results/layouts.csv)) |

모든 배치는 중첩입니다(K = 3은 K = 2 배치에 앵커 하나를 더함). A1은 항상 실제 위치(3.311, 0.010)입니다. line의 앵커 4는 무작위 배치 영역(x ≤ 7 m) 밖입니다.

### 필터

- Paper 1 C6 filter를 K 앵커로 일반화했습니다([code/kernel_multi.py](code/kernel_multi.py)). 바뀐 것은 앵커별 range bias 상태 b_r,j(C6 b_r과 같은 prior 0.1 m, 같은 random walk)와, 앵커 j의 R = κ_r V_r(d_j)에서 d_j를 앵커 j까지의 수평 거리로 쓴 것뿐입니다. s update는 A1의 station model(M4, 22 stations, PRIMARY)을 그대로 씁니다.
- C6 설정 그대로: κ_r 7.16, κ_s 8.76, NIS gate 10.83, DYF off, ZUPT off, seed 10–29(초기 위치 σ 0.1 m, heading σ 3°), box 시작점. 모든 run의 평가 epoch(RF transaction마다 하나)가 같은지 스크립트가 확인합니다.
- **필터 tuning은 환경·앵커 수에 따라 다시 맞추지 않았습니다.** E2에서도 R은 C6 값입니다.

## 등가 앵커 수

각 drive·환경·schedule·배치 family·지표마다 m(K), K = 1..4를 만듭니다(무작위 family는 배치 8개의 median). Dual-LP 값 m_DLP에 대해 m(K) ≤ m_DLP가 처음 되는 K를 찾고, K−1과 K 사이를 선형 보간합니다. 4개로도 닿지 않으면 "> 4", DR+1R이 이미 닿으면 "≤ 1"입니다. 곡선이 단조가 아닌 경우가 있어서(예: Zigzag E1 line) "처음 닿는 K"로 정의했습니다.

배치 family별 heading 등가 앵커 수 (같은 점유율, s_rng vs budget):

| Drive | 환경 | rnd | line | stagger |
|---|---|---|---|---|
| Loop | E0 | 1.99 | 3.51 | 1.96 |
| Loop | E1 | 1.80 | 1.80 | 1.78 |
| Loop | E2 | > 4 | > 4 | > 4 |
| Zigzag | E0, E1, E2 | > 4 | > 4 | > 4 |

## 한계

- **추가 앵커는 실측이 아닙니다.** 합성 range는 필터와 같은 range model로 만들었습니다. E0·E2는 실측 residual을 재사용하므로 편향과 자기상관은 실제와 비슷하지만, 그 앵커 위치 고유의 다중경로(위치에 따라 달라지는 오차)는 들어 있지 않습니다. E1은 잡음이 필터 모델과 정확히 맞으므로 앵커 쪽에 유리합니다.
- **s는 항상 실측이고 A1 위치에서만 있습니다.** E1에서는 range만 이상화되고 s는 실제 오차를 가지므로 비교가 앵커 쪽으로 기울어 있습니다. E2에서는 range에만 NLOS burst를 넣었고 s에는 잡음 증가만 넣었으므로 Dual-LP 쪽으로 기울 수 있습니다.
- **주행 기록은 경로마다 하나입니다.** 20 seed는 초기값만 바꾸고, E1·E2의 8 realization과 8개 배치가 잡음·배치 변동을 일부 반영합니다. 복도 폭 약 2 m라 횡방향 앵커 기하가 제한된 공간의 결과입니다.
- **필터를 다시 tuning하지 않았습니다.** 앵커가 많아지면 κ_r(상관 보정)이나 gate를 다시 맞추는 것이 공정할 수 있습니다. Loop E2 stagger rate K = 3에서 19/20 seed가 mirror로 간 경우(52.2°)는 이 tuning 고정의 영향일 수 있습니다.
- **통신 점유율은 slot 수로만 셉니다.** 패킷 충돌, 지연, 앵커 간 동기화 비용은 넣지 않았습니다.
- 등가 앵커 수는 이 두 주행, 이 복도, 이 잡음 가정에 대한 조건부 값입니다.

## 재현

```sh
python -m pip install numpy pandas matplotlib
python -B code/run_compare.py --workers 4   # 464 runs, 약 3분 (4 core), results/
python -B code/summarize.py                  # results/equivalence.csv, paired_layout_wins.csv
python -B code/plot_compare.py               # figures/
```

Linux, Python 3.13, NumPy 2.5.3, pandas 3.0.5, matplotlib 3.11에서 실행했습니다. [c6_snapshot](c6_snapshot)은 claude/project-thread-25c1mz 브랜치의 research/awpl_heading_rmse_vs_axes_20261221/c6_snapshot(Paper 1 C6 release, commit 1c66685에서 복사)과 SHA-256이 같습니다. LFS 용량 문제로 이 폴더의 NPZ는 `.gitattributes`에서 LFS를 끄고 일반 Git 파일로 올렸습니다.

## 파일

| 파일 | 내용 |
|---|---|
| [results/runs.csv](results/runs.csv) | run별 heading·position RMSE(20 seed median, q25, q75), p95, mirror seed 수, update 수락률, slot/s, 오차 배열 hash |
| [results/runs_per_seed.csv](results/runs_per_seed.csv) | run × seed별 heading·position RMSE |
| [results/equivalence.csv](results/equivalence.csv) | drive × 환경 × 지표 × (DLP s 방식, 앵커 schedule) × 배치 family: 곡선 m(K), DLP 값, 등가 앵커 수 |
| [results/paired_layout_wins.csv](results/paired_layout_wins.csv) | 무작위 배치 8개 각각에서 DLP ≤ DR+KR인 비율 |
| [results/noise_stats.csv](results/noise_stats.csv) | 실측 A1 range residual과 s residual 통계 |
| [results/layouts.csv](results/layouts.csv) | 배치별 앵커 좌표 |
| [results/receipt.json](results/receipt.json) | 입력 hash, NLOS 가정, 배치 영역, 버전, 실행 시간 |
| [SHA256SUMS](SHA256SUMS) | 이 폴더 파일의 SHA-256 |
