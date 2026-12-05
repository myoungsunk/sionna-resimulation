# N1–N6 앵커 TX1(−45°) V1 평가

## 입력과 평가 조건

기존 BLOCK_C 앵커 B, 로봇 장착각 0°의 N1–N6 Full 채널에서 송신 축 인덱스 1을 선택했다. 수신 두 포트와 257개 주파수 bin은 원본 그대로 사용했다. 채널 및 pose 입력 SHA-256은 CIR 보고서에 있다.

V1의 5개 arm(H0, H1S, H2S-SWB, H2S-SWB-U0, H2), B0·L2_GYRO_ARW 두 조건, 10–29·70–89번 seed, 궤적별 odometry, 초기 상태 및 채점 코드를 기존 TX0 평가에서 재사용했다.

- CIR은 동결된 Hann·첫 경로·특징 추출 코드를 TX1에 적용했다. 같은 래퍼에서 TX0를 추출한 CSV는 압축 해제 후 기존 TX0 특징표와 바이트 단위로 일치했다.
- FFD는 송신 bank를 TX1로 선택하고 수신 bank 두 개를 사용했다. 거리 예측 및 거리 Jacobian은 TX0와 수치 검사에서 동일했다.
- 200개 station × 36 yaw 원본으로 TX1 SWB와 거리 HGB, 40개 x-column 교차검증 분산을 계산했다.
- H2는 원래 R2/R4/R5 Full 학습 7개 case의 9,519행을 TX1으로 다시 추출했다. 거리 라벨은 기하와 \(B_{\mathrm{OLD}}\), 편파 라벨은 포트별 native FFD에서 계산했다. TX0 재구성으로 원래 라벨 정의를 확인했다. Power 학습의 대상 위치 0.1 mm 제외와 HGB의 비가중 학습 조건을 적용했다. N1–N6는 평가지로 사용했다.

## 파일

| 파일 | 내용 |
|---|---|
| OBSERVATION_FEATURES.csv.gz | TX1 CIR 특징과 pose ID 6,389행 |
| V1_PERSEED.csv | 조건·seed·궤적·arm별 V1 지표 2,400행 |
| V1_CELL_REPORTS.json.gz | seed·운동 조건별 원래 재생기 집계 80개 |
| V1_TX1_PAIRED_SUMMARY.json | TX0와 같은 2,400개 키를 맞춘 기술 통계 |
| CIR_FEATURES_REPORT.json, CIR_PARITY.json | 원본 SHA 및 TX0 추출 일치 확인 |
| CAL_TX1_REPORT.json, H2_TX1_DONORS_REPORT.json, H2_PACKET_REPORT.json | SWB·HGB·H2 학습과 입력 확인 |
| V1_TX1_PREFLIGHT.json, V1_REPLAY_REPORT.json, EXECUTION.json | 실행 환경, 검증, 소요 시간 |
| SHA256SUMS | 업로드 파일 체크섬 |

`head`는 도 단위 heading RMSE, `xy`는 cm 단위 2D 위치 RMSE, `nees3`는 3차원 pose ANEES이다. `pose95`, `xy95`, `head95`는 0–1 범위의 95% 포함률이다. 쌍 비교 요약에는 각 arm·조건의 240개 route–seed 지표를 동일 가중치로 평균했다. 포트 변경과 포트별 재보정의 합친 효과를 보여 주는 기술 통계다.

## 평가 결과

V1 재생은 225.35초, 보정과 검증을 포함한 Snowball 실행은 4분 11초였다. CIR의 두 포트 추출은 약 4초였다. 평가 키 2,400쌍이 모두 일치했고, H0 지표의 최대 절대 차이는 0이었다. 아래는 각 조건에서 궤적·seed별 지표를 평균한 값이다.

| 조건 | arm | heading RMSE TX0 → TX1 | pose ANEES TX0 → TX1 |
|---|---|---:|---:|
| B0 | H2S-SWB | 1.47° → 1.20° | 37.15 → 89.90 |
| L2_GYRO_ARW | H2S-SWB | 1.45° → 1.27° | 19.27 → 59.31 |
| B0 | H2 | 1.96° → 2.41° | 17.16 → 36.68 |
| L2_GYRO_ARW | H2 | 1.96° → 2.38° | 14.78 → 29.77 |

## 재현

Snowball 원본은 `/home/KMS/BLOCK_C_M7_N1_N6_20261124_U37mIR8l`이며, 이번 작업 경로는 `/home/KMS/BLOCK_C_N1_N6_TX1_20261205_owd8N5Sr`이다. 원본 RT 재실행 없이 `extract_n1_n6_cir.py`를 기존 V1 이미지에서 `/run/results --feature-source /run/code/c2913abc9347_features.py --reference-frequencies /run/cir_reference/freqs_hz.npy --output-dir /tx1/cir_tx1 --tx-port 1`로 실행했다. `run_n1_n6_tx1.sh`는 보정, H2 입력 준비, V1 재생에 사용한 입력 마운트와 이미지 digest를 기록한다. 재현 실행은 출력 경로가 비어 있는 별도 디렉터리를 사용한다.

CIR 추출 후 최초 비교 명령에서 `cmp`를 찾지 못해 종료 코드 127이 남았다. 이미 생성된 두 CSV를 Python의 gzip 바이트 비교로 확인해 `CIR_PARITY.json`에 기록했다.

## −45° station sweep

`SWEEP_FEATURES_TX1.csv.gz`는 BLOCK_C 앵커 B의 −45° 송신 포트에서 계산한 7,200행(200 station × 36 yaw)의 특징표다. [기존 +45° 특징표](https://github.com/myoungsunk/sionna-resimulation/blob/066162e475a351682e7cfcd39d857692dc7cda62/research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8/step3_sweep/dev_02/code/SWEEP_FEATURES.csv.gz)와 같은 gzip CSV, 같은 38개 열과 순서, 같은 pose 행 순서를 쓴다. 두 수신 포트를 사용한다.

- `e_r`는 관측 거리에서 `d3 + B_OLD`를 뺀 값이다. `e_s`는 Full의 첫 경로 편파값에서 같은 TX1의 LoS 첫 경로 편파값을 뺀 값이다.
- `a`는 동결 FFD 모형에서 기준 yaw의 tap을 고정한 채 ±0.5°로 중앙차분한 LoS 편파 민감도(rad 기준)다.
- `export_tx1_station_sweep.py`는 기존 Snowball Full·LoS를 재사용한다. 원본 +45°도 재계산해 7,200행의 모든 열을 비교했고, 기존 −45° 보정용 표와 겹치는 24개 열을 비교했다. 입력·출력 해시와 수치 오차는 `STATION_SWEEP_TX1_REPORT.json`에 있다.
