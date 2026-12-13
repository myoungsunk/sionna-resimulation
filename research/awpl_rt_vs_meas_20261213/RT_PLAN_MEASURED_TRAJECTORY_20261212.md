# RT 시뮬레이션 계획서: 실측 궤적 pose 일치 RT (2026-12-12)

상태: 실행 전. RT 담당에게 보내는 요청서다. RT 쪽이 할 일은 2–4절, 분석 쪽이 할 일은 5절, 실행 전에 정해야 할 것은 6절에 있다.

## 1. 목적

지금의 RT 패키지(`F6_RF_PACKAGE_20261210`)는 계획 궤적으로 만들었고 실측 주행과 다르다.

| 항목 | 기존 RT | 실측 |
|---|---|---|
| 주행 시간 | B 1,780 s, C2 2,626 s | B 714 s, C2 416 s (궤적 시작 기준) |
| A 경로 | station마다 정지 yaw sweep 포함 | 회전 없는 직선 |
| pose | 계획 좌표 | 실제 주행 좌표 (\|y\| 0.3–0.6 m, 흔들림 포함) |

교차 실행(12-11) 결과, RT와 실측의 격차는 필터가 아니라 관측 데이터에서 왔다. C2는 RT 데이터가 어느 코드로도 1.5–1.6°, 실측 데이터가 어느 코드로도 3.35–3.45°다. 그런데 두 데이터의 궤적과 길이가 달라서 "같은 pose에서 RT가 실측 s를 얼마나 예측하는가"는 아직 답하지 못했다.

이 RT로 답할 질문:

- Q1. 실측과 같은 pose에서 RT의 s는 실측 s와 얼마나 일치하는가. 특히 실측의 pose 고정 잔차(rms 약 0.2)를 RT가 설명하는가.
- Q2. 실측과 같은 궤적, 같은 시간, 같은 실제 DR 입력에서 RT 관측으로 돌린 EKF의 정확도는 얼마인가. 이것이 "이 궤적에서 RT가 예측하는 성능"이다.
- Q3. 실측 pose 불확실도(cm, 1–2° 수준)가 RT의 s를 얼마나 흔드는가.

## 2. RT 설정: 기존 패키지와 동일 (변경 금지)

기존 sweep RT를 station 모델로 계속 쓰기 위해 장면과 solver를 바꾸지 않는다.

- 장면, 재질, anchor 위치·편파, tag 안테나 패턴: `F6_RF_PACKAGE_20261210`을 만든 것과 동일.
- solver (`M7_RT_CONFIG.json`): max_depth 3, samples_per_src 100000, LoS·정반사·굴절 켬, 회절·난반사 끔, synthetic_array true, seed 20260924.
- 주파수 257 bin(`frequencies_hz.npy`), 포트 순서 RX A·B / TX0·TX1, 편파 +45°·−45°.
- tag 높이 z = 0.232 m.
- 회귀 확인: 기존 C2 패키지의 pose 20개를 다시 계산해 `H_full`이 기존 값과 일치하는지 본다. 일치하지 않으면 중단하고 보고한다.

## 3. 입력: 실측 pose 목록

주행마다 txn 하나당 pose 하나다. 분석 쪽이 아래 형식의 파일을 넘긴다(6절 항목 1).

`pose_per_txn_<run>.csv`

| 열 | 뜻 |
|---|---|
| run, txn | 주행 이름, txn 번호 |
| t_mono_s | txn 시작 시각 (mono) |
| x_map_m, y_map_m | 참값 위치, map 좌표 (x는 뒤쪽 끝 벽 기준, y는 복도 중앙선 기준) |
| yaw_deg | 참값 heading |
| z_m | 0.232 |
| pair_leg, s_meas, range_meas_m | 실측값 (대조용으로 그대로 실어 보냄) |

