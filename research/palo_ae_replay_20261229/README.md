# PALO | A–E 주행 대조 실험

2026-12-29. 동일 복도에서 확보한 기존 8개 주행의 사후 분석이다. 원고 C6의 초기 구간 및 보정 설정과 12월 28일 1초 채점 설정을 혼용하지 않는다.

## 실행

Python 3.13.15에서 확인했다. 이 디렉터리에서 실행한다. 모든 입력과 원본 모듈을 포함한다. 재현 중 네트워크 연결이나 Git 저장소가 필요하지 않다. 계산 자원을 줄일 때는 환경 변수 AE_WORKERS를 1 또는 2로 설정한다. baseline.py는 최대 4개 프로세스를 사용한다. 결과는 results 안에 다시 기록된다.

```sh
python -m pip install -r requirements.txt
python setup_ae.py
python baseline.py
python run_ae.py
python summarize.py
python mechanism.py
python figures.py
python verify_results.py
```

배포 파일의 SHA256SUMS와 별도로 setup_ae.py는 원본 입력 28개를 provenance.csv의 SHA-256으로 검사한다. 운영체제와 수치 라이브러리 버전에 따라 부동소수점 끝자리나 PDF 메타데이터가 달라질 수 있다.

## 원본과 재실행 방법

- provenance.csv에 파일별 GitHub 주소, Git blob 식별자, SHA-256이 있다. 기존 로컬 분석 키트의 사본을 GitHub 객체 또는 원본 저장소의 SHA256SUMS에 대조했다. 원본 코드는 source 안에 있다. sim_grid_los.csv.gz는 models 모듈을 불러올 때 필요한 의존 파일이다. A~E는 실측자료만 사용한다.
- 원본 worlds.py는 사용하지 않는 시뮬레이션 결과까지 불러온다. 여기에 포함한 worlds.py는 원본과 같은 Data, calibrate, fit_s, fit_r로 실측 분기만 구성한다. setup_ae.py가 C6 폴더 위치를 지정한다. GitHub kernj.py와 score1s.py는 변경하지 않았다. 측정값은 원시 CIR에서 새로 가공한 값이 아니라 저장소의 U, X, Tr 입력이다.
- 입력 U는 시각, 전진 거리 증분, 각속도다. X는 시각, 정규화 첫 경로 전력차, 거리다. Tr은 시각, x, y, 연속화한 기준 헤딩이다. other_drives.load(name,'data')가 시작과 종료를 결정한다. Loop는 b_loop3_rf.npz를 읽는다. B_box.npz는 기록명 B이며 대조군 B와 구분한다. 데이터에 기록된 win을 쓰는 과거 제출본과 다르다.
- baseline.py는 GitHub score1s.score의 원래 네 대조군을 실행한다. 기존 네 번째 대조군은 재현 확인에만 쓰였다. 요약표의 18개 열 × 8개 기록을 유효숫자 6자리로 비교한다. 반올림 영향이 큰 별도 내부 일치도 check_hist는 1e-9 미만으로 검사한다.
- run_ae.py는 같은 EKF를 관측 모델마다 별도로 호출한다. kernj.run이 첫 옵션의 계수표를 공유하기 때문이다. 동일 시드로 구한 A, B, E의 헤딩·위치 오차를 기존 다중 실행 결과와 비교한다. 주 분석에서 거리와 편파 모델의 분산표, 배율, 게이트, 초기화, 전파, 채점 방식은 공통이다. 같은 분산표를 각 필터의 추정 위치에서 평가하므로 사용 시점의 수치가 달라질 수 있다.
- 초기화는 각 기록의 시작 기준 자세에 축별 위치 0.1 m와 헤딩 3도의 표준편차를 갖는 가우스 오차를 더한다. 시드 10~29를 공유한다. 초기화 20개는 독립 주행 20회를 의미하지 않는다. 지도 정합 기준은 독립 절대 기준이 아니다.

## 주 분석과 보조 분석

