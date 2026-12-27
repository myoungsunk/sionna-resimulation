# dual-LP(s, range)로 LiDAR 위치·heading 오류를 감지할 수 있는가 (2026-12-21)

- 요청: 사용자(감사 사이드 챗 경유). PC 오프라인 작업입니다. 로봇, Pi, 랩 PC, 앵커에는 접속하지 않았습니다. 원본은 읽기만 했고 새 파일은 이 폴더에만 있습니다.
- 측정 모델은 논문 기준선(C6 릴리스)의 코드와 계수를 그대로 불러 썼습니다. 새로 맞춘 값은 없습니다.

## 결론

**dual-LP로 감지 가능한 최소 오류는 위치 약 1 m이다. heading은 시험한 15°까지 안정적으로 감지되지 않았다.**

- 위 문장은 "정상 구간 NIS 99% 분위수" 문턱, 60 s 안 감지율 90% 이상을 기준으로 한 것입니다. 이 문턱에서 x 계단 1.0 m는 94–98%, 0.5 m는 44–60%, 0.2 m는 13–24%가 감지됐습니다. heading 계단은 15°에서 40–68%, 10°에서 22–59%, 5°에서 8–26%입니다.
- chi-square 99% 문턱(논문 R_ss·R_rr 그대로)으로는 x 계단 1.0 m도 8–22%만 감지됐고, 0.5 m 이하와 heading 2–10°는 0%입니다. 이 문턱의 정상 구간 오경보는 0%였습니다.
- 창을 길게 해도(N = 5–50) 좋아지지 않았습니다.
- 12-20 03-020의 실제 사례에서는 corrected odom 쪽이 RF와 더 잘 맞았습니다. 다만 5.6 m 어긋난 구간의 대부분에서 chi-square 문턱은 울리지 않았습니다(아래 시험 1).

## 방법

- 패킷(RF 거래)마다 LiDAR pose로 s와 range를 예측하고 innovation을 구했습니다. pose를 참값으로 두므로 innovation 분산은 R입니다. NIS_s = ν_s² / R_ss(d), NIS_r = ν_r² / R_rr(d), d는 anchor 수평 거리입니다.
- joint NIS = NIS_s + NIS_r. range는 A leg에만 있어 자유도는 패킷마다 2 또는 1입니다.
- N패킷 이동창: 최근 N패킷의 NIS 합과 자유도 합.
- 문턱 두 가지
  - chi-square 99%: 창의 자유도 합에 맞춘 값.
  - 정상 구간 99% 분위수: 주입 없는 같은 주행에서 (NIS 합 / 자유도)의 99% 분위수. 값은 `empirical_thresholds.csv`.
- 논문 필터에 있는 움직이는 range bias 상태(b_r)는 0으로 두었습니다. 필터 없이 패킷만 보는 검사이기 때문입니다.

### 논문 기준선에서 가져온 것

| 항목 | 값 | 출처 |
|---|---|---|
| s 모델 | h_s = c0(u) + a(u)cos2ψ + b(u)sin2ψ, station 22개 사이 선형 보간, u = x − anchor x | `C6/code/ekf.py` Model.hs, `C6/calibration/stations_22.csv` |
| range 모델(μ_r) | 경사 거리 + b0 + b1·sin²θ, b0 0.8813 m, b1 0.3258 m, 높이 차 1.568 m | `C6/code/ekf.py` Model.hr, `C6/coefficients.json` |
| R_ss (κ_s 8.76 포함) | 0.346 / 0.409 / 0.799 (d = 0.4 / 1.4 / 2.65 m, 사이는 보간) | `C6/coefficients.json` |
| R_rr (κ_r 7.16 포함) | 0.109 / 0.187 / 0.323 m² (같은 거리) | 같음 |
| s 값(PRIMARY 전력 보정) | 수신별 FP를 PRIMARY 곡선으로 보정, mW 평균, (A−B)/(A+B) | `recal.py` fp_recal, `drive_recal.py` mw_s |
| DYF | 꺼짐(필터 코드에서 `np.ones(3)`) | `C6/code/ekf.py` |
| anchor 위치 | 지도 (5.3586, 0.0156) m, 주행 좌표 (3.3109, 0.0099) m | `C6/coefficients.json` |

