# AWPL station sweep: 측정·시뮬레이션 s(ψ)와 closed form (5) fit (2026-12-09)

시험 복도 station 26곳에서 로봇을 제자리 회전시키며 잰 정규화 전력차 s와, 같은 복도를 Sionna RT로 ray tracing한 s를 모았다. 각 station에 원고의 practical model (4)를 closed form (5)의 파라미터로 맞췄다.

## 모델 (원고 II-B ~ III-A)

- (1) s = (Q₊ − Q₋)/(Q₊ + Q₋)
- (2) Q± = G±/2 · [1 + ρ± cos 2(τ − β±)], ρ = (X − 1)/(X + 1) ∈ [0, 1)
- (4) s ≈ s₀ + η cos 2(ψ − ψ₀)
- (5) η = (ρ₊ + ρ₋)/2, ψ₀ = ψₐ − (δ₊ + δ₋)/2, s₀ = g(1 − η²/2) − η(ρ₊ − ρ₋)/4, g = (G₊ − G₋)/(G₊ + G₋)

## fit 방법 (`code/station_sweep_eq5.py`)

1. 포트 모델 Q₊ = (1 + g)[1 + ρ₊ cos 2(ψ − a₊)], Q₋ = (1 − g)[1 − ρ₋ cos 2(ψ − a₋)], a± = ψₐ − δ±를 식 (1)에 넣는다. 포트가 같으면 식 (3)이 되고, 1차까지의 DC·2ψ 성분이 식 (5)다(스크립트 안 자체 확인).
2. station마다 측정점에 bounded least squares로 맞춘다: 0 ≤ ρ± ≤ 0.999, |g| < 1, 시작값 9개 중 가장 작은 비용.
3. 얻은 g, ρ±, a±를 식 (5)에 넣어 s₀, η, ψ₀를 내고 식 (4) 곡선을 그린다. a₊와 a₋만 식별되므로 ψₐ와 δ±는 ψ₀ = (a₊ + a₋)/2로만 들어간다.
4. 비교용으로 식 (4)를 제약 없이 맞춘 값(`free_*`)과, 같은 포트 값을 근사 없이 식 (1)–(2)로 계산한 값(`exact_*`)도 남긴다.

## 데이터

| 파일 | 내용 |
|---|---|
| `data/station_sweep_points.csv` | pose 하나에 한 행(899행, 26 station). `dx_m` = 앵커 바로 아래(P012 station)에서 sweep 직선을 따라 잰 수평 offset d, `psi_deg` = 실제 heading, `meas_A_dbm`·`meas_B_dbm` = 포트별 첫 경로 전력, `s_meas`, `s_sim` |
| `data/station_fits.csv` | station × {meas, sim}. `free_*` (제약 없는 식 (4)), `g`, `rho_plus`, `rho_minus`, `a_plus_deg`, `a_minus_deg`, `rho_at_bound`, `eq5_*` (식 (5)→(4)), `exact_*` (식 (1)–(2)) |
| `run_info.json` | 입력 zip sha256, 명령, 스크립트 sha256 |

- **측정(`s_meas`)**: FAFB12R5 station sweep(R5). pose마다 거래별 s = tanh(D·ln10/20)의 평균, D = 포트 A − B 첫 경로 전력(dB, 칩 `fp_dbm`).
- **시뮬레이션(`s_sim`)**: 측정 공간과 같은 시험 복도를 Sionna RT로 ray tracing한 값. 같은 pose, 모든 경로, 측정과 같은 첫 경로 처리(Hann window, 4배 zero-padding 역 FFT, 30 % leading edge). 열 이름 `new RT, first path, full`.
- 입력: `PAPER1_AWPL_STATION_ANALYSIS_20261207.zip`의 `derived/rt_meas_matched_fp.csv` (sha256은 `run_info.json`).

## 그림

| 파일 | 내용 |
|---|---|
| `figures/station_sweep_all_eq5.png` | 26 station 전체: 측정·시뮬레이션 점과 각각의 식 (4)–(5) 곡선 |
| `figures/eq5_parameters_vs_offset.png` | 식 (5)의 η, ψ₀, s₀를 offset d에 대해 |
| `figures/Fig04a_practical_eq5_station.png` | Fig. 4(a): +0.92 m station, ideal (3), practical (4)–(5), 시뮬레이션, 측정 |

## 결과 요약