A는 DR, B는 DR+거리다. C, D, E는 B에 동일한 전력차 측정을 추가한다. C는 보정 스윕별 평균을 구한 뒤 반복 방문을 동일 가중한 위치별 평균을 선형 보간한다. D는 22위치의 3계수를 동일 가중 평균한 공통 각도 응답이다. D의 예측 평균은 위치와 무관하고 공통 잡음표의 평가에는 추정 위치가 쓰인다. E는 3계수를 각 위치에 맞춰 보간한다. 경계 밖은 끝값으로 고정한다.

보조 대조군은 사후 민감도 확인용이다. C0는 E에서 각도 항 두 개를 0으로 둔다. Dpool은 정지 895자세 전체에 공통 3계수를 최소제곱 적합한다. Cv와 Dv는 C와 D의 편파 분산만 원본 calib.calibrate와 동일한 지점 단위 제외 방식으로 다시 추정한다. 원본과 같이 잔차 추정에서는 보정에 남은 지점의 반복 방문을 개별 매듭으로 취급하고 최종 모델에서는 지점 안에서 평균한다. 배율은 고정한다. Dflat은 D에 원본 세 분산값의 산술평균을 공통 적용한다. Dplus는 오프셋만 위치에 따라 바꾸고 각도 계수는 공통이다. EglobalOffset은 반대로 각도 계수 두 개만 위치별로 바꾼다.

## 주요 파일

- results/primary_seeds.csv와 all_seeds.csv에 초기값과 1초 시점 및 RF 수신 시점별 RMSE 요약이 있다. 전자는 주 분석 800건, 후자는 보조 분석을 포함해 1,920건이다. heading_deg는 도, xy_cm은 평면 오차의 cm다. rej_s와 rej_r는 유효 관측 중 게이트 탈락 비율이다.
- by_arm.csv는 기록별 20개 초기값의 중앙값을 구하고 8기록에 동일 가중한 값이다. drive_heading_deg.csv, drive_xy_cm.csv는 기록별 중앙값이다. 대조군별 RMSE 순위와 쌍별 개선 부호는 중앙값 계산 순서에 따라 다를 수 있다.
- paired_seeds.csv와 paired_drives.csv는 동일 초기값의 전후 차이와 기록별 중앙값이다. B-E가 양수이면 E가 유리하다. contrasts.csv의 reduction_pct는 평균 RMSE의 비로 계산한다. groups_positive는 기록별 쌍차 중앙값이 양수인 수다. routes6은 Loop/B, Zigzag/c2orig를 각 그룹에서 먼저 평균한다. routes5_no_Loop은 이 중 Loop/B를 제외한다. 나머지 다섯 그룹 역시 하나의 복도에서 측정했다.
- settings.csv와 observation_models.csv는 모형 및 보정 설정이다. baseline.csv, baseline_absolute_error.csv와 kernel_checks.csv에서 재현 오차를 확인한다. base_*.npz는 주 비교에 사용하는 재현 점검용 중간 파일이다.
- mechanism.py는 평가에만 기준 궤적을 이용해 RF 수신 시각의 전력차 예측 오차를 계산한다. rf_prediction.csv에서 RMSE는 무차원이다. E의 편파 갱신 직전 수치만 읽는 코드를 삽입해 두 보정항을 분리하고 원래 1초 RMSE와 일치하는지 검사한다. correction_by_seed.csv, correction_by_drive.csv에서 direct는 헤딩 편미분 항, via_position은 위치와 헤딩 간 공분산을 통한 항이다. 두 항의 부호는 반대일 수 있다. 순간 보정량의 크기는 최종 RMSE 개선의 기여율이 아니다.
- paired_gain.pdf와 power_prediction.pdf는 논문 편집에 쓸 수 있는 벡터 그림이다. 첫 그림은 시드별 RMSE 차이의 기록 내 중앙값이다. 두 번째는 기준 자세를 대입한 전력차의 예측 오차다.