- heading은 s 모델에 ψ로 직접 들어갑니다. range 모델에는 heading이 없습니다. 논문 모델에는 안테나 레버암이 없어서 쓰지 않았습니다.

## 주입 없는 원래 궤적과 논문 기준선 대조

`baseline_innovation_check.csv`

| 확인 | 이 계산 | 기록된 값 | 출처 |
|---|---|---|---|
| Zigzag s 잔차 RMS, \|u\| < 0.8 m | 0.1652 | 0.1655 | `awpl_rxlevel_recal_mw_20261213/out/drive_residuals_recal.csv` (C2, PRIMARY, M4) |
| Zigzag s 잔차 RMS, 0.8–2 m | 0.2498 | 0.2498 | 같음 |
| Zigzag s 잔차 RMS, 2 m 이상 | 0.267 (217행) | 0.222 (409행) | 같음. 기록은 P01 시작이고 이 계산은 박스 시작 이후라 행 수가 다름 |
| range innovation 평균, Loop / Zigzag | −0.217 / −0.084 m | −0.226 / −0.100 m | `C6/results/series/kr716_*_H2.csv`의 rb_final(필터가 추정한 range bias) |
| 원시 RF → s, range 경로 | b_loop3 s 4,883개, range 2,431개 모두 차이 0 | - | `C6/inputs/Loop.npz` |

- 정상 구간 평균 NIS: s는 0.08(Loop), 0.11(Zigzag). range는 0.35(Loop), 0.08(Zigzag). R에 κ(7–9배)가 곱해져 있어 패킷 하나의 NIS는 1보다 훨씬 작습니다. chi-square 문턱이 거의 울리지 않는 이유입니다.
- Loop의 range는 평균 −0.22 m 치우쳐 있습니다(필터에서는 b_r 상태가 흡수하는 값).
- Loop의 s 잔차 기록값은 찾지 못했습니다.
- innovation의 앞뒤 패킷 상관은 s 0.80, range 0.44–0.58입니다. 창을 늘려도 잡음이 잘 줄지 않습니다.

## 시험 1: 12-20 03-020 teach (run_t03020)

`t03020_nis_vs_time.png`, `t03020_packets.csv`, `t03020_segments.csv`

- RF 행 973개(첫 RF 행부터 294 s). 라벨 상태: LiDAR 관측 902행(rank 2가 663, rank 1이 239), odom만 71행.
- **크게 어긋난 행은 전부 rank 1 행입니다(239행, 95–281 s에 흩어져 있고 132–206 s에 204행).** rank 1은 LiDAR가 x(복도 방향)를 관측하지 못한 행이고, 라벨의 `projected_xy_m`은 관측한 방향 성분만 남긴 값이라 x가 0 근처(anchor 기준 −2.71 m)로 적혀 있습니다. LiDAR가 "그 위치에 있다"고 추정한 값이 아닙니다. 차이의 중앙값은 5.59 m입니다.
- 이 구간에서 두 위치를 넣었을 때

| 구간 | 넣은 위치 | 행 | anchor 기준 x | NIS_s 평균 | NIS_r 평균 | range innovation 평균 | chi-square 경보 비율 N=1 / N=10 | 분위수 문턱 경보 비율 N=1 / N=10 |
|---|---|--:|---|--:|--:|--:|--:|--:|
| rank 1 전체 | 라벨 LiDAR | 239 | −2.72 ~ −2.70 m | 0.280 | 1.459 | −0.46 m | 2.5% / 0.4% | 11.7% / 16.7% |
| rank 1 전체 | corrected odom | 239 | −0.22 ~ +2.88 m | 0.161 | 0.445 | −0.33 m | 0% / 0% | 0.8% / 0% |
| rank 1, odom x ≥ 2 m | 라벨 LiDAR | 204 | −2.72 ~ −2.71 m | 0.245 | 0.369 | −0.26 m | 0% / 0% | 4.9% / 6.4% |
| rank 1, odom x ≥ 2 m | corrected odom | 204 | +2.03 ~ +2.88 m | 0.183 | 0.475 | −0.36 m | 0% / 0% | 1.0% / 0% |
| rank 1, odom x < 2 m | 라벨 LiDAR | 35 | −2.72 ~ −2.70 m | 0.474 | 7.335 | −1.51 m | 17.1% / 2.9% | 51.4% / 77.1% |
| rank 1, odom x < 2 m | corrected odom | 35 | −0.22 ~ +1.97 m | 0.036 | 0.284 | −0.21 m | 0% / 0% | 0% / 0% |
| rank 2 (참고) | 라벨 LiDAR | 663 | −2.59 ~ +2.64 m | 0.069 | 0.118 | −0.10 m | 0% / 0.2% | 0.2% / 8.6% |
| rank 2 (참고) | corrected odom | 663 | −2.58 ~ +2.82 m | 0.064 | 0.169 | −0.12 m | 0% / 0% | 0.2% / 0% |

