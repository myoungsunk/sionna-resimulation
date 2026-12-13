# 수신 레벨 기준 FP 재보정 · B·C2 오프라인 재실행

**S0–S3 완료. M5의 정지점 모델은 근거리·중거리 개선 기준을 충족했다. B의 yaw 오차가 커져 필터 재보정 판정은 ‘채택 안 함’이다.**

## S0 기존 결과 재현

| 검증 | 재현 수 | 최대 차이 | 기준 |
|---|---:|---:|---:|
| 정지점 거래를 합친 pose별 `s` | 26개 station, 899/899 pose | 4.44×10⁻¹⁶ | < 10⁻⁶ |
| B·C2 거래별 `s` | B 2,716건, C2 1,411건 | 0 | < 10⁻⁶ |
| 기존 EKF의 R2 yaw RMSE | B·C2 × H0·H1·H2의 6개 조건 | 0.0000414° | ≤ 0.05° |

정지점에서 수신별로 보정한 FP를 기존 규칙에 따라 소수점 넷째 자리까지 반올림한 뒤 포트별 dBm 산술평균과 거래별 `s`를 계산했다. 사용자 지시에 따라 B·C2에서는 수신별 보정 FP를 mW로 바꿔 포트별로 평균하고 두 평균의 정규화 차이를 구했다. CURRENT·PRIMARY·SENS 모두 같은 순서로 계산했다. 기존 방식대로 `s`는 소수점 다섯 자리까지 저장했다. 기존 EKF는 고정한 코드, sweep 및 LiDAR ICP 캐시로 다시 돌렸다.

## S1 정지점 모델

