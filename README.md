# 앵커 경로 02-CW 첫 teach 주행 원시 데이터 (2026-12-18, R49e 키트)

TurtleBot3 Waffle Pi 주행 기록입니다. 형식은 R30판(`data/r30-rf-raw-20261213`)과 같습니다.
- **RF**: Tag 원시 기록과 Anchor 원시 기록.
- **센서**: rosbag(/odom, /imu, /scan 등), 라이다 맞춤, 오도메트리 라벨.
- **원시 파일**: 주행 폴더(`RUNS/run_02cw1/F6_execute_E1`)를 그대로 옮겼습니다. 단, 아래 "올리지 않은 파일"은 뺐습니다.

## 주행

| 폴더 | 주행 | 결과 | RF 행(Tag) / Anchor RESULT 프레임 | 라벨 행 |
|---|---|---|---|---|
| `r49e_02cw_teach1` | 앵커 경로 02-CW, teach, 고정 0.10 m/s, RF 켬 | **완주** 22/22단계, 재시도 0, 09:57:57–10:04:58Z | 1,067 / 1,076 | 1,067 |

- 출발: 맵 좌표 (2.904, 0, 0°) = P001 기준 앞 0.848 m. 출발 기준 스캔 sha256 `bf5e6f8d0b4987342e5a9a08f115494f718081606b06892e6dd3532f73fb50e6` (`collection/capture/alignment_reference.npz`와 같은 내용).
- 계획 plan_sha256 `b26c36abcbb950d04fc7aaa5a2caca9caf0dcac650ad33e7d701f3f0e03ce88f` (51 phase, 22 step). 계획 파일은 Anchor 주소가 들어 있어 올리지 않았습니다.
- 경로는 출발점으로 돌아오는 고리입니다. 끝 자세는 출발점에서 1 cm 안입니다.
- RF: route id 3980393587, ROUTEEND 정상, clock fit drift 0.90 ppm. 회전 T009에서 바퀴 미끄러짐 감지가 많았지만(0.2 s 창 85회) 회전은 완료됐습니다.

## 폴더 구성

- `r49e_02cw_teach1/collection/rosbag/rosbag_0.db3`, `metadata.yaml`: ROS 2 bag.
- `r49e_02cw_teach1/collection/capture/`
  - `rf_odom.jsonl`, `lidar_estimate.jsonl`, `lidar_corrections.jsonl`, `rf_location_labels.json`, `alignment_reference.npz`, `scans/*.npz`, `keyframes/*.npz`
  - `rf_stream/route_001/{uwb_times.csv, clock_fit.json, timesync.jsonl, health.jsonl, segments.tsv, exit.json}`
  - `rf_stream/route_001/route_3980393587/point_0001/attempt_01/{tag_raw.rfb5, point.json, logical_pairs.json}`: Tag 원시 기록과 짝 결과.
- `observations.jsonl`, `events.jsonl`, `status_samples.json` 등: 주행 중 기록.
- `labpc/anchor_route_3980393587.bin`: Anchor 원시 기록(Lab PC 직렬, RFB5 틀).
  - 이번에는 Lab PC 중계가 12-14부터 한 파일에 이어 쓰고 있어서, 그 파일(`serial_20261214T161805Z.bin`)에서 이 route의 첫 프레임(R03_ROUTE_READY)부터 마지막 프레임(R03_ROUTE_END)까지의 바이트를 그대로 잘라냈습니다. 사이에 든 프레임(RESPONSE_STATE, RESULT, HEARTBEAT 등)도 그대로입니다.
  - 자른 위치: 원본 사본(sha256 e1e9ee36…, 414,596,704 B)의 바이트 408,048,478 ~ 414,164,997. 키트 `vendor/mode6_host/rf_stream.FrameDecoder`로 다시 읽으면 5,601 프레임, CRC·헤더·JSON 오류 0, RESULT 1,076개.

## 올리지 않은 파일

공개 저장소이므로 다음이 든 파일은 통째로 뺐습니다(원본 tar에는 그대로 있음). 목록과 sha256은 `WITHHELD.txt`에 있습니다(R30판과 같은 19종).
- Anchor 사설망 주소
- 기기 계정·호스트명
- 원격망 정보

이 때문에 런 요약(`RESULT.json`)과 Pi 부하 기록(`runtime_diagnostics.jsonl`)은 이 저장소에 없습니다. 주행 결과는 위 표와 `events.jsonl`로 볼 수 있습니다.

## 출처와 무결성

- `SOURCE_MAP.tsv`: 파일마다 sha256, 크기, 원본 이름과 그 안의 경로.
- `SHA256SUMS`: 이 폴더 전체.
- 원본: `run_02cw1_full.tar.gz` sha256 `3df62826e3fb0b51d8973caf821444ff207ee98f86eb0825951ca4612f92ccde`, Anchor 구간 `anchor_route_3980393587.bin` sha256 `b49ccffc9baeb23ded90d5b5e301dbfdbe6af4fe1f1b3db2a1a3c96664cdd0ff`.
