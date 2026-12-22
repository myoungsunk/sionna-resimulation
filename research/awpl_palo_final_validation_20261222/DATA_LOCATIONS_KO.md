# 검증 자료 위치 (2026-12-22 조사)

"저장소"는 `myoungsunk/sionna-resimulation`의 브랜치와 경로다. LFS 객체는 이 조사 시점에 내려받을 수 있었다.

| 과제 | 자료 | 위치 | 상태 |
|---|---|---|---|
| Stage 0 | C6 코드·입력·계수·Table I·seed별 시계열 | `analysis/awpl-c6-range-error-20261217` @ `1c66685`, `research/awpl_c6_range_error_20261217` | 저장소에 있음 |
| ① | R30 Loop 원본 rosbag(84 MB), scans, lidar_estimate, rf_odom | `data/r30-rf-raw-20261213`, `b_loop3_rf/collection/` (LFS) | 저장소에 있음 |
| ① | R30 지도 정합 궤적(no_curtain, full_map), `mapref.py`, clock_check | `data/r30-map-reference-20261214` (`1690fb5b`) | 저장소에 있음 |
| ① | 정적 지도(51 stop scan), cartographer 지도, R13 C2 원본 | `data/b-c2-r13-20261211`, `data/b_c2_r13_20261211/` | 저장소에 있음 |
| ① | C2 `truth.py`(2.536°), `mapicp.py` | `analysis/awpl-meas-ekf-bc2-20261211`, `research/awpl_meas_ekf_bc2_20261211/` | 저장소에 있음 |
| ① | `mapicp_C2.pkl` | `research/cir_ekf_b_c2_20261215/stage/work/` (LFS) | 저장소에 있음 |
| ① | 12/21 factcheck: δ 재현, Loop 기준 비교, 시계 | `claude/project-thread-6py7a7`, `research/awpl_review_factcheck_20261221/` | 저장소에 있음 |
| ① | kit `sweep.scanproc.scan_to_base_points` | PC (`dev_template/.../runtime`) | PC에만 있음. 이번에 다시 구현해 저장 궤적과 일치 확인 |
| ① | Loop Table I 기준의 원천 `ekf_timeseries_Loop.csv` | `claude/awpl-pc-evidence-20261222`, `data/awpl-pc-evidence-20261222/01_loop_table1_source/` | 저장소에 올라옴(12/22). `mapicp.py`+`truth.py`로 R30 원본에서 재현됨 |
| ① | LIDAR_DEGRADE_HEADING_20261221, TIME_SYNC_CHECK_20261222 | `claude/awpl-pc-evidence-20261222`, `.../02_fusion_fafb13/` | 저장소에 올라옴(12/22) |
| ① | 2.536° 최초 결정 근거 | `truth.py` 규칙(초기 구간 map-ICP − kit yaw 중앙값) | 별도 기록은 PC에도 없음 |
| ① | 주행 당시 LiDAR 장착 실측 기록, 외부 GT | | 어디에도 없음. 처리용 등록값(−0.087 m, 0.0314 rad)은 `04_lidar_mount_record/` |
| ② | 직하부 36 pose(실측 헤딩, PRIMARY s), 1,078 거래, 26 sweep 계수 | C6 `inputs/poses.csv`, `inputs/polarization.csv`, `calibration/sweeps_26.csv` | 저장소에 있음 |
| ② | R5 station 원시 기록(포트별 전력) | `data/b-c2-r13-20261211` `station_sweep/DATA_FUSION_20261206/` (LFS), `data/cir-r5-sweep-20261214` | 저장소에 있음(이번에는 쓰지 않음) |
| ② | Fig. 2 제작 소스(`AWPL_Fig2_PRIMARY`, `origin_fig2_eq4.py`) | PC | PC에만 있음. 재적합에는 필요 없음 |
| ② | 챔버 시료와 장착 안테나 대응, 포트 결선 | | 어디에도 없음(12/21 factcheck) |
| ③ | 12/21 축 분해(e_ψ/e_α/e_β), 필터 진단 | `claude/project-thread-25c1mz`, `research/awpl_heading_rmse_vs_axes_20261221/` | 저장소에 있음 |
| ③ | LOOP_RANGE_CAUSE_20261222, AVG_MODE_COMPARE_AB_20261222 | `claude/awpl-pc-evidence-20261222`, `.../02_fusion_fafb13/` | 저장소에 올라옴(12/22) |
| 전체 | AWPL_review_evidence.zip | `claude/awpl-pc-evidence-20261222`, `.../03_review_zips/` | 저장소에 올라옴, 해시 일치 |
| 전체 | AWPL_review_raw.zip (414 MB) | MSK Google Drive `AWPL_PC_EVIDENCE_20261222/` | Drive에 있음(이번에 열지 않음) |

관련이지만 다른 연구: `analysis/palo-validation-20261222`(태그 장착각), `analysis/pol-heading-causal-20261221`(편파 관측 인과 분석 P0–P9).
