# PALO · A1/A2 정차 회전 검증과 관측 모델 E

2026년 12월 30일. 기존 R5 중심선 계수만 사용해 새 측정을 평가했다. A1/A2를 이용한 보정은 탐색용 rails에만 반영했다. 원본 tar와 로봇 설정, 기존 원고 및 저장소를 변경하지 않았다.

## 바로 확인할 파일

- PALO-A1A2-validation.pdf에 핵심 비교와 해석이 있다. pair_axes, station_map, two_sweeps는 그림별 벡터 PDF와 PNG다.
- final_model.json과 predict.py를 같은 폴더에 놓는다. Python에서 from predict import observe 후 observe(-1.0, 0.30, 0.3490658504)를 쓰면 s 약 0.723973, H_uvpsi 약 [0.237398, 0, -1.105214]가 나온다. 앞의 두 입력은 앵커 기준 복도 길이 방향과 횡방향의 미터 값이고 세 번째는 복도 좌표계 헤딩의 라디안 값이다. 결과에는 기존 EKF의 전력차 분산 R_s 및 범위 밖 플래그도 있다.
- 상태가 [x, y, ψ, 자이로 바이어스, 거리 바이어스] 순이면 반환 미분에 0 두 개를 붙인다. 전력차 잔차는 측정값에서 예측값을 뺀다. 가중치와 게이트는 과거 주행을 재현하는 값이다. 새 환경에서 최적이라는 검증은 하지 않았다.
- u가 보정점을 지날 때는 오른쪽 기울기, 양 끝과 바깥에서는 기울기 0을 쓴다. 관측식은 출력의 임의 절단이나 방위각 보정을 하지 않는다. R_s는 수평거리에 따라 달라진다. 축은 atan2(b,a)/2로 정의한 전력차의 유효축이다. Stokes 사인 식과의 위상 기준 차이에 유의한다.

## 재현

깨끗한 복사본에서 실행한다. Python 3.13.15로 확인했다. 원본 압축의 해시는 파일을 재생성하기 전에 검사한다. 결과 CSV와 그림은 같은 폴더에 다시 생성한다.

```powershell
python -m pip install -r requirements.txt
python -X utf8 reproduce.py --verify --drives --charts
```

- 기본 실행은 보관된 추출 로그로 정차 분석을 다시 하고 저장된 주행 결과를 확인한다. --drives는 내장 원본 replay.zip과 원래 커널을 풀어 8건 × 20시드 × 5모델을 다시 계산한다. --pdf는 Windows의 맑은 고딕, Arial, Times New Roman도 사용한다.
- --raw는 아래 원본 디렉터리 경로를 LANE_PATH 환경변수에 설정한 경우에만 추가한다. tar 34개와 해시 파일이 필요하다. 원본을 읽어 members.csv와 해시 기반 임시 캐시 private를 작업 폴더에 재생성한다. 원본 tar, Pi 사본 전체나 임시 캐시는 이 패키지에 포함하지 않았다.

```powershell
$env:LANE_PATH='D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127\pi_fafb13c7_06d_E_20261209\E12_lidar_rf_06i\s2_c707_20261210\r7_runs\runs_a1_r30'
python -X utf8 reproduce.py --raw --drives
```

## 입력과 처리

- audit.csv는 tar 단위 원본명, 크기, SHA-256, Pi 파일 목록의 대조 결과다. .tar.sha256 또는 .pisha를 검사했다. a1_after_p001.tar는 별도 Pi 목록이 없다. 해시 대조는 수집 이후의 파일 동일성을 확인한다.
- attempts.csv는 고유 시도 40건, copies.csv는 중복 사본 2건이다. A1 P009 중단 2건과 A1 P012, P020, A2 P010의 중단본을 제외했다. lane_campaign_p009b에는 +8, p013에는 +12로 정차점 번호를 이어 붙였다. 실제 정차 간격은 LiDAR 좌표를 썼다. P001~P024의 전역 번호는 내부 경로와 공간 순서로 재구성한 값이다.
- headings.csv와 transactions.csv.gz는 중단 시도까지 포함한다. tag_raw.rfb5의 프레임 CRC와 프로브별 포트 대응을 확인했다. 유효 트랜잭션은 tag RESULT 성공, 수신 프로브 3개, 전력 값과 포트가 정상인 건이다. C6 보정 후 A=ctrl1, B=ctrl0에 대해 반복 포트 dBm 평균을 선형 전력으로 변환한다. (A-B)/(A+B)를 트랜잭션 단위로 구한 뒤 자세 내 평균한다. center_check.py는 R5 26,090건, 895자세에서 전력차를 복구해 기존 s_PRIMARY와 대조한다. 자세 평균의 최대 차이는 0.00000378 미만이다.
- all_headings.csv에는 완주 35개 시도의 각 36자세가 있다. primary 필터와 각 제외 사유를 구성하는 n, seqs, rf_status, heading_src를 기록했다. final_request와 실제 로그의 request를 대조했다. ψ는 명목각 + 기준각 오차 - 초기 벽 기준 헤딩이다. stations.csv에는 측정 경로와 좌표, 누락각, 적합된 축과 계수 요약, RMSE가 있다.
- 정차점의 첫 LiDAR 스캔 묶음으로 벽을 맞추고 x는 뒤쪽 벽 거리와 12.258 m에서 앞쪽 벽 거리를 뺀 값을 표본 수로 가중했다. 두 값 차이가 10 cm를 넘은 A2 P008은 표본이 많은 뒤쪽 벽만 반영했다. y는 좌우 벽의 평평한 구간을 공통 기울기로 맞춰 얻었다. 두 축 모두 지점 내 고정값으로 두었다. 재설치 오차나 실제 미세 이동은 남을 수 있다.
- input/stations_22.csv는 학습에 쓴 R5 기준점 22개다. 원본 주행 패키지와 보정 파일의 출처 및 해시는 reference/input/origin.json과 reference/input/replay.zip 내부 provenance.csv를 참고한다. 사용한 기준 코드는 https://github.com/myoungsunk/sionna-resimulation/tree/7aaa80999b64d6e5db5e7e36a43e75bce5923a13/research/palo_wcl_theory_20261229 이다.