- **어느 쪽이 RF와 맞는가: corrected odom입니다.** rank 1 전체에서 odom을 넣으면 NIS가 s 0.16, range 0.44이고, 라벨 LiDAR 값을 넣으면 0.28, 1.46입니다.
- 다만 204행(odom x ≥ 2 m)에서는 구분이 거의 안 됩니다. 실제 위치(anchor 앞쪽 +2.0~+2.9 m)와 라벨 값(anchor 뒤쪽 −2.7 m)이 anchor에서 거의 같은 거리라 range가 비슷하게 나오기 때문입니다. 이 204행에서는 range NIS가 오히려 라벨 값 쪽이 조금 작고(0.37 대 0.47), s만 odom 쪽이 작습니다(0.18 대 0.24).
- 실제 위치가 anchor에 가까운 35행에서는 뚜렷합니다. 라벨 값을 넣으면 range가 평균 1.5 m 어긋납니다.
- **sweep 범위 안인가: 안입니다.** 이 구간의 corrected odom 위치는 anchor 기준 −0.22 ~ +2.88 m이고, 라벨 LiDAR 값은 −2.72 m입니다. 둘 다 요청에 적힌 −3.31 ~ 3.65 m 안이고, 논문 모델의 station 표 범위(−3.3137 ~ +3.053 m) 안이기도 합니다. +3.65 m라는 값은 논문 기준선 자료에서 찾지 못했습니다.
- 적용 범위 주의
  - 03-020은 계수를 맞춘 주행(b_loop3 12-14, C2 12-11)과 다른 날, 다른 경로입니다. 계수는 그대로 적용했습니다.
  - R 표는 수평 거리 2.65 m에서 끝나고 그 밖은 끝값을 씁니다. 이 구간 odom 위치의 수평 거리는 최대 2.90 m입니다.
  - 주행 중 계수 검증에 쓰인 범위는 Loop ±2.05 m, Zigzag ±2.54 m입니다. 03-020의 +2.6~+2.9 m 구간은 그 밖이고, 이 구간에서는 odom을 넣어도 innovation이 큽니다(range 평균 −0.36 m, s RMS 0.38).
  - rank 2 행의 N=10 경보 8.6%는 창 안에 이웃한 rank 1 행이 섞여 생긴 것입니다(N=1에서는 0.2%).
- rank 2 행에서 라벨 LiDAR와 corrected odom은 중앙값 9 cm(최대 약 18 cm) 다르지만 NIS는 사실상 같습니다. 이 정도 차이는 dual-LP로 가릴 수 없습니다.

## 시험 2: 오류 주입

`detection_table_KO.md`(전체 표), `detection_table.csv`(주행별·채널별 포함), `false_alarm_rates.csv`

- 궤적: Loop는 mapref 재채점 궤적(`track_b_loop3.json.gz`), Zigzag(C2)는 논문의 mapicp 궤적(`Zigzag.npz`의 Tr). 평가 구간은 논문과 같은 박스 시작 이후(Loop 1,446 s 4,727패킷, Zigzag 368 s 1,215패킷).
- 주입: 무작위 시점부터 끝까지. x 계단과 드리프트는 지도 x 방향, 부호는 무작위. heading 계단은 heading만 바꿈.
- 시험 수: 조건마다 주행당 시간 균등 100회 + 거리 구간별 최대 40회. 두 주행 합쳐 전체 200회, 0–1.5 m 80회, 1.5–2.5 m 80회, 2.5 m 이상 19회. 거리 구간은 주입 시작 시점의 거리입니다.
- 감지 = 주입 뒤 60 s 안에, 주입 없는 주행에서는 울리지 않던 창이 울림. 지연 = 주입 시작부터 첫 경보까지.

