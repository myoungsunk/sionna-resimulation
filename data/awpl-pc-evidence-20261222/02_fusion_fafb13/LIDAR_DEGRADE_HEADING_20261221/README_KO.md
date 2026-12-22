# 약화한 LiDAR의 heading 오차와 dual-LP H2 비교 (1단계, 2026-12-21)

- 요청: 사용자(감사 사이드 챗 경유). "원시 LiDAR를 일부러 약하게 만들면 어느 수준에서 LiDAR 단독 heading 오차가 dual-LP 수준(약 5°)을 넘는가"만 확인합니다. 지도 생성 비교(2단계)는 하지 않았습니다.
- PC 오프라인 작업입니다. 로봇, Pi, 랩 PC, 앵커에는 접속하지 않았습니다. 원본은 읽기만 했고 새 파일은 이 폴더에만 있습니다.

## 결론

**12-03 지도에 스캔을 맞추는 방식에서는, 정합이 돌아가는 한 검사한 범위에서 LiDAR heading RMS가 5°를 넘지 않았습니다.** 넘는 것은 정합이 아예 멈춰 odom(IMU)만 남을 때뿐입니다.

- 기존 도구의 고정 문턱을 그대로 두면: Loop는 **빔 1/4**부터(점 51개 < 문턱 60개) 정합이 전부 거부되어 RMS 11.2°입니다. Zigzag는 빔 1/8부터 거부되어 RMS 4.6°입니다(5° 아래, H2의 2.0°보다는 큼).
- 문턱을 빔 수에 맞춰 낮추면: 단일 조건은 모두 5° 아래입니다(가장 큰 값은 Loop 전방 ±60°의 RMS 1.7°, p95 4.1°). 조합 c6(전방 ±60° + 빔 1/16 + 간격 8× + σ 10 cm, 스캔당 점 약 4개)에서만 정합이 멈춰 Loop 11.2°, Zigzag 4.6°가 됩니다.

주의: 이 실험은 **이미 있는 좋은 지도에 맞추는 위치 추정**입니다. 지도를 새로 만드는 SLAM이 아니므로, 지도 왜곡(double wall)에 대해서는 아무것도 말해 주지 않습니다.

## 조건별 표

RMS·중앙값·p95·최대는 |heading 오차|(°)입니다. seed가 있는 조건은 5 seed의 중앙값입니다. "H2보다 큰 시간 비율"은 같은 시각의 H2 |오차|(20 seed 중앙값)보다 LiDAR |오차|가 큰 시간의 비율입니다.
방식 strict = 기존 문턱 그대로, adapted = 최소 점 수를 남긴 빔 비율만큼 낮추고(mapref는 rms 문턱도 √(3 cm² + σ²)로) 돌린 것입니다.