- 좌표: 주행 좌표에서 x_map = x + 2.0477, y_map = y + 0.0057. 기존 sweep RT가 쓴 실측 정차 좌표와 같은 좌표계다.
- 범위: P01 출발부터 주행 끝까지 전부. 궤적 시작(R2) 이후만 쓸지는 분석에서 자른다.
- 참값: 기준 지도에 대한 scan-to-map ICP. 참값 delta 설정은 전 주행 동일(early).

대상 주행과 pose 수(txn 수 기준, 약 11,400개):

| 우선순위 | 주행 | pose 수 |
|---|---|---|
| 1 | B (R13 b_loop3), C2 (R13 c2_zigzag3) | 2,700 / 1,407 |
| 2 | S1_R18, C2S_R20, B_SEAM055_R20, A1_R19B, A2_R20 | 1,516 / 967 / 1,890 / 954 / 957 |
| 3 | A2_R19B, S2_R18 (진단용) | 533 / 444 |
| 4 | b_loop1 2개, a2y05, c2_narrow 2개, c2_steep 3개 | 참값이 준비되면 추가 |

계산량이 문제면 우선순위 1부터 실행하고, 그래도 많으면 txn을 2개에 하나로 줄인다(0.6 s 간격). 줄였으면 그 사실을 manifest에 적는다.

## 4. 실행 항목과 출력

### E1. pose 일치 RT (필수)

3절의 pose 전부에 대해 `H_full`과 `H_LoS`를 계산한다.

출력은 기존 패키지와 같은 구조로 한다. 폴더 이름은 `F6_RF_PACKAGE_MEASTRAJ_<날짜>`.

- 주행별 폴더: `POSES.csv`, `RF_MEASUREMENTS.csv`, `H_full.npy`, `H_LoS.npy`, `CIR_full.npy`, `CIR_LoS.npy` (축 순서 기존과 동일).
- `RF_MEASUREMENTS.csv`에는 입력의 run, txn, t_mono_s, pair_leg, s_meas, range_meas_m을 그대로 넣고 `time_s` = t_mono_s − 첫 txn 시각, `sequence_index` = txn 순서로 둔다. 기존 분석 코드가 그대로 읽을 수 있게 하기 위해서다.
- 공통: `frequencies_hz.npy`, `delay_s.npy`, `INDEX.csv`, `MANIFEST.json`, `SHA256SUMS`, `SOURCE_MANIFESTS/`.

first-path 판독(s, range)은 RT 쪽에서 하지 않는다. 분석 쪽이 기존 규칙(Hanning 창, 4배 zero-pad, 최대의 30 % 문턱)으로 계산한다.

### E2. pose 섭동 (필수, 소규모)

B와 C2에서 60개씩 pose를 고른다(near·mid·far 구간 20개씩, 분석 쪽이 목록 제공). 각 pose에 대해 아래 섭동을 하나씩 적용해 RT를 다시 계산한다.

- 위치: x ±1 cm, ±2 cm / y ±1 cm, ±2 cm (8개)
- heading: ±1°, ±2° (4개)

pose당 12개, 총 1,440개다. 출력 형식은 E1과 같고 `base_txn`, `perturbation` 열을 추가한다.

### E3. off-center sweep (선택)

실측 주행은 y = ±0.3–0.6 m에서 달리는데 station 모델은 중앙선에서만 만들었다. y = ±0.3 m, ±0.45 m 네 줄에서 기존 sweep과 같은 x 위치 26곳, yaw 10° 간격으로 RT sweep을 만든다(약 3,700 pose). 계산 여유가 있을 때만 한다.

## 5. 분석 계획 (RT 결과를 받은 뒤, 분석 쪽)

판정 기준을 결과를 보기 전에 고정한다.