GitHub 커밋 `564419c`에 올린 과거 실험은 원래 추출·평가 코드로 재현했다. 이 실험의 수신별 raw FP·RX 반올림, `_R2` 제외, 등간격 yaw를 적용하니 9개 station × 14개 보정의 126행이 게시 CSV와 바이트 단위로 일치했다(MD5 `f1d0a295a744caae89bf5bf23e205ff2`). 해당 비교에서 PRIMARY는 평균 η가 0.8520에서 0.8971로, 평균 |6ψ|가 0.1095에서 0.0458로 바뀌었다. [게시 커밋](https://github.com/myoungsunk/sionna-resimulation/commit/564419c24a88aadd2a40de24e7e7a1a7f506ce46)

26개 station의 모델을 맞출 때는 기존 EQ5 표에서 고른 pose와 실제 yaw를 사용했다. 거래 26,179건 중 두 후보 곡선 계산에 필요한 수신 전력값이 빠진 37건을 제외했다. 이로 인해 유효 거래가 15건 미만이 된 far pose 4개를 빼고 895개 pose로 후보 모델을 맞췄다. 필터의 CURRENT에는 게시된 기존 모델을 사용했다.

| 모델·보정 | near LOSO RMS 감소 | mid 감소 | far 감소 | near·mid 각각 10% 기준 |
|---|---:|---:|---:|---|
| M5 PRIMARY | 15.0% | 11.4% | −2.5% | 충족 |
| M5 SENS | 15.5% | 11.7% | −2.1% | 충족 |
| M4 PRIMARY | 13.6% | 9.9% | −3.5% | 미달 |
| M4 SENS | 14.4% | 10.1% | −3.1% | 충족 |

표의 감소율은 잔차 RMS를 게시 CURRENT와 비교한 값이다. 음수는 RMS 증가를 나타낸다. near는 |dx| < 0.8 m, mid는 0.8 ≤ |dx| < 2 m, far는 |dx| ≥ 2 m다. 동일 pose에서 다시 맞춘 CURRENT로 비교해도 각 행의 판정은 같았다. 패킷 `σ_p`는 CURRENT 0.0906, PRIMARY 0.07005, SENS 0.06757이었다.

## S2 주행별 편파 잔차

B의 성공한 두 포트 거래 2,700건 중 5건(281, 282, 1701, 1842, 2194)에 후보 보정에 필요한 수신 전력값이 빠져 있었다. 세 보정 모두 이 거래의 편파 관측만 제외했다. 시각과 거리값은 유지했다. M5의 전 구간 잔차 RMS는 B에서 0.209 → 0.200 → 0.202, C2에서 0.232 → 0.215 → 0.212였다(CURRENT → PRIMARY → SENS). 같은 순서의 lag-1 상관은 B에서 0.784 → 0.817 → 0.816, C2에서 0.727 → 0.786 → 0.789였다.

## S3 EKF 판정

R2에서 H2·M5의 yaw RMSE는 seed 10–29별 RMSE의 중앙값이다. 괄호에는 NEW − CURRENT를 적었다.

| 주행 | CURRENT | PRIMARY | SENS |
|---|---:|---:|---:|
| B | 3.667° | 5.851° (+2.184°) | 5.870° (+2.203°) |
| C2 | 3.452° | 2.157° (−1.294°) | 2.312° (−1.139°) |

두 곡선 모두 C2에서 0.5° 넘게 개선됐고 B에서 0.5° 넘게 악화됐다. 사전 판정은 둘 다 ‘채택 안 함’이다. S0 기준값은 원래 v5 설정의 계산 정밀도를 따랐다. S3에서는 인계서에 적힌 자릿수로 설정을 고정한 뒤 같은 관측 거래로 비교했다.

R2와 박스 시작을 각각 돌렸다. 박스 시작은 P01에서 B 49.8 s, C2 41.7 s 뒤다. B의 박스 결과는 필터를 연속으로 돌리고 P01 + 544.2 s에서 lap 통계만 나눴다. 네 시작 조건에서 H0와 H1은 보정과 모델을 바꿔도 seed별 위치·yaw 오차, 거리 바이어스, NEES와 평가 시각이 정확히 일치했다. `run_ekf5f`의 variant A, ZUPT, NIS 10.83, `κ_s = 7.309`, `f(|dy|) = (1, 1.68, 1.27)`, range 모델과 `R_rr`를 고정했다. 결과는 확보된 B·C2 기록 구간에 적용된다. B의 두 번째 lap은 일부 구간만 기록됐다.

## 입력과 산출물

기준 필터 `fd350ad`, 주행 입력 `b2438d9`, EQ5 `a5b3b7e`를 고정했다. 정지점 기준표는 Downloads의 `AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip`에서 읽었다. 개별 정지점 원본 경로와 SHA-256은 [정지점 S0 표](out/s0_station_check.csv)에 있다. B 원본은 `RECOVERY_B_R13_20261211`의 기본 조각과 `route_001.piece_0002`에서 읽었다. C2 원본은 `run_c2_zigzag3`의 `route_001`에서 읽었다. 파일명은 `tag_raw.rfb5`다. 주행 원본의 전체 경로와 SHA-256은 [주행 S0 표](out/s0_drive_check.csv)에 있다.

- [기준 필터 S0 비교](out/s0_filter_check.csv) · [9개 station 재현](out/nine_station_reference_replay.csv)
- [정지점별 관측값](out/station_sweep_points_recal.csv) · [M4/M5 계수](out/station_model_recal.csv) · [구간별 LOSO·패킷 표준편차](out/zone_table_recal.csv)
- [B 거래별 보정](out/rf_txn_B_recal.csv) · [C2 거래별 보정](out/rf_txn_C2_recal.csv) · [주행 잔차](out/drive_residuals_recal.csv)
- [EKF 144개 조건·구간](out/ekf_recal_summary.csv) · [사전 기준 판정](out/recal_judgement.txt) · [입력·명령·해시 기록](out/recal_manifest.json)

## 인계서에 기록된 한계

- bench 송신 단계가 실제로 2 dB인지 확인되지 않았다.
- anchor 바로 아래의 raw 전체 수신 전력(−80.8 dBm)이 bench 최대값(−81.5 dBm)보다 0.7 dB 위다. 이 구간은 외삽이다.
- 보정 곡선은 bench 한 거리(1.04 m), 한 쌍의 보드에서 얻었다.
- station sweep과 주행의 anchor 송신 전력이 같다고 가정한다. 다르면 같은 곡선을 쓸 수 없다.
- campaign/P010(−0.60 m)은 새 보정에서도 η가 0.77에 머문다. 원인은 확인되지 않았다.
- |dx| ≥ 2 m의 낮은 η(0.5–0.7)는 이 보정의 대상이 아니다.

<!-- HUMANIZE-SUMMARY
route: light
genre: report
grade: B
self_check: 6/6
edits: A-15 문장의 주어와 동작 명시, C-11 연결어미 뒤 쉼표 정리, E-1 문장 호흡 조정
residual_findings: 없음
-->
