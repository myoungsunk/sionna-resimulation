# 원고에 넣을 수정 문장 4개와 투고 전 빈칸 (2026-12-21 fact-check 기준)

최신 원고 파일이 저장소·project 폴더에 없어(12/14 `3_원고_영문.md`가 마지막) 원래 문장의 줄 위치는 찾지 못했다. 들어갈 자리는 검토가 지적한 위치로 적었다.

## 1. Reference trajectory (Fig. 4 범례, 실험 설정 문단)
Fig. 4 범례: `Loop GT`, `Zigzag GT` → `Loop reference`, `Zigzag reference`.

> Reference poses were obtained by registering each LiDAR scan to a static corridor map built before the drives, using odometry for initialization. For Zigzag, the reference heading was aligned to the map frame by a constant offset estimated over the initial segment of the drive; estimating this offset from the whole record instead changed the heading RMSE of the proposed method by less than 0.05°. For Loop, re-scoring against an alternative registration that excludes a movable curtain from the map changed the heading RMSE by 0.15° (5.36° to 5.51°) and left the ranking of the three methods unchanged.

확인 필요: Loop Table I 기준은 `prepare.py`가 저장소 밖 `ekf_timeseries_Loop.csv`(`yaw_gt_deg`)에서 읽는다. 이것도 지도 정합 결과인지 MSK 확인 필요. 아니면 첫 문장을 Zigzag에만 붙인다.

## 2. Clock synchronization (실험 설정 또는 각주)
> Shifting the reference trajectory by the largest residual of the tag clock fit (19.3 ms for Loop and 13.6 ms for Zigzag) changed the reference heading by at most 0.13° (RMS below 0.05°), which is negligible compared with the reported heading errors.

검토 회신용 보충: Loop의 19.3 ms는 늦게 처리된 burst에서 나온 값이고, 이를 뺀 실제 시계 오차는 0.94 ms다(R30 clock check). Zigzag(R13 C2)는 같은 분석이 없다.

## 3. Loop txn 4022 (본문보다 심사 회신용)
> Large differences between the two port-A probes of a transaction (up to 17 dB in first-path power within 64 ms) occurred without a corresponding change in total received power or CIR power, indicating jumps in first-path detection rather than channel decorrelation. Averaging the repeated port in the linear or logarithmic domain changed s by more than 0.1 in 32 of 4,724 Loop transactions and 6 of 1,215 Zigzag transactions.

## 4. Receiver compression correction (bench 보정 문단)
> Across three absorber-based power sweeps (38 sessions), the receiver compression correction reduced the spread of the median inter-port power difference across transmit-power settings from 3.8–4.1 dB to 0.7–1.3 dB. Of the received-power samples in the evaluated drives, 98.2% (Loop) and 99.5% (Zigzag) fell within the power range covered by these sweeps.

주의: 감소율은 같은 송신 단계 세션을 합친 median 기준이다(세션별로는 64–74%). 범위 최솟값은 bench README가 제외한 in3 P8 세션을 포함한 값이고, 빼면 포함률 94.5%/98.3%. 보정 fit 자체가 P8을 포함하므로 위 문장은 fit 데이터와 일치한다.

## 투고 전 빈칸 (morning brief가 전한 목록, 원 세션 기록은 찾지 못함)
- 첫 각주의 과제명·과제 번호
- 저자 IEEE 회원 등급 (Member / Student Member)
- 참고문헌 [24] DW1000 User Manual 버전 (예: Version 2.18 등, 실제 인용한 판 확인)
- 머리글의 원고 번호 (투고 시스템이 부여)

## 투고 뒤로 미룬 것
- 정지·주행 전력 평균 통일 비교 EKF(A: 둘 다 mW, B: 둘 다 dBm): 심사 대응용.

---
## 2026-12-22 재검토 (MSK 요청: 1–4의 근거 타당성)

| 문장 | 판정 | 이유 |
|---|---|---|
| 1 | 수정 필요 | "aligned to the map frame"은 틀림. `truth.py`는 map-ICP heading에서 δ를 빼 로봇의 온보드 LiDAR 추정 heading에 맞춘다. `mapicp.py`는 LiDAR yaw 장착각(0.0314 rad = 1.80°)을 적용하지 않아 δ 2.54° 중 약 1.8°는 이 장착각으로 보인다(추정). δ를 0–3.5°로 바꾸면 H2 1.85–2.58°, H0 4.32–7.40°로 DR baseline이 크게 움직인다(`lidar_reference/out/claim_A_offset_sweep.csv`). 저장된 추정값을 다시 채점만 했고 초기화는 다시 하지 않은 민감도다 |
| 2 | 유효 | 수치 재현. 태그 시계 잔차에 대한 민감도일 뿐 전체 센서 시간 오차 검증은 아님 |
| 3 | 유효, 표현 완화 | 32+6건 모두 반복 포트 FP 차 5.8–16.9 dB인데 전체 RX 차는 중앙값 0.3 dB, 최대 2.7 dB(`power_averaging/out/large_ds_repeat_spread.csv`). FP index 이동은 Zigzag 6건 중 4건만 >2 sample이라 "detection jump"는 일반화하지 않음 |
| 4 | 수정 필요 | 감소율은 보정 곡선을 맞춘 같은 데이터에서 계산한 값(in-sample). 이를 밝히지 않으면 검증처럼 읽힌다 |

### 수정안
1. > Reference poses were obtained by registering each LiDAR scan to a static corridor map built before the drives, using odometry for initialization. For Zigzag, a constant heading offset (2.5°) between the registered heading and the robot's onboard LiDAR estimate was removed. Varying this offset between 1.8° and 2.5° changed the heading RMSE by at most 0.2° for the proposed method and 0.7° for DR, and the ranking of the three methods was unchanged. For Loop, re-scoring against a registration that excludes a movable curtain from the map changed the heading RMSE of the proposed method from 5.36° to 5.51°.
2. (변경 없음)
3. > Between the two probes of the repeated port within a transaction, first-path power occasionally differed by up to 17 dB while the total received power differed by less than 3 dB. Since the tag moved only a few millimetres in this interval, this is consistent with fluctuations of the first-path estimate rather than a change of the channel. Averaging the repeated port in the linear or logarithmic domain changed s by more than 0.1 in 32 of 4,724 Loop transactions and 6 of 1,215 Zigzag transactions.
4. > On the absorber-based power sweeps used to fit it (three datasets, 38 sessions), the receiver compression correction reduced the spread of the median inter-port power difference across transmit-power settings from 3.8–4.1 dB to 0.7–1.3 dB. Of the received-power samples in the evaluated drives, 98.2% (Loop) and 99.5% (Zigzag) fell within the power range covered by these sweeps.