| 주행 | 조건 | 방식 | seed 수 | RMS ° | 중앙값 ° | p95 ° | 최대 ° | H2보다 큰 시간 비율 | 5° 넘는 시간 비율 | 정합 성공 비율 |
|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Loop | dualLP_H2 | - | 1 | 5.51 | 4.85 | 8.79 | 11.3 | - | - | - |
| Loop | base | strict | 1 | 0.00 | 0.00 | 0.00 | 0.1 | 0.0% | 0.0% | 100.0% |
| Loop | beam2 | adapted | 1 | 0.24 | 0.13 | 0.50 | 1.1 | 0.3% | 0.0% | 100.0% |
| Loop | beam2 | strict | 1 | 0.24 | 0.13 | 0.50 | 1.1 | 0.3% | 0.0% | 100.0% |
| Loop | beam4 | adapted | 1 | 0.32 | 0.19 | 0.66 | 1.7 | 0.9% | 0.0% | 100.0% |
| Loop | beam4 | strict | 1 | 11.22 | 9.87 | 20.41 | 21.7 | 74.6% | 69.8% | 0.0% |
| Loop | beam8 | adapted | 1 | 0.49 | 0.27 | 0.98 | 3.9 | 1.1% | 0.0% | 99.8% |
| Loop | beam8 | strict | 1 | 11.22 | 9.87 | 20.41 | 21.7 | 74.6% | 69.8% | 0.0% |
| Loop | beam16 | adapted | 1 | 0.60 | 0.32 | 1.22 | 4.6 | 1.7% | 0.0% | 99.1% |
| Loop | beam16 | strict | 1 | 11.22 | 9.87 | 20.41 | 21.7 | 74.6% | 69.8% | 0.0% |
| Loop | fovL | adapted | 1 | 0.17 | 0.07 | 0.37 | 1.1 | 0.1% | 0.0% | 100.0% |
| Loop | fovL | strict | 1 | 0.17 | 0.07 | 0.37 | 1.1 | 0.1% | 0.0% | 100.0% |
| Loop | fovR | adapted | 1 | 0.47 | 0.15 | 1.11 | 2.7 | 0.1% | 0.0% | 99.9% |
| Loop | fovR | strict | 1 | 0.47 | 0.15 | 1.11 | 2.7 | 0.1% | 0.0% | 99.9% |
| Loop | fovF60 | adapted | 1 | 1.74 | 0.54 | 4.07 | 8.0 | 4.5% | 0.5% | 94.8% |
| Loop | fovF60 | strict | 1 | 1.90 | 0.61 | 4.14 | 8.0 | 4.6% | 0.5% | 84.8% |
| Loop | sig02 | adapted | 5 | 0.17 | 0.09 | 0.35 | 0.9 | 0.1% | 0.0% | 100.0% |
| Loop | sig02 | strict | 5 | 0.17 | 0.09 | 0.35 | 0.9 | 0.1% | 0.0% | 100.0% |
| Loop | sig05 | adapted | 5 | 0.22 | 0.14 | 0.44 | 1.0 | 0.2% | 0.0% | 100.0% |
| Loop | sig05 | strict | 5 | 0.22 | 0.14 | 0.44 | 1.0 | 0.2% | 0.0% | 100.0% |
| Loop | sig10 | adapted | 5 | 0.28 | 0.18 | 0.55 | 1.2 | 0.4% | 0.0% | 100.0% |
| Loop | sig10 | strict | 5 | 0.28 | 0.18 | 0.55 | 1.2 | 0.4% | 0.0% | 100.0% |
| Loop | skip2 | strict | 1 | 0.20 | 0.11 | 0.40 | 1.0 | 0.1% | 0.0% | 100.0% |
| Loop | skip4 | strict | 1 | 0.23 | 0.13 | 0.47 | 1.1 | 0.4% | 0.0% | 100.0% |
| Loop | skip8 | strict | 1 | 0.28 | 0.17 | 0.57 | 1.4 | 0.3% | 0.0% | 100.0% |
| Loop | c1_beam4_sig05 | adapted | 5 | 0.34 | 0.22 | 0.68 | 1.5 | 0.9% | 0.0% | 100.0% |
| Loop | c1_beam4_sig05 | strict | 5 | 11.22 | 9.87 | 20.41 | 21.7 | 74.6% | 69.8% | 0.0% |
| Loop | c2_beam8_sig05 | adapted | 5 | 0.51 | 0.29 | 0.98 | 3.1 | 1.4% | 0.0% | 99.8% |
| Loop | c2_beam8_sig05 | strict | 5 | 11.22 | 9.87 | 20.41 | 21.7 | 74.6% | 69.8% | 0.0% |
| Loop | c3_F60_sig05 | adapted | 5 | 0.60 | 0.32 | 1.27 | 3.1 | 2.5% | 0.0% | 100.0% |
| Loop | c3_F60_sig05 | strict | 5 | 0.60 | 0.33 | 1.27 | 3.1 | 2.6% | 0.0% | 92.2% |
| Loop | c4_beam4_skip4_sig05 | adapted | 5 | 0.36 | 0.24 | 0.73 | 1.5 | 0.9% | 0.0% | 100.0% |
| Loop | c4_beam4_skip4_sig05 | strict | 5 | 11.22 | 9.85 | 20.40 | 21.8 | 74.7% | 69.9% | 0.0% |
| Loop | c5_F60_beam4_sig05 | adapted | 5 | 1.07 | 0.54 | 2.27 | 6.9 | 4.5% | 0.1% | 99.4% |
| Loop | c5_F60_beam4_sig05 | strict | 5 | 11.22 | 9.87 | 20.41 | 21.7 | 74.6% | 69.8% | 0.0% |
| Loop | c6_F60_beam16_skip8_sig10 | adapted | 5 | 11.22 | 9.84 | 20.37 | 22.1 | 74.6% | 69.7% | 0.0% |
| Loop | c6_F60_beam16_skip8_sig10 | strict | 5 | 11.22 | 9.84 | 20.37 | 22.1 | 74.6% | 69.7% | 0.0% |
| Zigzag | dualLP_H2 | - | 1 | 2.03 | 1.78 | 3.57 | 5.6 | - | - | - |
| Zigzag | base | strict | 1 | 0.00 | 0.00 | 0.00 | 0.0 | 0.0% | 0.0% | 100.0% |
| Zigzag | beam2 | adapted | 1 | 0.13 | 0.08 | 0.26 | 0.5 | 0.3% | 0.0% | 100.0% |
| Zigzag | beam2 | strict | 1 | 0.13 | 0.08 | 0.26 | 0.5 | 0.3% | 0.0% | 100.0% |
| Zigzag | beam4 | adapted | 1 | 0.18 | 0.12 | 0.36 | 0.7 | 0.8% | 0.0% | 100.0% |
| Zigzag | beam4 | strict | 1 | 0.18 | 0.12 | 0.36 | 0.7 | 0.8% | 0.0% | 100.0% |
| Zigzag | beam8 | adapted | 1 | 0.19 | 0.12 | 0.38 | 0.6 | 1.1% | 0.0% | 100.0% |
| Zigzag | beam8 | strict | 1 | 4.64 | 3.84 | 7.98 | 8.6 | 77.3% | 40.7% | 0.0% |
| Zigzag | beam16 | adapted | 1 | 0.26 | 0.16 | 0.53 | 0.9 | 1.8% | 0.0% | 100.0% |
| Zigzag | beam16 | strict | 1 | 4.64 | 3.84 | 7.98 | 8.6 | 77.3% | 40.7% | 0.0% |
| Zigzag | fovL | adapted | 1 | 0.15 | 0.09 | 0.31 | 0.5 | 0.7% | 0.0% | 100.0% |
| Zigzag | fovL | strict | 1 | 0.15 | 0.09 | 0.31 | 0.5 | 0.7% | 0.0% | 100.0% |
| Zigzag | fovR | adapted | 1 | 0.16 | 0.08 | 0.34 | 0.6 | 0.9% | 0.0% | 100.0% |
| Zigzag | fovR | strict | 1 | 0.16 | 0.08 | 0.34 | 0.6 | 0.9% | 0.0% | 100.0% |
| Zigzag | fovF60 | adapted | 1 | 0.21 | 0.14 | 0.41 | 0.8 | 1.2% | 0.0% | 100.0% |
| Zigzag | fovF60 | strict | 1 | 0.21 | 0.14 | 0.41 | 0.8 | 1.2% | 0.0% | 100.0% |
| Zigzag | sig02 | adapted | 5 | 0.12 | 0.08 | 0.24 | 0.4 | 0.3% | 0.0% | 100.0% |
| Zigzag | sig02 | strict | 5 | 0.12 | 0.08 | 0.24 | 0.4 | 0.3% | 0.0% | 100.0% |
| Zigzag | sig05 | adapted | 5 | 0.12 | 0.08 | 0.25 | 0.4 | 0.6% | 0.0% | 100.0% |
| Zigzag | sig05 | strict | 5 | 0.12 | 0.08 | 0.25 | 0.4 | 0.6% | 0.0% | 100.0% |
| Zigzag | sig10 | adapted | 5 | 0.14 | 0.09 | 0.27 | 0.4 | 0.6% | 0.0% | 100.0% |
| Zigzag | sig10 | strict | 5 | 0.14 | 0.09 | 0.27 | 0.4 | 0.6% | 0.0% | 100.0% |
| Zigzag | skip2 | strict | 1 | 0.13 | 0.08 | 0.27 | 0.4 | 0.2% | 0.0% | 100.0% |
| Zigzag | skip4 | strict | 1 | 0.14 | 0.10 | 0.29 | 0.5 | 0.5% | 0.0% | 100.0% |
| Zigzag | skip8 | strict | 1 | 0.21 | 0.12 | 0.39 | 1.4 | 1.5% | 0.0% | 100.0% |
| Zigzag | c1_beam4_sig05 | adapted | 5 | 0.17 | 0.11 | 0.33 | 0.6 | 0.7% | 0.0% | 100.0% |
| Zigzag | c1_beam4_sig05 | strict | 5 | 0.17 | 0.11 | 0.33 | 0.6 | 0.7% | 0.0% | 100.0% |
| Zigzag | c2_beam8_sig05 | adapted | 5 | 0.21 | 0.13 | 0.41 | 0.7 | 0.9% | 0.0% | 100.0% |
| Zigzag | c2_beam8_sig05 | strict | 5 | 4.64 | 3.84 | 7.98 | 8.6 | 77.3% | 40.7% | 0.0% |
| Zigzag | c3_F60_sig05 | adapted | 5 | 0.23 | 0.15 | 0.46 | 1.0 | 2.1% | 0.0% | 100.0% |
| Zigzag | c3_F60_sig05 | strict | 5 | 0.23 | 0.15 | 0.46 | 1.0 | 2.1% | 0.0% | 100.0% |
| Zigzag | c4_beam4_skip4_sig05 | adapted | 5 | 0.19 | 0.13 | 0.37 | 0.7 | 1.4% | 0.0% | 100.0% |
| Zigzag | c4_beam4_skip4_sig05 | strict | 5 | 0.19 | 0.13 | 0.37 | 0.7 | 1.4% | 0.0% | 100.0% |
| Zigzag | c5_F60_beam4_sig05 | adapted | 5 | 0.35 | 0.21 | 0.68 | 1.8 | 4.2% | 0.0% | 100.0% |
| Zigzag | c5_F60_beam4_sig05 | strict | 5 | 4.64 | 3.84 | 7.98 | 8.6 | 77.3% | 40.7% | 0.0% |
| Zigzag | c6_F60_beam16_skip8_sig10 | adapted | 5 | 4.63 | 3.81 | 7.95 | 8.6 | 77.1% | 40.5% | 0.2% |
| Zigzag | c6_F60_beam16_skip8_sig10 | strict | 5 | 4.63 | 3.81 | 7.95 | 8.6 | 77.1% | 40.5% | 0.0% |

