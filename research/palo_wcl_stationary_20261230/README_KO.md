# WCL 정지 회전 검증 재현 자료

2026-12-30 · Power-Only Heading Observation via Polarization for Single-Anchor UWB Localization

기존 [A1/A2 검증 패키지](https://github.com/myoungsunk/sionna-resimulation/tree/21cfbf706b70c346c1a6f54e6f48aa4cb3f9f762/research/palo_a1a2_validation_20261230)를 기준으로 한 후속 분석이다. 기존 패키지의 측정 전처리와 R5 계수는 고정했다. 이 폴더에는 본문 수치에 필요한 입력과 중간 표, 그림 제작 코드가 있다. 원시 tar, 주행 EKF 재실행, RT 시뮬레이터는 범위 밖이다.

## 재현

이 폴더에서 Python 3.11 이상으로 다음 명령을 실행한다. verify.py는 먼저 INPUT_SHA256에 기록된 입력을 검증한다. 첫 번째 스크립트는 모든 정지 검증과 Table I을 계산하며 두 번째 스크립트는 Fig. 2를 생성한다.

~~~sh
python -m pip install -r requirements.txt
python verify.py
python figure2.py
~~~

주행 잔차의 시간 상관도 재현하려면 이 브랜치에 함께 있는 기존 자료를 인자로 지정한다. ZIP에 담긴 NPZ를 읽고 LiDAR 기준 자세에서 모델 E의 잔차를 계산한다. ZIP 내 프로그램은 실행하지 않는다.

~~~sh
python verify.py --replay-zip ../palo_a1a2_validation_20261230/reference/input/replay.zip
~~~

replay.zip의 SHA-256은 d63b6c77460320453e99de902fc0108e1a14a6bbd82a45db388256719c239d66 이다. 결과의 마지막 자리는 수치 라이브러리에 따라 달라질 수 있다. SHA256SUMS는 게시 시점의 파일 목록이다.

## 출처 추적

| 항목 | 입력 | 중간값 및 결과 |
|---|---|---|
| 중심선 위치 제외 검증 | input/poses.csv, input/stations_22.csv | results/R5_interior_LOSO.csv |
| 중심선 밖 각도 제외 검증 | input/frozen_predictions.csv | results/A1A2_angle_folds.csv |
| 축 회전과 쌍별 변화 | input/pairs.csv, input/frozen_predictions.csv, input/rt_p3.csv | results/pair_errors.csv, results/signed_differences.csv |
| 곡선 이동각과 공간 보정 | input/final_model.json, input/frozen_predictions.csv | results/stations.csv, results/groups.csv |
| 기록별 헤딩 RMSE | input/track_medians.csv | results/Table_I.csv |
| 시간 상관 | 상위 A1/A2 패키지의 reference/input/replay.zip | results/drive_residuals.csv |

input/rt_p3.csv는 기존 동일 반경의 좌우 RT 표로 sec_fp 열의 범위를 읽는다. 직접 경로와 첫 경로를 구별한다. 나머지 입력은 기준 커밋의 동일 파일에서 가져왔다. input/center_check.py의 recal(fp, rx)는 수신기 압축 보정의 원본 정의다. 이 파일 전체의 검산은 기준 패키지에서 실행하며, 현재 표는 보정 완료된 전력차를 사용한다. 원시 데이터 처리 코드는 기준 패키지의 extract.py, analysis.py와 center_check.py에 있다. 각 포트에서 최초 검출 경로의 dBm 값에 총 수신전력 기반 보정량을 더하고, 같은 트랜잭션에서 같은 포트의 dBm 값을 평균한 뒤 mW로 변환한다. 트랜잭션별 정규화 전력차를 자세 안에서 평균했다.

## 1. 0.614와 중심선 기록의 차이

R5에서 각 위치의 방문을 모두 제외한 뒤 이웃 위치의 방문별 평균 또는 3계수를 선형 보간했다. 양 끝점을 뺀 20개 위치, 835자세의 RMSE는 0.6264934918과 0.2468434434다. 소수점 셋째 자리까지 직접 반올림하면 0.626과 0.247이다.

III-A에서는 중심선 밖 35개 정차점의 1,175개 유효 자세를 사용했다. 명목 10도 슬롯의 홀짝을 번갈아 평가 집합으로 두고 같은 정차점의 나머지 슬롯만으로 상수 또는 3계수식을 적합했다. 설계행렬에는 실제 기준각을 넣었다. 자세별 동일 가중 RMSE가 0.6135206556과 0.2474709582다. 목적은 각도에 대한 근사 검증이다. 이 국소 계수들은 공간 보정에 들어가지 않는다.

## 2. 0.603에서 0.240으로

측정량은 Δs = s_A1(ψ+α) − s_A2(ψ)이고 α는 A2에서 A1으로의 방위각 차이다. 각 차선을 차례로 기준으로 삼아 반대 차선을 원형 선형 보간했다. 영각 이동과 α 이동 모두 관측점에 일치하거나 보간 간격이 25도 이내일 때 채택했다. 저장된 모델 예측에도 같은 표본과 같은 보간을 적용했다. 양방향의 부호를 A1−A2로 통일해 726개 대응값을 얻었다. 각 쌍의 MSE를 먼저 구하고 11쌍의 평균에 제곱근을 취했다. 독립 표본 수를 726으로 간주하지 않는다.

변화량 0을 가정한 RMSE는 0.6031548843, 중심선 공통 응답 D로 변화량을 예측한 RMSE는 0.2399425716이다. P011 제외 시 각각 0.513109와 0.239086이다. 이 검사는 두 정차점 각각의 곡선 적합 오차와 다르다. 측정 쌍은 모두 u<0, 최대 반경 차이는 6.51 cm다. 유한 차분으로 국소 미분값을 직접 식별할 수 없다.

## 3. 11.82도에서 5.27도로

한 중심선 밖 정차점 자료 전체에서 공통 응답 h_D(ψ+b)의 오프셋과 진폭은 고정하고 한 개의 이동각 b만 최소제곱으로 적합한다. 180도 주기에 대해 0.25도 격자로 탐색한 뒤 수치적으로 정밀화했다. 이 이동각은 평가 표적이다. 모델이 예측하는 이동각은 0 또는 공통축에서 R5 보간축을 뺀 값이다. 180도 주기로 오차를 접고 35곳을 동일 가중하면 RMS가 11.819736도와 5.265624도다. 개별 헤딩 추정값이나 EKF 오차가 아니다.

정차점별 오프셋과 진폭까지 다시 맞춰 얻은 자유 적합축과 직접 비교하면 12.028949도와 5.382389도이다. results/groups.csv의 free_axis_constant와 free_axis_profile 열로 구분했다. results/stations.csv의 bias_pred_deg와 bias_fit_deg 상관은 0.88857이고 P_uniform과 gain 상관은 0.88707이다. 후자는 두 모델 간 거리와 측정 MSE 개선량의 관계로, 일반적으로 두 값 사이에는 잔차 교차항이 남는다.

## 4. 보정과 주행

D는 22개 정차점의 계수 벡터 평균, Dprime은 같은 오프셋과 진폭에 두 배 축각을 펼쳐 보간한 축, E는 세 계수의 개별 선형 보간이다. 구간 밖 5곳에서는 끝값을 사용했다. 구간 내부 30곳만으로도 0.303 → 0.264 → 0.258 순서가 유지된다. III-C, III-D는 같은 35곳의 상호보완적 평가이다. A1/A2에서 재적합한 국소 검증값은 D, Dprime, E에 반영하지 않았다.

정지 전력차 RMSE는 자세 단위, 이동각 RMSE는 정차점 단위, 변화량 RMSE는 대응쌍 단위다. 정지 자세 내 트랜잭션별 전력차 표준편차 중앙값 0.06959와 자세 평균 예측 RMSE 0.26626은 집계 방식이 다르다. 주행 잔차는 기록별 유효 전력차 시각에 LiDAR 기준 자세를 보간해 E를 빼고 연속 유효 표본의 상관을 구했다. 8건의 중앙 표본 간격은 각각 약 0.30초이고 1시차 상관은 0.769~0.872이다. Table I의 헤딩 열은 기존 동일 조건의 20개 초기값별 기록 중앙값을 8건에 대해 동일 가중했다. B라는 주행 파일명은 Box를 뜻하며 관측 조건 B와 구별한다.
