# Paper 1 (AWPL) 고정 데이터 (2026-12-14)

논문에 들어가는 값과 그 값을 만든 스크립트다. 필터 코드는 `research/awpl_meas_ekf_bc2_20261211`(fd350ad)를 고치지 않고 썼다. 보정 테이블과 station 모델은 `research/awpl_r30_m4_followup_20261214`(d9b130b59)의 `scripts/rc/`, station 부분집합 도구는 같은 폴더의 `scripts/r9/`다.

## 논문 기준선 설정

- 측정 모델: M4(station 모델), DYF 끔(1), station 26개 전부(S26).
- 거리: 포트 A만 쓴다. h_r = d + b0 + b1·ρ/d + b_r, d = √(dx² + dy² + H²)(3D 거리), ρ = √(dx² + dy²)(수평 거리), H = 1.568 m, b0 = 0.8431 m, b1 = 0.3051 m. b_r은 상태 변수다.
- s 보정: 수신 전력 보정 PRIMARY. κ_s = 8.76, σ_p = 0.070. R_ss(zone) = κ_s·(σ²_LOSO(zone) + σ_p²). zone은 |dx| < 0.8 m near, < 2.0 m mid, 그 밖 far.
- 방법: H0 = DR, H1 = DR + 거리, H2 = DR + 거리 + s. 상태 [x, y, ψ, b_g, b_r]. NIS gate 10.83.
- 시드: 10–29의 20개. 초기 자세만 흔든다(위치 0.1 m, heading 3°). 표의 값은 20 시드 중앙값이다.
- mirror seed: |eh| > 30°인 시간이 10%를 넘는 시드.
- 주행: Loop = b_loop3(R30 `b_loop3_rf`), Zigzag = C2(R13).
- **시작점: 박스 지점.** 시작 시각부터 끝까지 평가한다.
  - Loop: 루프 진입점(x 1.25, y 0.00, 데이터 시작 후 47.9 s, 앵커 기준 dx −2.06 m). GT x가 처음 1.25 m를 넘는 시각.
  - Zigzag: 첫 꼭짓점(x 0.79, y −0.43, 데이터 시작 후 58.1 s, dx −2.52 m). x < 1.2 m 구간에서 y가 가장 작은 시각.
  - 참고용 P01 시작은 데이터 시작점(t0 = max(첫 거래 시각, 첫 GT 시각) − 0.5 s)이다. 이전 README에 "R2"라고 쓴 것은 잘못된 표기이고, 실제 시작은 이 P01이었다.

## 1. 논문 표 (`tables/`)

`table_paper_loop_zigzag_boxstart.csv`(최종, 박스 시작):

| 주행 | 방법 | Heading RMSE (°) | Position RMSE (cm) |
|---|---|---|---|
| Loop | H0 | 12.67 | 39.3 |
| Loop | H1 | 112.3 | 223.8 |
| Loop | H2 | 5.26 | 18.7 |
| Zigzag | H0 | 6.51 | 23.7 |
| Zigzag | H1 | 5.59 | 22.2 |
| Zigzag | H2 | 2.06 | 15.3 |

- Loop H1은 20 시드 모두 mirror 해로 수렴한다.
- 수용 기준(Loop H2 < H0): 5.26° < 12.67°, 18.7 cm < 39.3 cm로 만족.
- 원천: `start_box/box_<run>.csv`(H0, H1; 보정과 무관), `start_box/boxrc_<run>.csv`(H2 PRIMARY), 행 `start=box, window=from box`.
- 참고: `table_paper_loop_zigzag_p01start.csv`(P01 시작), `table_loop_zigzag_p01start_allcal_nees.csv`(P01 시작, CURRENT/PRIMARY/SENS, NEES 포함).

`table1_rss_primary.csv`: Table I 값(원고에서는 문장으로 쓴다). PRIMARY near / mid / far: LOSO RMS 0.186 / 0.204 / 0.294, √R_ss κ_s 적용 전 0.199 / 0.216 / 0.302, 적용 후 0.589 / 0.639 / 0.894, √R_rr 0.127 / 0.165 / 0.211 m. CURRENT 행은 비교용이다.

## 2. station 영향도, PRIMARY (`station_influence_primary/`)

station 하나씩 빼고 계수, b0/b1, R_ss, R_rr, κ_s를 다시 구해 8개 주행 H2 M4 EKF를 돌렸다(`scripts/run_loso_p.py`, 요약 `scripts/summ_p.py`). 이 부분은 P01 시작이다.
- 8개 주행 평균 heading 변화 −0.18 ~ +0.26°. Loop는 P010을 빼면 +1.57°, +3.9 cm. Zigzag는 P009 +0.57°, P011 +0.54°. dx ≥ 2.7 m는 영향이 거의 없다. mirror 0.
- `box_start_loop/`: 박스 시작에서 Loop만 S26과 영향이 컸던 4개 station을 다시 돌린 확인(`scripts/box_loso_p.py`). S26 5.24°, P010을 빼면 +2.17°, P008 +1.51°, P005 −1.24°, P007 −1.20°. mirror 0.

