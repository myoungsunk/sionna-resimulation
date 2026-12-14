# UWB CIR 원본 패키지 (2026-12-14)

Tag 원본 파일(`tag_raw.rfb5`)을 바꾸지 않고 그대로 담았습니다. CIR은 이 파일의 RESULT 프레임 안에 있습니다. 수신된 측정 하나(probe)마다 992샘플이고, 각 샘플은 int16 I·Q 값입니다.

## 들어 있는 것

| 폴더 | 내용 |
|---|---|
| `R5_station_sweep/` | FAFB12R5 중심선 station sweep(12-04~06), 각도별 Tag 원본. 원래 폴더 구조 그대로 (`campaign*/P정차점/.../mode6_rf/<각도 번호>/.../tag_raw.rfb5`) |
| `R5_station_sweep/INDEX.csv` | 파일마다 캠페인, 실제 정차점, 각도 번호, 시도 폴더(`_R2` = 재시도), 각도(°), 그 각도의 최종 RF 상태, kit 자세(x, y, yaw), 바이트 수, 경로 |
| `R30_drive/r30_<경로>_rf/` | R30 연속 RF 주행 6회(12-13~14: B_SEAM055, 원래 B, C2T, C2A, C2S, 오리지널 C2) |
| `tools/read_cir.py` | Tag 원본 하나 → npz 변환 (`cir` [N, 992, 2], txn, seq, 종류, fp_index, rxpacc, fp_dbm, rx_hw, tx_planned, esp_us) |
| `tools/vendor/` | 읽는 데 필요한 vendor 파일 3개(R30 배포본, 수정 없음) |
| `SHA256SUMS.txt` | 모든 파일의 sha256 |

`R30_drive` 각 주행 폴더에 들어 있는 것:

- `rf_stream/route_001/route_*/point_0001/attempt_01/tag_raw.rfb5`: 주행 중 연속으로 받은 Tag 원본.
- `rf_stream/route_001/uwb_times.csv`: RESULT의 Tag 시각을 Pi 시각으로 바꾼 표.
- `clock_fit.json`, `timesync.jsonl`: 위 시각 변환의 근거.
- `segments.tsv`: 구간 기록.
- `lidar_estimate.jsonl`: LiDAR 궤적 추정.
- `route_progress.jsonl`: 경로 진행 기록.

`esp_us`와 `uwb_times.csv`로 Pi 시각을 맞춘 뒤 `lidar_estimate.jsonl`과 대조하면, 각 CIR에 궤적 위치를 붙일 수 있습니다.

## 쓰는 법

```
python read_cir.py <tag_raw.rfb5> <out.npz>
```

`tools/` 폴더 안에서 실행합니다. numpy가 필요합니다. 읽을 때 측정마다 에너지 합(`cir_energy`)과 CRC(`cir_crc`)가 맞는지 확인하고, 다르면 멈춥니다.

## 주의

- **빠진 파일:** `capture.json` 같은 실행 기록은 Anchor 주소가 들어 있어 넣지 않았습니다. 필요한 값은 INDEX.csv로 뽑았습니다.
- **Anchor 쪽 원본:** Anchor 쪽 원본(`anchor_point.bin`)은 넣지 않았습니다. 그 안에 CIR이 있는지도 확인하지 않았습니다.
- **R30 시계 맞춤:** C2T를 뺀 5회는 시계 맞춤 판정이 FAIL(16~20 ms)입니다. 분석 결과 주행 중 시계 측정 일부가 늦게 찍혀 생긴 판정이고, 맞춤 선 자체의 오차는 약 1~2 ms로 봅니다.
- **R5 RF 상태:** `rf_status_final`은 그 각도의 최종 상태입니다. 실패한 첫 시도의 원본도 함께 들어 있고, `attempt_dir`이 `_R2`인 것이 재시도입니다.