## 해석 및 재검증 지표

- pairs.csv에서 mode=main은 양 차선의 번호가 같은 11쌍이다. Δφ는 앵커에서 본 방위각 차이를 ±180°로 접었다. Δχ는 축이므로 ±90°로 접었다. β = ΣΔφΔχ / ΣΔφ²는 두 차선 사이의 경험적 기울기다. 이 각도 범위에서 잔차는 다른 주기로 넘어가지 않는다. pair_summary.csv의 95% 구간은 2만 번 정차쌍 재표집 결과다. 공간 상관과 세션 공통 오차를 모두 반영한 모집단 구간이 아니다.
- paired_waveforms.csv는 축을 적합하지 않고 반대쪽 차선 파형을 같은 절대각과 같은 상대각에서 각각 보간한 점검이다. 두 후보 모두 25° 이하 간격으로 보간 가능한 양방향 질의만 썼다. 726개 질의에서 쌍별 MSE를 같은 비중으로 평균해 제곱근을 취하면 0.3195 대 0.6032였다. 8/11쌍에서 같은 절대각 쪽이 유리했다. 축 차이만 보는 11/11과 다른 지표다.
- frozen_predictions.csv와 metrics.csv는 R5 동결 예측이다. D는 세 계수 평균, Dprime은 평균 계수의 오프셋과 진폭을 고정하고 2χ를 연속으로 펼쳐 선형 보간한다. E는 c,a,b를 각각 u로 보간한다. W와 R은 같은 반경에서 R5의 양쪽 계수를 평균하며 R만 방위각에 따라 회전한다. signed_r은 u 대신 sign(u) × 수평거리를 사용한다. RMSE는 자세 동일 가중, station_rmse는 정차점 동일 가중이다.
- resampling.csv는 좌우에서 같은 번호를 묶어 24개 번호를 복원추출한 오차 차이의 기술적 95% 범위다. E와 signed_r의 작은 차이는 이 자료로 결정적이지 않다. geo_checks.csv에는 위치 신뢰도별 민감도가 있다. fit_r2는 지점 안에서 적합하고 같은 자료로 계산했다. heldout_angles.csv는 짝수와 홀수 각도 인덱스를 교대로 제외한다. heldout_positions.csv는 양쪽에서 같은 번호를 모두 빼고 해당 차선 앞뒤로 다른 정차점이 남는 위치만 평가한다.
- rails는 실제 A1/A2의 정차 적합 계수와 E의 차이를 해당 차선 u로 선형 보간한다. v의 부호로 차선을 정하고 가중치는 min(|v|/0.30,1)이다. 차선 양 끝 바깥 0.30 m에 걸쳐 보정량을 0으로 줄인다. 실제 횡좌표를 연속 측정해 완성한 2차원 지도가 아니다. 주행에서는 A1/A2 전체로 학습한 이 탐색 모델과 R5 모델을 비교했다.
- tracking.csv는 800개 EKF 결과, track_medians.csv는 기록별 중앙값이다. arm B는 상대운동과 거리만 사용한다. drive B는 Box다. drive_contrast.csv는 과거 EKF의 유효 처리 구간에 들어간 기준 자세에서 계산한 18,071표본의 관측 오차로, 기준 자세 가용 구간 전체를 사용한 과거 18,078표본 결과와 구분한다. 기준 궤적 부근에서 위치 0.1 m, 헤딩 3°의 표준편차로 초기화했다. 이미 분석했던 주행 자료라 새 환경에서의 독립 성능 검증으로 간주하지 않는다.
- self_check.json에는 계수 재현, 2,000개 좌표의 수치 미분 대조, 재생 결과 점검이 있다. 전역 360° 방향 복원, 모든 채널의 관측 가능성, EKF 실시간 배포는 검증 범위 밖이다.
