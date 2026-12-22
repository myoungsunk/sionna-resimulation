# Tag 시계 맞춤 잔차의 영향 확인 (2026-12-22)

검토 의견 2.3번. PC 기록만 사용, 원본은 읽기만 했다.

- 잔차의 출처: 각 주행 `rf_stream/route_001/clock_fit.json`의 `residual_abs_max_ns` (Loop 19.27 ms, Zigzag 13.61 ms). 판정 기준 2 ms와 5 ms는 같은 파일의 `acceptance`에 있고 둘 다 False다.
- 맞춤 방식은 `stream_send_envelope`. RF 연속 탐침 중에는 Tag 직렬 응답 왕복이 약 75 ms(조용할 때 약 7 ms)라 동기 표본 하나의 불확도가 커진다(`timesync.jsonl`).
- Loop는 주행 앞뒤의 조용한 동기 묶음만으로 구한 기울기(10.40 ppm)와 맞춤 기울기(11.47 ppm)의 차가 1.07 ppm이고, 1,499 s 구간 끝에서 1.6 ms에 해당한다. RESULT 도착 시각으로 구한 기울기와는 −1.78 ppm(2.7 ms) 차이다.
- Zigzag는 주행이 중간에 끝나 뒤쪽 조용한 묶음이 없고 RESULT 도착 검사도 비어 있어(results 0) 이 교차 확인을 할 수 없다.
- `shift.py`: 논문 필터 입력의 RF 관측 시각 전체를 ±최대 잔차만큼 옮겨 다시 돌렸다. 결과는 `result_plus.csv`, `result_minus.csv`.

| 경로 | 방법 | 논문 | +이동 | −이동 |
|---|---|--:|--:|--:|
| Loop (±19.27 ms) | DR + range | 40.35° | 40.34° | 39.91° |
| Loop | Proposed | 5.36° | 5.37° | 5.20° |
| Zigzag (±13.61 ms) | DR + range | 5.33° | 5.33° | 5.34° |
| Zigzag | Proposed | 2.03° | 2.03° | 2.03° |

한계: 전체를 한 방향으로 민 경우만 봤다(거래마다 다른 오차는 보지 않음). LiDAR 스캔 시각, IMU 시각 자체의 오차는 이 확인에 들어 있지 않다.