조합: c1 빔 1/4 + σ 5 cm, c2 빔 1/8 + σ 5 cm, c3 전방 ±60° + σ 5 cm, c4 빔 1/4 + 간격 4× + σ 5 cm, c5 전방 ±60° + 빔 1/4 + σ 5 cm, c6 전방 ±60° + 빔 1/16 + 간격 8× + σ 10 cm.
고른 이유: 가운데 수준 잡음(5 cm)을 바탕에 두고 빔 수와 시야각을 한 단계씩 겹쳤고(c1–c5), c6는 네 가지를 모두 가장 나쁜 수준으로 둔 끝점입니다. 모든 조합(4×4×4×4)은 돌리지 않았습니다.

그림: `heading_error_vs_degradation.png`

## 입력 (읽기만 함)

| 내용 | 경로 | sha256 |
|---|---|---|
| Loop 원시 스캔 (R30 b_loop3, 12-14) | `F/R30_RAW_UPLOAD_20261214/stage/b_loop3_rf/collection/rosbag/rosbag_0.db3` | 04c4fdd66f33bf8907df6815b08f5a221dc119e8eb4d8355da8eeb93d8d632eb |
| Loop 시작 기준 스캔 | `…/b_loop3_rf/collection/capture/scans/P001_lidar_ref.npz` | de71ed949ec0d75ae674e0c6f3dfc3a5467b451e5aecee11694dc5019a45da9e |
| Loop 시계 맞춤 | `…/b_loop3_rf/collection/capture/lidar_estimate.jsonl` | 7ee3c437a4284b20c0ef0ee08249a6484059266b8c3080c773004290fa09b0a0 |
| Zigzag 원시 스캔 (C2 c2_zigzag3, 12-11 R13) | `P/publish/research/cir_ekf_b_c2_20261215/stage/inputs/C2/collection/rosbag/rosbag_0.db3` | 70fe8e56e264b03d7266a8eadb8b79b130b8f38eb43e2d294293d24af2bf3784 |
| Zigzag odom, 시계, 라이브 추정 | `…/C2/collection/capture/rf_odom.jsonl`, `rf_stream/route_001/clock_fit.json`, `lidar_estimate.jsonl` | 361f450e…97af, 711da25b…1884, 74778f24…5c1b |
| 12-03 지도 | `F6_LEFT_SWEEP_SHADOW_20261127/REFERENCE_MAP_STATIC_20261203/reference_map_points.npz` | 2a741c871d5ceb388857a286ad658943483bd7394fc933bc1f9e9a9b5d704215 |
| Loop 정합 도구 | `F/MAP_REFERENCE_R30_20261214/mapref.py` | 8221bf57d1fedacfbf59a8642d61a9f3dd7a43a97da2868460d8e15375f2f907 |
| Loop 기준 궤적 (mapref 재채점) | `F/MAP_REFERENCE_R30_20261214/results/tracks/track_b_loop3.json.gz` | 270c691d667aa29e45030cd2e785c6ef629a074bbe523d103640bba5653caf92 |
| Zigzag 정합 도구 | `P/publish/research/cir_ekf_b_c2_20261215/stage/code/mapicp.py` (+ `load.py` 078d6d86…3c43) | 006a4a4c99e7d1ca12ae71aa8cf549e4b162c26d54993fc5a228fc720b57070e |
| Zigzag 기준 궤적 원본 | `P/publish/research/cir_ekf_b_c2_20261215/stage/work/mapicp_C2.pkl` | 5e51ace875f4bd66853ff4dea120f64688dfb74007d55389b0b7d082062edcd6 |
| dual-LP H2 heading 오차 시계열 | `C6/results/series/kr716_Loop_H2.npz`, `kr716_Zigzag_H2.npz` | 1c38c0341e2e023bcbd9845d4fd277706e4829400ee0cbd1fe6d782f8807f829, 692188535330cbd6d86f2fd304400ad5ae0dceeb3d3be9d22f862fcc76e038cb |
| H2가 채점된 기준 궤적 | `C6/inputs/Loop.npz`, `Zigzag.npz` | 499a7e3fe125d3be2e3b4471a363e16e926a7950d783c1b45e3f59cbda25765d, 9f0a4973352278da2bee085514ef19500f3f0f722bdc5bfea93b6b32677266e5 |
| H2 설정 | `C6/coefficients.json`, `C6/code/ekf.py` | 0a7ee43c3d03f879aaa42c821f55d3c8bcc601daa78da20b2f3dc3f7c44342a2, 67be6c423b139ceea2fe00de89c573634afb39455c1668ea4a9700bacb08c567 |