### 감지율 % (60 s 안, joint, 두 주행 합침, 전체 200회). 괄호는 감지된 경우의 지연 중앙값 s

| 오류 | chi-square N=1 | N=10 | N=50 | 분위수 문턱 N=1 | N=10 | N=50 |
|---|--:|--:|--:|--:|--:|--:|
| x 계단 0.2 m | 0 | 0 | 0 | 19 (23.9) | 13 (20.7) | 14 (19.8) |
| x 계단 0.5 m | 0 | 0 | 0 | 60 (15.9) | 46 (13.2) | 52 (13.2) |
| x 계단 1.0 m | 8 (20.9) | 14 (30.9) | 22 (19.4) | 98 (0.3) | 94 (2.1) | 96 (6.3) |
| heading 계단 2° | 0 | 0 | 0 | 9 (36.9) | 8 (30.3) | 8 (28.2) |
| heading 계단 5° | 0 | 0 | 0 | 26 (29.1) | 16 (23.7) | 8 (12.9) |
| heading 계단 10° | 0 | 0 | 0 | 59 (19.1) | 36 (27.6) | 26 (29.4) |
| heading 계단 15° | 0 | 6 (24.9) | 0 | 68 (12.2) | 49 (18.8) | 40 (19.5) |
| x 드리프트 1 cm/s | 0 | 0 | 0 | 44 (39.2) | 31 (44.4) | 30 (43.5) |
| x 드리프트 5 cm/s | 76 (37.5) | 90 (31.5) | 92 (31.8) | 99 (15.3) | 99 (17.3) | 99 (19.2) |

- 드리프트가 감지된 시점의 누적 오류(중앙값): 분위수 문턱에서 1 cm/s는 0.39–0.44 m, 5 cm/s는 0.76–0.96 m. chi-square 문턱에서 5 cm/s는 1.5–1.9 m.
- 1 m 계단은 분위수 문턱에서 거의 바로(0.3–6 s) 잡힙니다. 그보다 작은 오류는 잡히더라도 10–40 s 뒤, 로봇이 더 잘 보이는 자리로 옮겨 간 다음입니다.
- 채널별(분위수 문턱): 위치 오류는 range가 잡습니다(1 m 계단 range만 100%, s만 15–48%). heading 오류는 s만 잡습니다(range 0%).
- 주행별: heading 15°는 Zigzag 60–100%, Loop 14–40%. s가 cos2ψ·sin2ψ로 들어가서, 복도와 나란히 달릴 때(ψ ≈ 0° 또는 180°)는 heading이 틀려도 s가 조금만 바뀝니다. Zigzag는 ±40°로 꺾어 달려서 더 잘 보입니다.

### anchor 수평 거리 구간별 (분위수 문턱, N=1 / N=10, 감지율 %)

| 오류 | 0–1.5 m (80회) | 1.5–2.5 m (80회) | 2.5 m 이상 (19회, Zigzag만) |
|---|--:|--:|--:|
| x 계단 0.2 m | 20 / 18 | 26 / 19 | 0 / 0 |
| x 계단 0.5 m | 48 / 49 | 82 / 48 | 100 / 0 |
| x 계단 1.0 m | 96 / 92 | 100 / 100 | 100 / 100 |
| heading 계단 5° | 24 / 24 | 26 / 10 | 58 / 0 |
| heading 계단 10° | 55 / 34 | 69 / 35 | 100 / 47 |
| heading 계단 15° | 71 / 48 | 79 / 59 | 100 / 53 |
| x 드리프트 1 cm/s | 41 / 38 | 57 / 30 | 100 / 21 |
| x 드리프트 5 cm/s | 98 / 98 | 100 / 100 | 100 / 100 |

- chi-square 문턱의 구간별 값은 `detection_table_KO.md`에 있습니다(1 m 계단: 0–1.5 m 6–18%, 1.5–2.5 m 5–34%).
- anchor 바로 아래(0–1.5 m)에서 위치 오류가 덜 잡힙니다. 거리가 x에 따라 거의 안 변하는 자리입니다.
- 2.5 m 이상은 Loop에 없고 Zigzag에 67패킷(2.50–2.57 m)뿐입니다. 시험 19회라 요청한 20회에 못 미치고, 지연이 44–54 s인 칸은 로봇이 다른 구간으로 옮겨 간 뒤에 잡힌 것입니다. 참고로만 보십시오.