## 3. pose 의존 비율 (`pose_fraction/decomp_p.txt`, `scripts/decomp_p.py`)

station마다 LOSO 모델의 pose 평균 s 잔차에서 (station 내 heading 간 분산) / (station 평균 제곱 + station 내 heading 간 분산)을 구해 station 평균을 냈다. packet 잡음은 들어가지 않는다.
- PRIMARY M4 96.2%(near 88.4, mid 97.3, far 97.4%). CURRENT M4 95.0%(이전 값 재현).
- 분모에 거래별 packet 분산을 넣으면 PRIMARY 77.3%, CURRENT 74.0%.

## 4. Fig. 4(a) (`fig04a/`, `scripts/fig04a_make.py`)

LiDAR 지도의 고정 벽을 실선으로, sweep station 22개, Loop와 Zigzag GT, 앵커를 앵커 기준 dx, dy로 그린 그림. 글꼴은 Liberation Serif(Times New Roman과 글자 폭이 같음). CSV는 그림의 각 층 데이터다(`fig04a_map_points.csv`의 `fixed_wall` 열이 벽 판정).

## 5. 시작점 비교 (`start_box/`, `scripts/box*.py`)

- `start_box_compare.csv`: CURRENT, H0/H1/H2, 시작 P01 / 박스 / R2, 같은 창 비교.
- `start_box_compare_recal.csv`: H2 CURRENT/PRIMARY/SENS, 시작 P01 / 박스.
- `box_ts.py`는 Zigzag 시간대별 오차, `where.py`는 주행별 시작 후보(P01, R1, R2)의 위치 확인.

## 6. 포트 전환 간격 (`port_switch/`, `scripts/dtsw.py`)

DW1000 rx 시각으로 잰 거래 안 간격. P1→P2, P2→P3 모두 32.000 ms, 거래 주기 300 ms(`dtsw_runs.csv`, 거래별 `dtsw_txn.csv`).

## 7. 12/11 그림 패키지 (`figs_1211_package/`)

12/11 중간 보고 PDF 기준으로 만든 그림·표 패키지(`make_figs.py`, 그림별 PNG/PDF/SVG와 Origin용 CSV, `check_numbers.txt`)다. **위 1–6장의 논문 기준선과 다른 설정이다.** 다시 그리려면 `README.md`의 표에 적힌 커밋에서 원천 CSV를 `sources/`로 복사한 뒤 `python3 -I make_figs.py sources out`을 실행한다(사본 `sources/`와 zip은 올리지 않았다).

그림별 기준:
- fig03(s vs heading): 측정 점은 CURRENT 보정 sweep(a5b3b7e), 곡선은 측정 fit과 ray tracing fit.
- fig04(파라미터 vs offset): ray tracing이라 보정과 무관. CSV의 측정 fit 열만 CURRENT.
- fig05(주행 경로): 주행 B와 C2. Loop는 b_loop3이 아니라 R13 B 경로이고, 위치는 kit LiDAR 값이다. 논문의 경로 그림은 4장의 Fig. 4(a)가 새 기준이다.
- fig06·table2(heading RMSE): CURRENT, P01 시작, 주행 B와 C2, |dy| 인자 1 / 1.68 / 1.27 적용, B는 M5·C2는 M4. 1장의 박스 시작 표로 바꿔야 한다.
- fig07·figS1·table3: CURRENT, P01 시작, 주행 B와 C2, ZUPT 켬, H2 = M5.
- figS2(패킷당 heading bound): 91bda81 결과, CURRENT 시기.
- table1_zones: CURRENT(zone_table f2294ba). PRIMARY 값은 1장의 `table1_rss_primary.csv`.

## 올리지 않은 것

- `rec_*.pkl`(165 MB, d9b130b59 README에 적음)과 `ts_C2.pkl`: 스크립트로 다시 만들 수 있는 중간 결과.
- 12/11 그림 패키지의 `sources/` 사본과 zip: 원천 CSV는 이름 끝의 커밋에 이미 있다.
- Fig. 4(a) 작업 중 만든 벽 추출 시험 파일(occupancy PNG, npy, RANSAC `walls.py`): 최종 그림에 쓰지 않았다.

## 실행

스크립트의 `/home/user/work/...`는 실행한 작업 컨테이너의 폴더다. 환경 변수는 `runners/*.sh`가 정한다. 실행 로그는 `logs/`.