- `F` = `D:/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206`
- `P` = `C:/Users/Myoungsun Kim/Documents/Codex/2026-12-15/cir-1-2-data-b-c2/work`
- `C6` = `P/awpl_c6_release_20261217/research/awpl_c6_range_error_20261217` (git 커밋 1c666856, 브랜치 analysis/awpl-c6-range-error-20261217)
- rosbag 두 개, H2 시계열 두 개, Loop.npz, Zigzag.npz의 sha256은 각 폴더의 기존 SHA256SUMS와 같습니다.

## H2 기준선 확인

- `coefficients.json`의 experiment: "AWPL C6 PRIMARY M4 / box / fixed b0 / sin^2 / matched V_r". README: "Both start at the box."
- `code/ekf.py`: H2 = DR + range + s, dyf 자리에 `np.ones(3)`(DYF 꺼짐), ZUPT 꺼짐, seed 10–29.
- 이 폴더에서 다시 계산한 seed별 RMSE 중앙값: Loop 5.361°, Zigzag 2.032° (논문 Table I의 5.36, 2.03과 같음).
- "주황 박스"라는 낱말은 기록에서 찾지 못했습니다. 릴리스의 "box 시작"이 그것이라고 보고 썼습니다.

## 방법

- 약화는 스캔이 정합 도구에 들어가기 직전에만 넣었습니다(`run.py`의 `degrade`). 정합 도구 자체는 원본 파일을 메모리에서 읽어 그대로 실행합니다.
  - 빔 수: k번째 빔만 남김 (원래 스캔은 한 바퀴 약 230빔, 유효 약 206빔, 10 Hz)
  - 시야각(몸체 기준, 0° = 앞, + = 왼쪽): 좌 가림 = 30°~150° 제거, 우 가림 = −150°~−30° 제거, 전방 ±60° = 그 밖 제거
  - 거리 잡음: 유효 거리에 정규 잡음 σ, seed 5개(1000~1004)
  - 스캔 간격: k장마다 1장