### 정상 구간 오경보율 (주입 없음, joint)

| 문턱 | Loop | Zigzag |
|---|--:|--:|
| chi-square 99%, N = 1–50 | 0% | 0% |
| 같은 주행의 99% 분위수 | 1.0% (정의상) | 1.0–1.1% (정의상) |
| 다른 주행의 99% 분위수 | 0.02–1.6% | 0.3–1.3% |

- 구간별: 분위수 문턱의 오경보는 Loop에서는 전부 1.5–2.5 m에서 났고(약 2%), 0–1.5 m는 0%입니다. Zigzag는 N에 따라 0–2.6%입니다. chi-square는 모든 구간 0%입니다. 표는 `detection_table_KO.md`.

## 확인하지 못한 것, 요청과 다른 점

- C2(Zigzag)에는 mapref 재채점 궤적이 없습니다(`MAP_REFERENCE_R30_20261214/results/tracks/`에 c2_zigzag3 없음). 논문이 쓴 mapicp 궤적으로 대신했습니다.
- Loop에서 mapref 궤적과 논문 기준 궤적은 RF 시각에서 x 중앙 −1.7 cm(RMS 3.2 cm), y RMS 1.3 cm, heading RMS 0.23° 다릅니다. 어느 쪽을 써도 정상 구간 innovation은 거의 같습니다(`baseline_innovation_check.csv`).
- 분위수 문턱은 시험한 바로 그 주행에서 구했습니다. 다른 날 주행에서 같은 감지율·오경보율이 나오는지는 확인하지 못했습니다. 03-020에는 Loop와 Zigzag를 합친 분위수를 썼습니다.
- 03-020의 좌표 변환은 요청 파일의 시작 자세(지도 2.656, −0.25, 0°)를 그대로 썼습니다. 12-21 그림 스크립트의 ICP 시작값(0.585, −0.242)과 1.5 cm쯤 다르고, 이 주행의 시작 heading을 따로 맞춰 보지는 않았습니다.
- 12-20의 anchor 위치, 송신 전력, 펌웨어가 계수를 맞춘 날과 같은지는 기록에서 확인하지 못했습니다. 같다고 보고 계수를 적용했습니다.
- 03-020에서 corrected odom 자체가 맞는 위치인지는 독립된 기준이 없어 확인하지 못했습니다(원인 분석 문서에는 LiDAR 맞춤 heading과 odom의 차가 약 −6.7°로 일정했다고 적혀 있습니다). 여기서 말한 것은 "라벨의 LiDAR 값보다 RF와 잘 맞는다"까지입니다.
- 주입한 궤적은 "참값"이 아니라 지도 기준 궤적입니다. 그 궤적 자체의 오차는 정상 구간 innovation에 섞여 있습니다.
- y 방향 오류, 계단이 아닌 heading 드리프트, 위치와 heading이 함께 틀리는 경우는 요청에 없어 시험하지 않았습니다.
- b_r을 필터처럼 추정해 빼는 방식은 시험하지 않았습니다. 그렇게 하면 Loop의 −0.22 m 치우침은 없어지지만, 천천히 생기는 위치 오류도 b_r이 흡수할 수 있습니다.
- 감지율의 통계 오차: 200회 시험이면 ±3–7%p, 80회면 ±5–11%p, 19회면 ±20%p쯤입니다(95%).

## 입력 (읽기만 함)

`F` = `D:/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206`, `P` = `C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work`, `C6` = `P/awpl_c6_release_20261217/research/awpl_c6_range_error_20261217` (git 커밋 1c666856)

