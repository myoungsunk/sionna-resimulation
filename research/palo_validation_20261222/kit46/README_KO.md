# PALO 검산 자료 및 Stage 4–6 실행 양식

2026-12-22 기준이다. 원본 저장소와 Drive 파일, 실내 사전등록 초안을 바꾸지 않았다. 소스 원문이나 원본 관측, 원본 trace는 이 묶음에 넣지 않았다. 동봉 파일은 이번 별도 검산 코드, 산출표, 후속 평가 도구와 빈 양식이다.

## 먼저 볼 파일

| 목적 | 파일 |
|---|---|
| 기존 0° 필터 재현과 동시 오차 조건 | results/f0_replay.csv, receipt_check.csv, paired_baseline.csv |
| 직접파와 RT 후처리 | audit/checks01.log, audit/s2_check.log, results/s2_checked.csv |
| 제자리와 공동 회전의 부호 차이 | results/signed_q.csv |
| 기존 144개 비교와 48개 종합 판정 | results/S3_route_audit.csv, S3_angle_audit.csv |
| 사후 위험 점검과 추가 잡음 | results/S3_sensitivity.csv, summary_nseed_screen.csv, audit/screen.txt |
| 합성 관측의 물리 범위와 민감도 | results/support.csv, ma_replay.csv, clip_diagnostic.csv, ratio_stress.csv |
| 설치 영점과 시각 정합 | results/S3_F5_worse_sign.csv, timing.csv, timing_rescore.csv |
| 원본 파일 목록과 매니페스트 | results/repository_inventory.csv, S3_manifest.csv |
| 시뮬레이션 사전 계획 | templates/PLAN_KO.md, 같은 폴더의 빈 CSV 5개 |
| 후속 검정 | tools/stage4, tools/stage5, tools/stage6의 README_KO.md |

## 실행 환경과 원본

검산에는 Linux, Python 3.12, numpy, pandas, scipy를 썼다. 압축 해제 후 최상위 폴더에서 실행한다. 검사는 assert를 사용하므로 최적화 옵션 -O를 주지 않는다. 원본 승인 코드가 포함된 입력 경로를 신뢰할 수 있을 때만 재실행한다. 파일 변환 없이 각 리비전의 파일을 사용한다. Ma 병렬 실행은 Linux fork를 사용한다.

