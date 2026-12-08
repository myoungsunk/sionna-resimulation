# Paper 1 (AWPL) station-sweep 분석 코드 묶음 — 2026-12-07 세션

이 폴더는 2026-12-07 대화 세션에서 실행한 계산·검증·그림 코드를 그대로 옮긴 것이다. 코드는 세션 notebook에서 추출했고 내용을 고치지 않았다.

## 구성

| 경로 | 내용 |
|---|---|
| `paper1_station_sweep_analysis_20261207.ipynb` | 세션의 모든 cell(49개)과 기록된 출력. 그림은 포함하지 않음 |
| `cells/` | 같은 cell을 하나씩 `.py`로 추출한 것. 파일명은 `순번_runID.py` |
| `rt_fig3_legacy/` | 세션 초반에 shell에서 쓴 RT Fig. 3 스크립트 (BLOCK_C centerline M7 sweep용) |
| `figures/` | 세션에서 만든 그림(PNG) |
| `derived/` | cell이 만든 파생 표(CSV, 600 kB 이하만) |
| `SESSION_LOG.md` | 실행 기록(cell 번호, 시각, 쓴 파일) |
| `MANIFEST.json` | 파일 목록과 sha256 |

## 입력 데이터 (이 폴더에 없음)

cell 안의 경로는 세션 컨테이너의 staging 경로다. 다시 돌리려면 아래 원본 위치로 바꿔야 한다.