- Loop: `mapref.py` 그대로(커튼 뺀 지도 x ≤ 11.5 m, 시작값 = 앞 자세 + odom 변화, 거부되면 odom으로 이어 감). 시작 기준(P001 30장)은 약화하지 않았습니다.
- Zigzag: `mapicp.py` 그대로. 한 가지만 바꿨습니다: 정합이 실패한 스캔은 빈칸 대신 odom으로 이어 간 자세를 남깁니다(mapref와 같게). 기준 조건에서는 실패가 없어 차이가 없습니다.
- 오차 = (약화 LiDAR heading − 기준 heading), H2 갱신 시각에서 계산, H2 평가 구간만(박스 시작 이후: Loop 1446 s, Zigzag 368 s).
- 실행: Windows Python 3.13.15, numpy 2.2.4, scipy 1.15.2, `python -B run.py tracks TMP 13` → `python -B score.py`.

## 기존 값과 대조

- 약화 없는 재실행과 기존 기준 궤적의 차이: Loop RMS 0.002°(최대 0.088°, 기존은 WSL numpy 1.21로 계산됨), Zigzag 0.000°. 15,583장 / 4,614장 모두 정합 성공으로 기존과 같습니다.
- Loop에서 논문이 H2를 채점한 기준(`Loop.npz`의 Tr)은 mapref 재채점 궤적과 조금 다릅니다(차이 중앙 −0.21°, RMS 0.29°, 최대 1.03°). 요청대로 mapref 재채점 궤적을 기준으로 삼았고, H2 오차도 그 기준으로 다시 옮겨 계산했습니다. 그래서 표의 Loop H2 RMS는 5.51°입니다(논문 기준으로는 5.36°).