- **Q1 (pose별 일치).** 같은 txn에서 실측 잔차 e_meas = s_meas − h(station 모델)와 RT 잔차 e_RT = s_RT − h_RT(RT station 모델)를 구해 상관과 rms를 구간별로 본다.
  - 상관 0.5 이상: RT가 잔차 구조를 설명한다. RT를 잔차 모델링에 쓸 수 있다.
  - 상관 0.3 미만: RT는 이 잔차를 설명하지 못한다. 논문에서 RT는 메커니즘 확인용으로만 쓴다.
  - 사전 근거: sweep station에서 두 잔차의 상관은 near +0.02, mid +0.21, far +0.12였다. 낮게 나올 가능성이 높다.
- **Q2 (같은 궤적에서의 RT 예측 성능).** 실측 코드(v5, 설정 고정, κ_s 7.31)에 실제 odom·gyro 입력을 그대로 넣고 관측만 RT 값(+ 실측 수준 packet 잡음: s 0.091)으로 바꿔 돌린다. station 모델은 기존 RT sweep에서 만든 것을 쓴다. 주행별로 실측 H2와 RT H2를 나란히 적는다.
- **Q3 (pose 민감도).** E2에서 섭동에 따른 s 변화의 rms를 구간별로 구한다. 실측 pose 불확실도(위치 수 cm, yaw 0.5–2°)에서 예상되는 s 변화가 실측 잔차 0.2의 어느 정도인지 본다. 크면 pose별 대조(Q1)의 낮은 상관은 참값 정밀도 탓일 수 있고, 작으면 RT에 없는 물리(로봇 본체, 바닥·재질)가 원인이다.
- **공간 통계.** pose별 일치가 낮더라도 잔차의 크기, 이동 거리·heading에 대한 상관 길이, heading 고조파(특히 near 구간의 6ψ 성분)를 실측과 RT에서 비교한다.

## 6. 실행 전에 정할 것

1. **pose 파일 내보내기.** 참값(map-ICP)과 txn 표는 측정 쪽 작업 폴더에 있다. 9개 주행의 `pose_per_txn_<run>.csv`를 P01부터 전 구간으로 내보내 RT 쪽에 넘긴다. E2용 pose 목록도 같이 만든다.
2. **tag 안테나 위치 offset.** 참값은 로봇 기준점의 자세다. tag 안테나가 회전 중심에서 떨어져 있으면 그 offset(전후, 좌우)을 yaw로 회전해 더해야 한다. 파장이 약 4.6 cm라 수 cm offset도 결과에 영향을 준다. 기존 sweep RT가 어떤 값을 썼는지 확인하고 같은 값을 쓴다.
3. **anchor 좌표.** 기존 RT 장면은 anchor를 (5.3564, 0.0, 1.8)에 두었고 실측 분석은 (5.3586, 0.0156)을 쓴다. 차이는 2 mm와 16 mm다. 장면은 바꾸지 않고(2절) 이 차이를 manifest에 기록한다.
4. **계산량.** E1 전체가 약 11,400 pose로 기존 패키지(고유 pose 약 6,000)의 두 배다. 우선순위와 간격 축소 여부를 RT 쪽 여건에 맞춰 정한다.
5. **E3 실행 여부.**

## 7. 이 계획이 하지 않는 것

- 장면이나 solver를 바꾸는 실험(회절·난반사 켜기, 반사 차수 증가, 로봇 본체 추가)은 넣지 않는다. Q1과 Q3 결과로 RT에 무엇이 빠졌는지 좁힌 뒤 따로 계획한다.
- 기존 패키지의 계획 궤적 RT는 다시 계산하지 않는다(회귀 확인 20 pose 제외).

## 근거 자료

- 교차 실행 결과와 스크립트: `x1_rt_in_meas_code.py`, `x2_meas_in_rt_code.py` (2026-12-11, 작업 공간).
- 실측 EKF와 시작 시각: 브랜치 `analysis/awpl-meas-ekf-bc2-20261211` commit `fd350ad`, `short_routes/route_start_times.csv`.
- 기존 RT 패키지: `D:\SLAM_bot\artifacts\F6_RF_PACKAGE_20261210` (`MANIFEST.json`, `SOURCE_MANIFESTS/*/M7_RT_CONFIG.json`).