- V는 [b6819877ecc03aec630dc7ace53ce5b4158b34ce](https://github.com/myoungsunk/sionna-resimulation/tree/b6819877ecc03aec630dc7ace53ce5b4158b34ce/research/palo_validation_20261222)의 research/palo_validation_20261222다.
- A는 [4d93b472](https://github.com/myoungsunk/sionna-resimulation/tree/4d93b47201df945dcc59dcb9d58b0a3c440e5b20/research/awpl_heading_rmse_vs_axes_20261221)의 research/awpl_heading_rmse_vs_axes_20261221이다. V/stage3/out/input_sha256.txt의 6개와 A/results/receipt.json이 필요하다.
- B는 [a0274f1e](https://github.com/myoungsunk/sionna-resimulation/tree/a0274f1e/research/awpl_rotation_info_20261221/results)의 research/awpl_rotation_info_20261221/results다. meas_drive_epochs.csv.gz와 sim_grid_los.csv.gz를 쓴다.
- T는 [소유자의 Loop trace](https://drive.google.com/drive/folders/1pfwx8phUxtfHQI8wuEvET4i1cwDVyHSq)가 있는 로컬 폴더다. tar 이름은 원래대로 유지한다. 접근 권한은 Drive의 원래 권한에 따른다.
- 결과표의 exact는 Git blob 해시를 확인한 파일, listed는 디렉터리 목록만 확인한 파일이다. 별도 SHA-256 매니페스트는 줄 끝을 복원하기도 했다. 저장소 내부의 모든 파일을 재실행했다는 의미는 없다.

## 재현 순서

네 경로는 자신의 원본 체크아웃에 맞는 절대 경로로 설정한다. 아래 코드는 새 디렉터리에서 실행하며 동봉 results를 덮어쓰지 않는다. V의 파일만 있으면 recompute.py와 screen.py부터 실행할 수 있다.

```bash
set -eu
V=/absolute/path/to/palo_validation_20261222
A=/absolute/path/to/awpl_heading_rmse_vs_axes_20261221
B=/absolute/path/to/awpl_rotation_info_20261221/results
T=/absolute/path/to/PALO_VALIDATION_20261222_LOOP_RT_TRACE
S="$PWD/audit"
mkdir rerun
cd rerun
python -B "$S/recompute.py" "$V" . > results.txt
python -B "$S/screen.py" "$V" . > screen.txt
python -B "$S/audit01.py" "$V" "$B" > checks01.log
python -B "$S/sign_audit.py" "$B" signed_q.csv
python -B "$S/verify_s2.py" "$V" "$B/meas_drive_epochs.csv.gz" "$T/loop_trace_rot.tar" > s2_check.log
python -B "$S/f0_replay.py" "$V" "$A"
python -B "$S/check_receipt.py" "$A"
python -B "$S/paired_baseline.py" "$V" "$A"
python -B "$S/timing_rescore.py" "$A" 2
python -B "$S/ma_replay.py" "$V" "$A" 4 stress
python -B "$S/diagnostic.py"
python -B "$S/replay_ratio.py" "$V" "$A" 4 > ratio_check.log
```

위의 verify_s2.py는 이번에 수행한 회전 tar 내부 검사 범위다. tar 인수를 모두 생략하면 저장소 후처리와 매니페스트만 검사한다. 아래 명령은 본 묶음 내부까지 추가 검사하는 선택지다. 이번에는 큰 파일의 내부 검사를 실행하지 못했다.

```bash
python -B "$S/verify_s2.py" "$V" "$B/meas_drive_epochs.csv.gz" "$T/loop_trace_rot.tar" "$T/loop_trace.tar" > s2_with_main.log
```

## 결과 해석

- Ma는 기존 C6에 저장된 Ma 계수와 복원한 관측을 공급했다. Mb는 저장 표를 재집계했다. 원본 FFD부터 채널과 EKF를 전체 재생성한 결과로 인용할 수 없다.
- L은 헤딩 RMSE(°), D는 0° 중앙값에서 후보 중앙값을 뺀 값이다. pair_med는 짝차의 중앙값이다. 위치·작업점은 m, out2sig는 비율, d_out2는 %p다. 2σ 이탈과 임무 실패는 다르다. 원래 CSV의 H2 표기는 tag가 0이 아닐 때 개념상 H3이다.
- risk_point는 기존 잠정 한계를 넘은 점추정이다. screened는 기존 유지 권고에 모든 경로의 점검을 더한 사후 표식이다. 원래 판정은 original에 남아 있다. S3_sensitivity의 l과 u는 초기값만 재표집한 95% 탐색 구간이다. 주행 간 불확실성이나 다중 검정 보정은 포함하지 않는다.
- paired_baseline은 위치 0.2/0.3/0.5 m와 헤딩 3/5/10°의 9개 예에서 동일 RF 출력 시점만 사용했다. 지연·무출력·미방문을 포함하는 전체 서비스 성공률이 아니다.
- clip과 ratio는 사후 민감도이다. 실측이나 채택된 수신기 모델이 아니다. 일부 부호 역전은 0에 가깝다. 원래 규칙이 산출한 권고를 채택하지 않고 파일럿 후보로만 남긴다.

## 실측 전 검정 키트

1. templates/PLAN_KO.md에서 임무, 누락 규칙, 판단 기준과 세트 분할을 정한다. scenarios는 장면과 난수, epochs는 채점 시각과 원시 링크, placement_log는 설치 후보와 기각 근거, cost_evidence는 단가 근거를 위한 추가 기록 양식이다. signed_predictions의 operation은 fixed_position 또는 joint_rotation으로 나눈다. 중앙차분 분모에는 각도 간격의 두 배를 rad로 환산해 쓴다. 이 기록 양식들은 자동 집계 입력이 아니다.
2. 원본 시뮬레이터에서 시간별 출력을 생성한다. 각 도구의 README에 따라 요약해 입력한다. Stage 4는 blocks.csv와 config.json, Stage 5는 blank의 다섯 파일, Stage 6은 별도의 layouts.csv와 costs.csv를 사용한다. Stage 5와 6의 layouts.csv는 열이 다르다.
3. 통과한 배치의 ID, 서비스 조건, 처리량, 해시를 대조해 Stage 6으로 넘긴다. 연결은 수동이고 TCO 계산기가 Stage 5 원자료와 연결된 사실을 검증하지 않는다. 도구는 신규 RT 실행, 설계 최적화, 실제 가격 조사, 주행 허가 기능을 포함하지 않는다.

합성 회귀 검사는 압축을 푼 최상위 디렉터리에서 아래와 같이 실행한다. 임계값·단가는 승인값이 아니다.

```bash
python -B tools/stage4/smoke_test.py
python -B tools/stage5/test_guard.py
python -B tools/stage6/test_tco.py
```