## 요청과 다른 점, 확인하지 못한 것

- Zigzag(C2, 12-11)에는 `mapref.py` 재채점 결과가 없습니다. H2가 채점된 기준이 `mapicp.py` 궤적이라 그 도구와 그 궤적을 썼습니다. 둘 다 12-03 지도에 맞추지만 세부(지도 점 거르기, 짝 거리, 가중)는 다릅니다.
- H2의 Loop(R30, 12-14)와 Zigzag(R13, 12-11)는 서로 다른 날의 주행입니다.
- "기존 SLAM 설정"으로 Cartographer 등 지도를 만드는 SLAM은 다시 돌리지 않았습니다. 이 두 주행의 기준 궤적을 만든 것은 위 두 정합 도구뿐이라 그것만 재현했습니다.
- 정합의 시작값은 odom(yaw는 IMU)입니다. 정합이 멈춘 조건의 값(Loop 11.2°, Zigzag 4.6°)은 사실상 odom 단독 heading입니다.
- 기준이 "약화 없는 같은 LiDAR"이므로, 원래 LiDAR 궤적 자체의 오차(지도 대비 참값 오차)는 이 표에 들어 있지 않습니다.
- 잡음은 빔마다 독립인 정규 잡음뿐입니다. 거리에 비례하는 잡음, 빠진 빔, 움직이는 물체는 넣지 않았습니다.
- adapted 방식의 문턱 조정은 제가 정한 규칙이고 기존 설정에 없는 것입니다.
- 12-03 지도 자체의 독립 검증은 없습니다(MAP_REFERENCE_R30 README와 같음).

## 파일

| 파일 | 내용 |
|---|---|
| `run.py` | 약화 + 정합 실행 (조건·조합 정의 포함) |
| `score.py` | 채점, 표, 그림 |
| `tracks/*.npz` | 조건·방식·seed별 궤적 (t, yaw, 정합 성공 여부) 216개 |
| `per_run.csv` | 실행 하나마다의 값 |
| `table_conditions.csv`, `table_conditions_KO.md` | 조건별 표 |
| `heading_error_timeseries_Loop.csv.gz`, `…_Zigzag.csv.gz` | 시간에 따른 heading 오차 (seed 0)와 H2 |오차| |
| `heading_error_vs_degradation.png` | 그림 |
| `SHA256SUMS` | 이 폴더 파일의 sha256 |