| cell 안의 경로 | 원본 (측정 PC) |
|---|---|
| `/mnt/user-data/uploads/DATA_FUSION_20261206/` | `D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127\DATA_FUSION_20261206\` |
| `/mnt/user-data/uploads/mode6_rf/` | `...\pi_rf_retrieval_P001_P024_20261206\data\campaign_p012\P001\F6_execute_E1\collection\capture\mode6_rf\` (nadir attempt) |
| `/mnt/user-data/uploads/data/<campaign>/<station>/...` | `...\pi_rf_retrieval_P001_P024_20261206\data\` |
| `/mnt/user-data/uploads/run3_fafb_20261128/` | `...\F6_LEFT_SWEEP_SHADOW_20261127\run3_fafb_20261128\` |
| `/mnt/user-data/uploads/F6_RT_INPUTS_FAFB12R5_20261207/` | `D:\SLAM_bot\F6_RT_INPUTS_FAFB12R5_20261207\` |
| `/home/claude/fig3/obs.npz` | `rt_fig3_legacy/analyze.py`의 출력 (BLOCK_C_CENTERLINE_M7 RT) |

## cell 목록

| 순번 | 파일 | 상태 | 설명 | 저장한 파일 |
|---|---|---|---|---|
| | | | **Fig. 3 측정 응답: station별 3-parameter fit, simulation 이동 겹치기** | |
| 00 | `cells/00_run_6kg12rpnar3pdafpxfd0352q19.py` | succeeded | 측정 융합 곡선 CSV 구조 확인과 station별 s(ψ) 3-파라미터 적합 |  |
| 01 | `cells/01_run_dhwctswc1ts869gqg5ayk57mqe.py` | succeeded | 측정 A−B를 s로 변환하고 station별 (s0, η, ψ0) 적합 |  |
| 02 | `cells/02_run_rkaqp33bxcqsshxrmvj55qc3y2.py` | succeeded | 측정 station sweep으로 시뮬레이션 Fig. 3과 같은 형식의 2-패널 그림 작성 및 배치 점검 | Fig03_meas_response.png |
| 03 | `cells/03_run_5v0n0a5m94kn1cg7bdcbyw409n.py` | succeeded | 패널 (b)의 station 연결선을 빼고 같은 경로로 다시 저장 | Fig03_meas_response.png, Fig03_meas_station_fits.csv |
| 04 | `cells/04_run_xj0vvx7mcphxkcapgac6tp8xva.py` | succeeded | 패널 (b)에 시뮬레이션의 ψ0 이동(direct path, corridor)을 추가해 같은 경로로 다시 저장 | Fig03_meas_response.png |
| 05 | `cells/05_run_dfes9avn8d001saa6h7w7689cs.py` | succeeded | 패널 (b) 범례를 데이터와 겹치지 않는 오른쪽 아래로 옮겨 다시 저장 | Fig03_meas_response.png |
| 06 | `cells/06_run_026wb3af49mevhcewb9a1hffdc.py` | succeeded | 패널 (b) 범례를 축 바깥 위쪽으로 옮겨 데이터와의 겹침을 없애고 다시 저장 | Fig03_meas_response.png |
| 07 | `cells/07_run_7km57eesqjvphdp3cb1zyxfh5y.py` | failed | 측정 station sweep으로 식 (4)의 π-주기성, 우함수성, 고조파 구성, 감도 예측을 직접 검정 |  |
| 08 | `cells/08_run_5fthmex2xgkjb2k15b3hx2211n.py` | succeeded | nadir를 P012로, 포트 A를 anchor와 같은 편파로 두고 측정과 시뮬레이션(같은 편파 조합)을 한 그림에 다시 작성 | Fig03_meas_response.png, Fig03_meas_station_fits.csv |
| 09 | `cells/09_run_f6r9mv0ev6zpr6nswmfsk3ywt4.py` | succeeded | 시뮬레이션을 좌우 거울상(ψ0 부호 반전)으로 두었을 때 측정과의 일치도 계산 |  |
| | | | **수식 검증 1차 (harmonic, pose 통계)** | |
| 10 | `cells/10_run_j2mq7ea0xxp4wj1w89p6v8fw5n.py` | succeeded | 실측 station sweep의 패킷 단위 s 분산, 시도 간 반복성, 모델 잔차, heading 등가 잡음 계산 | meas_pose_statistics.csv |
| 11 | `cells/11_run_91bwm342jjc5chgybtz5jbeyxv.py` | succeeded | 시뮬레이션을 좌우 거울상으로 두고 측정과 겹친 그림을 같은 경로로 다시 저장 | Fig03_meas_response.png |
| | | | **range: antenna delay, y-offset 가설, two-port ranging 규칙** | |
| 12 | `cells/12_run_3hv4f3tyaab1mp8mfcjje5kd5z.py` | succeeded | station별 측정 거리로 높이차와 안테나 지연(거리 bias)을 추정하고, nadir 근처만 썼을 때의 조건수 확인 |  |
| 13 | `cells/13_run_4nrvb8ck3mstteeewybpvv0s36.py` | succeeded | heading 0° 자세의 측정 거리만으로 높이차 1.20 m와 1.24 m에서 안테나 지연(거리 bias) 계산 |  |
| 14 | `cells/14_run_7fp0b1mxtgx0bjmj8ande4kxkp.py` | succeeded | B 포트 거리와 B−A 도착 차가 포트 전력·heading에 따라 달라지는지 확인 |  |
| 15 | `cells/15_run_am491vb8ygtr14qs0gy23tgbay.py` | succeeded | 높이차 1.568 m로 포트별 안테나 지연과 거리 구간별 잔차 다시 계산 |  |
| 16 | `cells/16_run_cdsbqcb6et10bj0tm2w7afg91c.py` | succeeded | anchor와 sweep 직선 사이의 y 오프셋을 가정했을 때 거리 잔차가 줄어드는지 계산 |  |
| 17 | `cells/17_run_dsn7ndhsa342cegpawr6k5c9p9.py` | succeeded | heading을 모르는 상황에서 두 포트 거리를 쓰는 규칙(강한 포트, 빠른 쪽, 전력 가중 평균 등)별 거리 bias와 heading 의존성 비교 |  |
| | | | **CIR 디코딩과 두 포트 CIR overlay (nadir)** | |
| 18 | `cells/18_run_kcme49x5x778dd6ebpnwa3kbnz.py` | succeeded | FAFB12R5 zip에서 rf_transport.py 위치와 frame 포맷 확인 |  |
| 19 | `cells/19_run_tem01z4dqvbewf9qgbmv5eqhaa.py` | succeeded | nadir 0° rfb5 frame 구조 확인 (CIR slot, rx 항목) |  |
| 20 | `cells/20_run_wtr3yad6snpya4hgk178ztvp6v.py` | succeeded | nadir 3개 heading에서 A/B 포트 CIR을 공통 시간축으로 정렬하고 수치 요약 |  |
| 21 | `cells/21_run_fcx4386mm62jk0kc726a7dvmna.py` | succeeded | nadir에서 A/B 포트 CIR 공통 시간축 overlay 그림 | Fig_cir_overlay_nadir.png |
| 22 | `cells/22_run_5rw1eexs0j86ydrkmkqpxbtbx5.py` | succeeded | CIR overlay 그림 layout 수정 (라벨 위치, 패널 표기) | Fig_cir_overlay_nadir.png |
| | | | **P_A+P_B 합성 leading-edge ranging 검증 (11 station)** | |
| 23 | `cells/23_run_cdqrb5n0pbgcyrjk0w562h7ceb.py` | succeeded | station–campaign–원본 경로 대응표 확인 |  |
| 24 | `cells/24_run_1e8fa4pba0zkkpcgphne7pqsj0.py` | succeeded | 11개 station의 CIR에서 P_A+P_B 합성 leading-edge 검출과 LDE 기반 range 비교용 txn 표 생성 | cir_sum_txn.csv |
| 25 | `cells/25_run_mebcbq2j55yz17cyns7hz51knh.py` | succeeded | leading-edge 검출을 왼쪽부터 첫 crossing으로 바꿔 재계산하고 estimator별 heading 의존성·거리 의존성 통계 | cir_sum_txn.csv, cir_sum_txn_b.csv |
| 26 | `cells/26_run_172np1dvb9byg09tdv7v8nkexp.py` | succeeded | 남은 heading 의존성의 harmonic 분해 (station별 1ψ·2ψ 성분) |  |
| | | | **clock offset(CI vs timestamp), heading별 range bias의 재현성** | |
| 27 | `cells/27_run_rj86btb8g552bm07rv06g3tc8w.py` | succeeded | 포화 수준 대조와 clock offset(CI vs timestamp) 기반 range bias 가설 검정 |  |
| 28 | `cells/28_run_43vn6aadc5nes0g0k5j6sx9p6w.py` | succeeded | rf_probes_r5.csv 구조 확인 (반복 attempt 식별용) |  |
| 29 | `cells/29_run_yp182v49hk1rcbphnfyx91arx1.py` | succeeded | station 내 heading별 range bias의 반복성·공간 연속성·harmonic 구성 조사 |  |
| 30 | `cells/30_run_3c0ecxrkrpp7a3k0t2xtxvrkpp.py` | succeeded | summary.json·point.json에 clock 재계산에 필요한 값이 있는지 확인 |  |
| 31 | `cells/31_run_px7yhsvfk1kar0k3kf4csqkk6s.py` | succeeded | CSV만으로 가능한 clock 보정 범위 평가: txn별 CI 잡음 크기와 전체 데이터의 clock offset 분포 |  |
| | | | **II장 수식 검증 6-panel 그림** | |
| 32 | `cells/32_run_mb02d46p4r8th8a2asrjamjg5h.py` | succeeded | station sweep에서 pose별 s 통계, station별 3-parameter fit, harmonic, heading 역산 오차 계산 | eqcheck_fits.csv, eqcheck_pose.csv |
| 33 | `cells/33_run_33t2tq8mdpbpzbbppzprqt9egk.py` | succeeded | station sweep으로 II장 수식을 검증하는 6-panel 그림 | Fig_eq_verification_station_sweep.png |
| 34 | `cells/34_run_5gc0w6c7z5ysr8n39pffb5s5fc.py` | succeeded | 수식 검증 그림 layout 수정 | Fig_eq_verification_station_sweep.png |
| | | | **포트 이득 보정 확인, heading 역산 오차, 잡음 주입, 수정 예측식** | |
| 35 | `cells/35_run_fwsrnqte2k3h9j6rzxpcxb8bqe.py` | succeeded | nadir의 A(0°)·B(90°) co-pol 전력으로 포트 이득 보정값을 구하고 fit 파라미터 변화 확인 |  |
| 36 | `cells/36_run_16fwawkkg3ftda2f61jt9qega6.py` | succeeded | s에 잡음을 주입한 heading 역산과 실제 packet 단위 역산을 감도별로 비교하는 그림 | Fig_heading_error_noise_injection.png |
| 37 | `cells/37_run_0jzts915nfqxv06dp62mg800yr.py` | succeeded | null까지 유효한 수정 예측식을 Monte Carlo와 실측(잡음 주입, 실제 packet)에 대조 | Fig_heading_error_corrected_prediction.png |
| 38 | `cells/38_run_gf5b3vagm7jhkq2zfam6fmtmvf.py` | succeeded | 수정 예측식의 결합 차수 p를 Monte Carlo로 고르고 최종 그림 작성 | Fig_heading_error_corrected_prediction.png |
| | | | **회전 불변성 그림(range vs s), 2/3-변수 fit 잔차** | |
| 39 | `cells/39_run_1a7gk540szwk2fv0ybgecqcjyf.py` | succeeded | 실제 트랙·anchor 둘레로 회전한 트랙·DR 트랙에 대한 range와 s 비교 그림 (station sweep 측정 기반) | Fig_range_vs_s_rotation.png |
| 40 | `cells/40_run_ce5frsemwv70tw7gbrp22qvze0.py` | succeeded | 회전 불변성 그림 layout 수정 (범례·라벨 위치) | Fig_range_vs_s_rotation.png |
| 41 | `cells/41_run_xr7zpvv4ztg8d4tk7ahjz023tb.py` | succeeded | station별 2-parameter(η, ψ₀) fit과 3-parameter fit의 잔차 비교, 거리별 R_ss 후보값 |  |
| | | | **RT(F6 실측 map) vs 측정 vs 이전 복도 simulation** | |
| 42 | `cells/42_run_kt9cksds42fhj3r5rta6pcv3j9.py` | succeeded | RT 결과 파일 구성과 설정, 기존 비교 요약 확인 |  |
| 43 | `cells/43_run_39qv3ckxnhk95vnhasbankmxhy.py` | succeeded | RT(full, LoS)와 측정의 s 응답을 station별 3변수 fit으로 비교 | rt_vs_meas_fits.csv |
| 44 | `cells/44_run_arbx2hbeevvhe7gygqd55j4mj7.py` | succeeded | 이전 일반 복도 simulation 결과 파일 구조 확인 |  |
| 45 | `cells/45_run_fj8t4b8qw7x0y3wrjec0d11smk.py` | succeeded | 측정 대비 일치도: 새 RT(실측 map) vs 이전 일반 복도 simulation, 그리고 ψ₀ fit의 불확도 |  |
| 46 | `cells/46_run_s2gavycrm24bjczp4x8pmxeyvb.py` | succeeded | 새 RT의 채널에 측정과 같은 first-path 처리를 적용해 측정·이전 simulation과 다시 비교 | rt_meas_matched_fp.csv |
| | | | **표 vs 3변수 모델 전이 시험, Fig. 4(a) 초안** | |
| 47 | `cells/47_run_h2wreb4v8gsaajj4htqnh6te3m.py` | succeeded | station 하나를 빼고 이웃 station으로 예측: 표 보간 vs 3변수 파라미터 보간 | loso_table_vs_model.csv |
| 48 | `cells/48_run_7q74j2vgh0q99x7njctkf3s826.py` | succeeded | Fig. 4(a): 한 station에서 ideal·practical 모델·simulation·측정을 한 그래프에 | Fig04a_practical_model_station.png |

## 다시 실행할 때 알아둘 점

- cell은 세션 순서대로 실행된 기록이다. 세션 중 kernel이 여러 번 초기화되어, 뒤쪽 cell은 대부분 단독 실행되도록 쓰였지만 앞쪽(00–17) 일부는 바로 앞 cell의 변수를 쓴다.
- 여러 cell이 `$CS_WORKDIR/.cache/`의 중간 파일을 읽는다. 그 파일을 만드는 cell: `eqcheck_pose.csv`·`eqcheck_fits.csv`(32), `capture_bias.csv`(29), `cir_overlay.npz`(20), `cir_sum_txn*.csv`(24, 25), `clock_txn.csv`(27), `rt_vs_meas_fits.csv`(43), `rt_meas_matched_fp.csv`(46), `loso_table_vs_model.csv`(47).
- 용량 때문에 넣지 않은 중간 파일: `cir_overlay.npz` (1614 kB), `cir_sum_txn.csv` (1634 kB), `cir_sum_txn_b.csv` (3078 kB), `clock_txn.csv` (2058 kB). 위 cell을 다시 돌리면 생긴다.
- 그림 cell의 첫 블록은 세션의 그림 도구를 불러오는 코드다. 그 도구가 없으면 `figure helpers not loaded`를 출력하고 기본 matplotlib 모양으로 그린다.
- 상태가 failed인 cell(07)은 기록을 위해 그대로 두었다.

## 범위와 한계

- 측정 데이터는 R5 station sweep만 사용했다. 실주행 데이터는 포함되지 않았다.
- RT 비교는 `TX0 + RX A/B 맞바꿈` 대응을 썼다. 이 대응이 맞는지는 RT 설정에서 확인이 필요하다.
- 결과 해석과 논문 문안은 이 폴더에 없다. 여기에는 코드와 그 출력만 있다.
