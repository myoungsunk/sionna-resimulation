# Stage 4 사전 선별 도구

Python 3.9 이상, 표준 라이브러리만 쓴다. 빈 config.json과 blocks.csv를 복사해 한 운용군·한 고정 각도·한 모델당 한 번씩 실행한다. 기본 임계값은 없다. 기존 출력 파일은 덮어쓰지 않는다.

```bash
python -B smoke_test.py
python -B paired_blocks.py --input blocks.csv --config config.json --out results.csv
```

## 입력과 잠금

- design_id에는 영문자부터 시작하는 실험 ID를 넣는다. block_ids는 동일 형식의 예정 블록 ID 문자열 배열이다. 숫자, 마침표, 밑줄, 붙임표는 두 번째 문자부터 쓸 수 있다. 누락·중복·미등록 ID를 거부한다. min_blocks는 검정력 분석에서 정한 최소 블록 수다. 하드웨어 반복, 장면, 시간대 등 독립성의 근거는 별도로 기록한다. 한 주행의 초기값 seed나 프레임을 블록으로 쓰면 안 된다.
- 한 행은 독립 블록이다. n_expected와 네 n_scored는 계획한 공통 평가 시점 수를 나타낸다. 같은 블록에서 다섯 값이 모두 같아야 한다. 시각 ID와 결측 원인은 앞단에서 대조하고 보존한다. 동일한 개수만으로 같은 시각임을 검증할 수 없다. 누락·지연·중단을 실패와 손실에 넣는 사전 규칙을 denominator_policy에 명시한다.
- L_h10, L_h1g는 각각 0°와 후보각의 거리 융합 손실이다. L_h2, L_h3는 각 장착의 편파까지 포함한 손실이다. loss_definition을 명시하고 loss_unit은 헤딩 RMSE의 경우 deg, 작업점 P95는 m로 정한다. min_gain과 min_dpol은 그 단위의 최소 효과다.
- p95_h2_m과 p95_h3_m은 양수인 위치 오차 P95다. out2와 fail은 각각 헤딩 ±2σ 이탈률과 실패율을 0~1로 입력한다. 블록 실패 여부 0/1도 가능하다. failure_definition에 단위와 분모를 명시한다. outage는 최장 연속 실패 시간(초)이다. 모든 보조 열은 H2와 H3 각각 입력한다.
- pos_ni_pct는 상대 증가 허용률(%)이다. fail_ni_pp, out2_ni_pp는 증가 허용폭, fail_improve_pp는 요구 감소폭이며 단위는 %p다. outage_ni_s는 평균 증가 허용치, outage_cap_s는 개별 블록 H3의 절대 상한이다.
- alpha는 전체 오류 확률, seed는 복원추출 난수 정수, draws는 반복 횟수다. 각 꼬리의 기대 표본 수가 20 이상이어야 한다. 이는 계산 해상도 조건이며 독립 블록 수 부족을 해소하지 못한다.

## 판독

동일 블록을 짝지어 균등 가중한다. gain은 L_h2−L_h3, dpol은 (L_h1g−L_h3)−(L_h10−L_h2)다. dpol의 하한이 min_dpol을 초과하는지 별도 표시한다. 위치는 ln(P95_h3/P95_h2)의 평균을 쓴다. exp(평균)은 기하평균 비다. 나머지는 H3−H2 차이다. 공통 복원추출로 여섯 평균에 대해 꼬리당 alpha/12인 Bonferroni 백분위 근사구간을 계산한다. 변동이 없거나 구간이 붕괴하면 구간을 비우고 해당 효과는 미입증으로 둔다.

- GAIN_WITH_GUARDS는 gain 하한이 min_gain을 넘고 네 보조 지표의 상한이 각각 허용폭보다 작으며 절대 상한을 지킨 경우다.
- JOINT는 여기에 실패율 차이의 상한이 −fail_improve_pp보다 작다는 조건을 추가한다.
- LOSS_OR_CAP_BREACH는 gain 상한이 −min_gain 미만이거나 보조 악화 하한이 한계를 넘거나 H3 최장 실패 시간이 절대 한계를 초과한 경우다.
- UNRESOLVED는 기타 모든 경우다. dpol_gain은 분리해서 읽는다.

소표본·희귀 사건·의존 블록에서는 구간이 부정확할 수 있다. 여러 설정을 동시에 선별할 때는 별도 다중비교 조정이나 새로운 검증군이 필요하다. 실내 운용, 공간 인증, 경제성 판정에 직접 사용할 수 없다. smoke_test.py의 합성 수치는 프로그램 검사 전용이다.
