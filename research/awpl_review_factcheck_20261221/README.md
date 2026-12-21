# AWPL 추가 심사 검토 결과 사실 확인 (2026-12-21)

외부 검토(85점 재평가)가 제시한 수치·코드 지적을 C6 release(`analysis/awpl-c6-range-error-20261217` @ `1c66685`)와 저장소 원본 데이터로 대조했다. EKF는 다시 돌리지 않았다. 검토가 말한 ZIP 두 개는 project 폴더와 저장소에서 찾지 못했다. 대신 같은 원본(C6 inputs, R30 원본 커밋 `1690fb5b`, bench 7-dataset zip, `C2_diag.npz`, R5 sweep raw)을 썼다.

## 판정 요약

| 절 | 검토 주장 | 판정 | 재계산 / 근거 |
|---|---|---|---|
| Table I | 120개 시계열 재집계 일치 | 맞음 | 6칸 모두 일치. Loop 12.6706/40.3498/5.3610°, Zigzag 6.5061/5.3327/2.0315° (`lidar_reference/out/claim_D_table1.csv`) |
| 2.1 | Zigzag ψ_ref = ψ_ICP − 2.536° | 맞음 | δ = 2.5361°, `truth.py:3-11` 재실행 결과가 `Zigzag.npz` Tr과 완전히 같음. early mask는 평가 시작 후 12.35 s까지 포함 |
| 2.1 | δ 2.542° → 6.51/5.34/2.03, 2.422° → 6.40/5.23/1.99 | 맞음 | 2.5420°(경계 포함)·2.4218° 재현. 경계를 strict로 자르면 2.5437°, 결과는 같은 반올림 |
| 2.2 | Loop 별도 지도 정합 기준 12.51/40.19/5.51°, 차이 median 0.223°, p95 0.531°, max 1.027° | 수치 맞음, 설명 일부 틀림 | 수치는 그대로 재현(Proposed 5.515°). 그러나 기존 Loop 기준은 `b_loop3_rf_map.csv`가 아니다. `prepare.py:84`가 그 파일을 읽지만 `prepare.py:65-70`에서 `ekf_timeseries_Loop.csv`의 `yaw_gt_deg`(저장소 밖 `EKF_REFERENCE_DIR`)와 하드코딩한 map ICP scan 2개로 덮어쓴다. 검토의 "별도 지도 정합(커튼 제외)" 궤적이 바로 `b_loop3_rf_map.csv` = `1690fb5b:map_reference/trajectories/b_loop3_no_curtain.csv`다. 커튼 포함판은 12.55/40.23/5.48° |
| 2.3 | 시계 보정 최대 잔차 Loop 19.27 ms, Zigzag 13.61 ms, 2 ms·5 ms 기준 미충족 | 맞음, 해석 보완 필요 | `clock_fit.json` `residual_abs_max_ns` 19,273,015 / 13,610,964, 두 기준 flag 모두 false. 등가 heading 차이 RMS 0.0426°/0.0322°, max 0.1299°/0.1013° 재현. 단 `1690fb5b:clock_check/README_KO.md`는 19.27 ms를 늦게 처리된 burst 현상으로 보고 Loop의 실제 오차를 0.94 ms로 정리했다(이때 heading 차이 RMS 0.002°). Zigzag(R13 C2)의 같은 분석은 저장소에 없다 |
| 3 | A ↔ ctrl 1, B ↔ ctrl 0 | 맞음 | bench 7,246/3,610 probe, Loop raw 7,072/7,100 probe, C2_diag 전 거래에서 A = ctrl 1, B = ctrl 0. `geometry.json` "logical_control" A=1, B=0 |
| 3 | Port A = firmware path 0, CTRL HIGH | 확인 불가 | firmware switch 소스나 회로도가 저장소·project 폴더에 없다. 기록된 값은 ctrl=1뿐 |
| 3 | A ↔ P+ ↔ LP_p45, B ↔ P− ↔ LP_m45 | 부분 | 결선 측정이 아니라 명명 규칙이다. `make_ant_figs.py`는 chamber port1 = A = +45°, `antenna_rf_spec_20261214/rot.py:15`는 "port1 = −45 (MSK)"로 서로 다르다 |
| 3 | 챔버 Port1 +45°/Port2 −45°, 로봇 장착 기록은 반대, 실제 결선 미확인 | 맞음 | 이전 작업 메모의 MSK 기록과 같다. 저장소도 결선을 미확인으로 둔다 |
| 3 | Fig. 5 XPD 20.061 / 30.185 dB | 0.1 dB까지 맞음 | `ant_fig_summary.json` A_rot45 20.1, B_rot315 30.2 dB. 다른 회전은 16.4(A_rot315), 23.9 dB(B_rot45)라 단일 평면 값이다 |
| 3 | 181 각도, HFSS 곡선과 CSV 최대 차이 0.000050 dB | 확인 불가 | `pat/LP_*_PORT*.txt`, `ffd/LP_p45.ffd`, `LP_m45.ffd`, Fig. 5 출력 CSV가 없다 |
| 4 | 38 세션, 10,856 probe | 맞음 | in3 = `1.absorber-25 cm`, in4 = `captures_w-absorber`, in5 = `captures_w-absorber+timedrift` (17+9+12 세션) |
| 4 | 전력차 변동폭 3.785→0.653 (82.7%), 3.996→1.300 (67.5%), 4.098→0.928 (77.3%) | 맞음, 조건 있음 | 같은 송신 단계 P의 세션을 합쳐 median을 낼 때만 정확히 나온다. 세션별로 보면 73.4/64.2/74.4%. 보정 모델을 만든 데이터에서의 평가다 |
| 4 | bench RX −98.14 ~ −81.02 dBm, 포함률 Loop 98.23%, Zigzag 99.48% | 맞음, 조건 있음 | 13,921/14,172, 3,626/3,645 probe. 최솟값 −98.14는 bench README가 제외한 in3 P8 세션에서 나온다. P8을 빼면 −95.40 dBm, 포함률 94.5%/98.3% |
| 5 | 정지 sweep은 반복 포트 dBm 평균, 주행은 mW 평균 | 맞음 | `station_recal.py:48-60`(수신별 4자리 반올림 → dBm 평균 → tanh), `drive_recal.py:57-71`(mW 평균 → 정규화 차). `awpl_rxlevel_recal_mw_20261213/README.md`에도 "사용자 지시에 따라 B·C2는 mW"로 적혀 있다. mW로 다시 계산한 s가 C6 Loop·Zigzag 입력과 정확히 같다(최대 차이 0) |
| 5 | \|Δs\| median 0.00043/0.00090, p95 0.01528/0.01067, RMS 0.01981/0.01511, max 0.60655/0.32638, 0.1 초과 32/6건 | 맞음 | 0.00043/0.00091, 0.01527/0.01066, 0.01981/0.01511, 0.60655/0.32638, 32/6 (4,724/1,215 거래, 마지막 자리 반올림 차이만) |
| 5 | Loop 4022: A1 −85.17, B −92.78, A2 −102.38 dBm, 64 ms 사이 17.2 dB | 수치 맞음, 해석 보완 필요 | A1→A2 `esp_us` 간격 64.0 ms. 그러나 같은 두 probe의 전체 RX 전력은 −86.93 → −87.44 dBm, CIR 전력 200 → 192로 거의 같고 FP index만 749.36 → 743.69로 5.7 sample 앞당겨졌다. 채널 변화보다 first-path 검출이 약한 앞쪽 sample로 튄 경우로 보인다 |
| 6.1 | Loop range 잔차 2,351건, 평균 −22.67 cm, RMS 27.65 cm, 음수 96.21%, lag-1 0.582 등 | 맞음 | 모든 값과 거리 구간별 평균이 같다. 조건: drive anchor, 평가 window, 0.5–15 m, 시간순 연속 유효 관측의 lag-1, 수평거리 구간 |
| 6.3 | 편파 잔차 평균 0.0426/0.0059, RMS 0.2063/0.2272, lag-1 0.800/0.800, 거리·편파 상관 −0.0403/0.0055 | 맞음 | Loop 평균 0.0425, RMS 0.2062로 넷째 자리만 다르다. 정지 sweep lag-1 0.795는 C6 README 값과 같다 |
| 7 | 22 station, 26 sweep, 895 pose, 약 6.4 m | 맞음 | 6.37 m |
| 7 | 순수 RF 거래 131.18분, pose당 8.79 s | 거의 맞음 | 130.85분, 8.77 s (차이 0.25%, timestamp 필드 선택 차이로 보임) |
| 7 | 준비·대기 포함 RF 작업 282.76분 | 확인 불가 | tag 로그상 RF 활동은 pose당 약 10.1 s(합 151.1분)뿐이다. 나머지는 Pi 쪽 `capture.json` 같은 기록이 필요하다 |