- 측정 6 station(P007, P008, P009, p013/P003, p013/P004, p013/P005)에서 ρ±가 상한 0.999에 붙는다. 측정점이 cos 2ψ보다 봉우리가 넓어 제약 없는 fit은 η > 1을 원한다.
- 식 (5) 곡선의 최댓값이 1을 넘는 station: P007 1.034, p013/P003 1.025, p013/P004 1.071 (제약 없는 fit은 4곳, 최대 1.093). η ≤ 1이어도 η ≈ 1이면 s₀ ≈ g/2만큼 넘는다. 같은 포트 값을 식 (1)–(2)로 계산하면 모든 station에서 최대 0.999 이하다. 즉 1을 넘는 것은 1차 근사 (5)의 한계다.
- 시뮬레이션은 ρ±가 상한에 붙는 곳이 nadir 하나뿐이고, 식 (5) 곡선이 1을 넘는 곳이 없다.
- 식 (5)와 식 (1)–(2)의 잔차가 크게 다른 station(1차 근사가 맞지 않음): 측정 P003(0.253 대 0.192), p019/P002(0.286 대 0.243), p019/P004(0.582 대 0.307). p019/P004는 a₊와 a₋가 크게 달라 ψ₀가 +47°로 나온다.

## 한계

- 앵커 근처(x 약 4.1~6.6 m) 측정 첫 경로 전력은 칩 추정이 −75 dBm 근처에서 눌린다. s 봉우리가 평평해지는 데 영향을 줄 수 있다(확인 못 함).
- 측정점 잔차 rms가 0.14~0.31로 커서 ρ±의 값 자체는 잘 정해지지 않는다(상한에 붙는 경우 X ≥ 약 2000이라는 것만 말할 수 있다).
- 다시 만드는 법: `python code/station_sweep_eq5.py <PAPER1_AWPL_STATION_ANALYSIS_20261207.zip> <out dir>` (numpy, scipy, matplotlib).

## 적은 heading으로 곡선을 완성할 수 있나 (`code/subsample_curve.py`)

- 기준: station마다 36개 heading 전부로 맞춘 식 (4) 곡선.
- 줄이는 법: N개 heading을 (a) 고르게(360/N 간격, 가능한 시작점 전부) 또는 (b) 무작위(200번)로 골라 식 (4)를 다시 맞춘다.
- 평가: `curve_rms` = 기준 곡선과의 RMS 차(ψ 전체), `d_psi0`, `d_eta`, `d_s0`, `holdout_rms` = 쓰지 않은 측정점에 대한 RMS. 가까운 station = |d| < 0.7 m(6곳), 먼 station = |d| ≥ 2.4 m(9곳).
- 출력: `data/subsample_station.csv`(station별), `data/subsample_summary.csv`(묶음 중앙값), `figures/subsample_examples.png`, `figures/subsample_error_vs_n.png`.

결과(측정, 고르게 뽑기, 묶음 중앙값):

| N | 가까운: 곡선 RMS / \|Δψ₀\| / holdout | 먼: 곡선 RMS / \|Δψ₀\| / holdout |
|---|---|---|
| 18 | 0.009 / 0.3° / 0.165 | 0.049 / 1.6° / 0.273 |
| 12 | 0.021 / 0.7° / 0.169 | 0.088 / 2.7° / 0.289 |
| 9 | 0.031 / 0.9° / 0.181 | 0.107 / 3.3° / 0.301 |
| 6 | 0.106 / 1.9° / 0.203 | 0.140 / 3.5° / 0.298 |
| 3 | 0.146 / 2.9° / 0.217 | 0.264 / 8.1° / 0.398 |

- 측정점 자체의 흩어짐(36점 fit 잔차)이 가까운 곳 약 0.17, 먼 곳 약 0.27이라 holdout은 그 아래로 내려가지 않는다. 고르게 뽑으면 가까운 곳은 N = 6~9, 먼 곳은 N = 6에서 holdout이 이 바닥에 거의 닿는다. N = 3(120° 간격)으로도 곡선 모양은 나오지만 ψ₀가 가까운 곳 약 3°, 먼 곳 약 8° 흔들린다.
- 무작위로 뽑으면 같은 N에서 오차가 더 크다(예: 먼 곳 N = 6에서 |Δψ₀| 6.2° 대 고르게 3.5°). heading을 고르게 나누는 것이 중요하다.
- N = 4를 90° 간격으로 뽑으면 2ψ의 위상이 두 개뿐이라(0°와 180°가 같은 값) 식 (4)가 정해지지 않는다(표에는 남기고 그림에서는 뺐다). s는 180° 주기이므로 heading은 0~180° 안에서 서로 다른 값을 고르게 덮어야 한다.
- 시뮬레이션은 잡음이 작아 가까운 곳은 N = 3에서도 곡선 RMS 0.04, |Δψ₀| 0.6°다. 먼 곳은 다중경로 때문에 측정과 같은 경향이다.
- 식 (5)를 포트 모델(변수 5개)로 맞추는 것은 적은 N에서 불안정하다: 고르게 N = 6(60° 간격)은 2ψ 위상이 세 개뿐이라 곡선 RMS 0.29~0.48로 커진다. 적은 측정에서는 식 (4)의 세 변수를 먼저 맞추고 식 (5)는 해석에 쓰는 편이 맞다.
- 기준 곡선이 같은 36점으로 맞춘 것이라 N이 클수록 기준과 겹치는 점이 많아진다. 독립 비교는 `holdout_rms`다.
