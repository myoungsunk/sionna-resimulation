# PALO 검증 자료 사용법

`PALO_protocol.md`는 16쪽 가이드의 수정 가능한 원고다. 수식과 표가 있다. 같은 폴더의 `angle_chart.svg`가 4쪽의 그래프다. 이 묶음에서 직접 실행할 수 있는 범위는 기존 직접파 격자에서 태그 회전 후보를 선별하는 계산과 향후 시험 결과의 커버리지 판정이다. 신규 다중경로 RT, EKF, 현장 주행 결과는 아직 없다. 외부 원자료는 포함하지 않았다.

## 1. 실행 준비

압축을 풀고 이 파일이 있는 폴더에서 실행한다. Python 3.12.16으로 검증했다. 별도 가상환경에서 사용하는 것을 권한다.

```sh
python -m pip install -r requirements.txt
python -B test_protocol.py
```

합성 자료로 거리의 회전 불변성, 편파 공동 회전 차분, 짝지은 방문 계획, 정확 신뢰하한, 누락·미방문·면적 가중을 확인한다.

## 2. 태그 장착각 결과 재현

[전역 회전 정보량 프로젝트](https://github.com/myoungsunk/sionna-resimulation/tree/claude/project-thread-9nxcuw/research/awpl_rotation_info_20261221)에서 다음 두 파일을 내려받아 압축 상태로 `input` 폴더에 둔다. GitHub에서 각 파일의 원본 다운로드를 사용한다. 두 파일이 든 results 폴더나 상위 프로젝트 폴더를 직접 지정해도 된다.

- [meas_drive_epochs.csv.gz](https://github.com/myoungsunk/sionna-resimulation/blob/claude/project-thread-9nxcuw/research/awpl_rotation_info_20261221/results/meas_drive_epochs.csv.gz)
- [sim_grid_los.csv.gz](https://github.com/myoungsunk/sionna-resimulation/blob/claude/project-thread-9nxcuw/research/awpl_rotation_info_20261221/results/sim_grid_los.csv.gz)

```sh
python -B screen_angles.py --source input --out screen_output
```

원본 해시와 격자, 행 수, 0°와 360° 일치, 원자료의 0° 정보량 상대 차이를 검사한다. 원본이 다른 버전이면 계산이 중단된다. 위 명령의 결과를 미리 계산한 `results` 폴더와 비교한다. 다른 시스템에서는 라이브러리나 반올림에 따라 마지막 자리가 달라질 수 있다.

### 출력 해석

앵커는 고정한다. 로봇을 위에서 보아 반시계방향이 양의 태그 추가 장착각이다. `tag_deg`는 0° 이상 360° 미만, `signed_tag_deg`는 −180° 이상 180° 미만으로 같은 회전을 표시한다. 원래 로봇 자세를 유지하며 태그 안테나 방향만 ψ+γ로 둔다. 서명된 q를 먼저 보간하고 q²/R을 계산한다. R은 기존 C6의 대각 분산이다. 출력 J는 별도 표시가 없으면 관측당 rad⁻²다.

| 파일 | 열과 뜻 |
|---|---|
| baseline_check.csv | 원래 직접파, 격자 보간 직접파, 기존 보정 모델 M4의 평균 비교. q_rmse는 q의 보간 차이 |
| ideal_design.csv | 경로별 동일 표본 가중치, 기준각 0의 4차 원형 모멘트와 이상적인 평균 최대 각도. ideal_best_mean은 정규화된 값 |
| all_angles.csv | 144각 × 3경로. mean_J, p05_J, median_J, 선형 보간 linear_mean_J 및 J가 1 미만인 비율. ideal_mean은 sin²(2(ψ+γ)) 평균이며 ideal_lt_0p1_pct는 그 값이 0.1 미만인 표본 비율 |
| candidates.csv | 0°, ±20°, ±22.5°, ±25°, ±45°의 27행 |
| criteria.csv | 경로 균등 평균과 표본 통합 평균, 최저 경로 평균, 최저 P05, 최저 구간 평균. robust 열은 명목각 주변 ±2.5° 또는 ±5° 이산 후보의 최저 점수 |
| rolling_windows.csv | 30·60·90초 이동 구간별 최저 평균 정보량, 첫 최약 구간 시작 시각, 전체 구간 수와 30표본 미만 구간 수 |

- `free_tag_offset_mean_J`는 전체 경로에 걸쳐 장착 영점 하나를 사전정보 없이 함께 추정했다고 가정한 국소 정보량을 관측 수로 나눈 값이다. 다른 상태는 고정한다.
- `min_60s_mean_J`는 주행 시각 0에서 시작하는 비중첩 구간이다. 마지막 부분 구간도 포함한다. `worst_rolling_60s_mean_J`는 온전한 길이의 이동 구간으로 1초마다 시작한다. 양쪽 모두 유효 표본 30개 이상을 적용한다. 이동 구간은 독립 반복이 아니다.
- 8,474개 자세는 종전 장착에서 편파가 유효했던 데이터다. 후보 각도에서의 누락·편향·과신은 추정하지 않았다. 예측 정보량은 변경 장착의 실측 정확도나 신뢰성으로 환산할 수 없다.

## 3. 신규 실험 기록과 전 구역 판정

`templates`를 별도 폴더 `trial`로 복사하고 채운다. 코드가 직접 읽는 파일은 아래 다섯 개다. 모든 ID는 문자열로 읽으며 한 행 안의 여러 앵커 ID는 공백 또는 수직선으로 구분한다. 실측과 RT, 서로 다른 요구조건은 별도 폴더로 분리한다.

| 입력 | 작성 규칙 |
|---|---|
| domain.csv | 필수 cell × heading마다 한 행. heading은 필요시 방향과 진입 이력을 함께 구별하는 코드로 지정한다. area_m2는 같은 셀의 모든 행에 동일한 실제 면적을 기록한다. |
| layouts.csv | 한 배치마다 고유 layout ID. n_installed는 총 설치 수, k_active는 동시에 쓰도록 허용한 앵커 수다. 방법·장면·위치 조합을 바꾸면 새 ID를 준다. |
| roster.csv | 실험 전에 필수 배치 × 셀 × 방향 × 독립 방문 block의 모든 행과 평가 표본 수를 확정한다. 배치 간 짝을 맞춘다. 초기값을 여러 개 시험하면 블록 내 모든 초기값·시점의 합계가 expected_samples다. |
| outcomes.csv | 계획된 키마다 한 행이다. actual_samples는 실제 평가한 표본 수, all_valid는 모두 유효하면 1, 하나라도 무효면 0이다. 모든 시점·초기값에 걸친 위치 거리, 감싼 방향 절대오차, 출력 나이, 선택적 작업점 거리의 최댓값을 양수 또는 0으로 기록한다. |
| thresholds.json | 위치·방향·지연·작업점 한계, 목표 확률과 유의수준을 결정한다. 예시 숫자를 실제 임무 기준으로 바꾸고 example_only를 false로 수정한다. 작업점 기준을 쓰지 않으면 max_task_m은 null이다. |

```sh
python -B certify_area.py --input trial --out audit
```

- `strata_audit.csv`는 셀·방향·배치별 성공 횟수, 계획 수, 비율, 단측 하한과 통과 여부다. `cells_audit.csv`는 셀별 모든 방향의 동시 통과 여부다. `layouts_audit.csv`는 면적 가중 통과 비율과 전 구역 통과 여부다.
- 결과 행이 빠지거나 표본 수가 부족하면 해당 방문은 실패다. 계획 자체가 없는 필수 셀·방향은 미입증으로 면적에 남는다. 시간 키의 실제 정합성과 중복은 outcomes 작성 전 원시 로그에서 확인해야 한다. 방문당 최대 오차만으로 누락 여부를 추론할 수 없다.
- 보수적으로 모든 배치 × 필수 셀·방향 수를 K라 두고 각 항목에 α/K를 적용한다. 성공률 p와 신뢰수준 1−α를 구분한다. 실패가 전혀 없을 때도 필요한 독립 방문 수는 항목당 ceil(log(α/K)/log(p)) 이상이다. p가 1이면 유한 표본에서 입증할 수 없다. 같은 주행의 프레임이나 난수 초기값은 방문 수를 늘리지 않는다.
- 이 코드는 지정한 배치의 합격 여부를 검사한다. 설치 후보를 자동으로 최적화하거나 연속 공간의 모든 점에 대한 보장을 제공하지 않는다. 위치 전용 T3/T4는 별도의 위치 전용 평가표로 처리한다. 헤딩을 0으로 대입하면 안 된다.

나머지 양식 중 runs.csv는 세팅과 실측 블록, epochs.csv는 시간 동기화된 관측과 추정, rt.csv는 전파 해석 조건, costs.csv는 같은 기간·화폐의 총비용 계산용이다. 판정 코드는 이 네 양식을 임의로 집계하지 않는다. 보정 시간, 설치 수와 현장 단가의 계산은 가이드 14쪽을 따른다.