| 내용 | 경로 | sha256 |
|---|---|---|
| 논문 기준선 설정 | `C6/coefficients.json` | 0a7ee43c3d03f879aaa42c821f55d3c8bcc601daa78da20b2f3dc3f7c44342a2 |
| 측정 모델 코드 | `C6/code/ekf.py` | 67be6c423b139ceea2fe00de89c573634afb39455c1668ea4a9700bacb08c567 |
| station 22개 계수 | `C6/calibration/stations_22.csv` | 1bb502b88a9718c601ab6a41b53c1816e550c914b34bf9432a0dd5af27c18295 |
| Loop RF 패킷과 논문 기준 궤적 | `C6/inputs/Loop.npz` | 499a7e3fe125d3be2e3b4471a363e16e926a7950d783c1b45e3f59cbda25765d |
| Zigzag RF 패킷과 mapicp 궤적 | `C6/inputs/Zigzag.npz` | 9f0a4973352278da2bee085514ef19500f3f0f722bdc5bfea93b6b32677266e5 |
| Loop mapref 재채점 궤적 | `F/MAP_REFERENCE_R30_20261214/results/tracks/track_b_loop3.json.gz` | 270c691d667aa29e45030cd2e785c6ef629a074bbe523d103640bba5653caf92 |
| PRIMARY 전력 보정 | `P/publish/research/awpl_rxlevel_recal_mw_20261213/recal.py` | 148c2c590bf16009a9e3018fce36094a14f1a14c4244faff4f22568a0a6ffed4 |
| 거래별 s 계산 | `…/awpl_rxlevel_recal_mw_20261213/drive_recal.py` | 37d87aa0f5d0c268b6af6a8c57f2bb6b82f12e8f7adc9bfda54dd926142f5c6f |
| 03-020 기록 묶음 | `F/R49F_FIELD_20261220/tars/run_t03020_full.tar.gz` | d238a5b31e691cbe643ddd8e3b62d257568761b20c1905ccc421d16c41d700d4 |
| ↳ RF 행 위치 라벨 | `run_t03020/F6_execute_E1/collection/capture/rf_location_labels.json` | 73274d06bbf3a7e33aaf7fe39fe879b6d28e6330e981a79fbcbb43e0105e9480 |
| ↳ 원시 RF | `…/capture/rf_stream/route_001/route_213777602/point_0001/attempt_01/tag_raw.rfb5` | 0736a52f8f6bf72b13faa170105772b21ecf50a7dba78c1fb1435c8e46da3eef |
| ↳ 시작 자세 | `run_t03020/route_request.json` (plan.site.pose만 읽음) | 9c0108c388e87ea8ca84b8032074edcbc9f5564d53efe062ca48a58fdf2a1001 |
| b_loop3 원시 RF (자체 확인용) | `F/R30_RAW_UPLOAD_20261214/stage/b_loop3_rf/collection/capture/rf_stream/` 아래 `tag_raw.rfb5` 3개 | 0cf2e9f1…4961, e3dc8ee7…e678, 00e1f377…f2d6 (그 폴더 SHA256SUMS 값) |

- C6의 다섯 파일은 그 폴더 SHA256SUMS와 같습니다. tar는 `tars/SHA256SUMS`와 같습니다.
- tar는 임시 폴더에 필요한 파일만 풀었습니다. 주소가 든 파일(`plan.json`, `capture.json` 등)은 풀지도 열지도 않았습니다. `route_request.json`에는 주소 항목이 있어 화면에 낼 때 가렸고 산출물에는 넣지 않았습니다.

## 실행

Windows Python 3.13.15, numpy 2.2.4, scipy 1.15.2, pandas. 난수 seed 20261221. 약 2분.

    python -IB -X utf8 fde.py <run_t03020을 푼 임시 폴더> .

## 파일

| 파일 | 내용 |
|---|---|
| `fde.py` | 전체 계산과 그림 |
| `baseline_innovation_check.csv` | 주입 없는 innovation 통계(주행, 기준 궤적, 거리 구간별) |
| `empirical_thresholds.csv` | 정상 구간 99% 분위수 문턱 |
| `false_alarm_rates.csv` | 정상 구간 오경보율(주행, 구간, 채널, N, 문턱별) |
| `detection_table.csv` | 감지율, 지연(주행, 조건, 구간, 채널, N, 문턱별) |
| `detection_table_KO.md` | joint 채널의 감지율·지연·오경보율 전체 표 |
| `t03020_packets.csv` | 03-020 패킷마다의 위치 두 가지, innovation, NIS, 경보 |
| `t03020_segments.csv` | 03-020 구간별 요약 |
| `t03020_nis_vs_time.png` | 03-020 NIS 대 시간 그림 |
| `SHA256SUMS` | 이 폴더 파일의 sha256 |