## 7절과 손익분기 분석(ludwyz)의 차이

정의가 다르다. 검토의 131분은 RF가 켜진 시간만 센다. ludwyz의 pose당 44.6 s와 station당 약 27분은 회전·정렬을 포함한 실제 경과 시간이다. 26 sweep의 유효 pose를 실제 경과 시간으로 합치면 709.4분(11.8 h)이다. ludwyz의 13.9 h는 측정값이 아니라 26 sweep × 36 yaw × 45.6 s + 준비 시간으로 세운 모델값이다. 논문에 보정 시간을 쓰면 어느 정의인지 밝혀야 한다.

## 폴더

- `lidar_reference/`: 2절, Table I (`code/claim_*.py`, `out/claim_*`). 일부 입력(LFS `mapicp_C2.pkl`, `lidar_estimate.jsonl`, `1690fb5b`의 map reference·clock 파일)은 저장소 밖 `/home/user/work`에 풀어 썼다.
- `ports_compression/`: 3·4절. `raw/`(LFS zip과 풀어낸 수신 기록, 538 MB)는 커밋하지 않았다. `code/`가 zip 경로를 인자로 받는다.
- `power_averaging/`: 5절 (`code/power_avg.py`, `out/txn_s_mw_vs_dbm.csv`, `out/power_avg_summary.json`, `out/txn4022_probes.txt`).
- `residuals_caltime/`: 6·7절 (`code/residuals.py`, `code/caltime*.py`, `out/`).

## 주의

- `rf_txn_*` CSV의 `rx_A_dbm`, `rx_B_dbm`은 firmware 보정값이다. bench 범위 포함률을 이 열로 계산하면 61.9%/35.1%로 틀린다.
- 확인 불가 항목에 필요한 파일: firmware switch 제어 소스나 회로도, HFSS `pat/`·`ffd/` 원본과 Fig. 5 출력 CSV, Pi 쪽 `capture.json`, 기존 Loop 기준 `ekf_timeseries_Loop.csv`의 생성 경로, R13 C2의 시계 오차 분석.
