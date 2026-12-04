# Snowball 작업 지시: N1–N6 첫 펄스(PALO Q_s) 특징 추출

## 목적
FG-V1의 N1–N6 route에 학습된 PALO Q_s(|s_FP| + 첫 펄스 합산 전력 RMS 폭)를 붙이기 위해, Full RT 채널(H_full.npy)에서
첫 펄스 특징을 추출한다. 이 저장소에는 N1–N6의 H_full이 없어 Snowball에서만 실행할 수 있다.

## 입력
- `RESULTS_DIR`: N1–N6 RT 결과 폴더 (`extract_n1_n6_cir.py`가 읽은 것과 같은 폴더)
  - `RESULTS_DIR/FREQUENCIES_HZ.npy`
  - `RESULTS_DIR/cases/N{1..6}_aB_m0/SAMPLES.json`, `H_full.npy` (N × 257 × 2 RX × 2 TX, complex128)
- `OBSERVATION_FEATURES.csv.gz` (V1 특징표, 대조용):
  `research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz`

## 실행
```bash
cd research/FG_V1_20261128/code
python3 snowball_pulse_n1n6.py <RESULTS_DIR> \
  --features ../../G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz \
  --output ../results/pulse_n1n6
```
- 의존성: Python 3, NumPy, pandas. 6 route 합계 6,389 packet, 수 분 이내.
- 출력: `results/pulse_n1n6/N_PULSE_FEATURES.csv.gz`, `N_PULSE_MANIFEST.json` (있으면 덮어쓰지 않고 멈춤).

## 정의 (변경 금지)
`code/palo_qs_ref/pulse_test.py`(PALO_Qs_FP_tests.zip 원본, 업로드 zip sha256 `aeffaa8f…`)의 정의를 그대로 옮겼다.
- CIR: 257 bin Hann 창, 1028점 IFFT, TX0, 두 RX. tap 0.499 ns.
- native FP: 전체 peak가 큰 포트에서 그 peak의 30 %에 처음 도달한 tap (= V1 extractor fp_tap).
- 첫 펄스: FP → 첫 국소 최대 → 하강하며 그 최대의 30 % 이상인 구간, 최대 16 tap.
- `pooled_rms_ns`: 펄스 안 합산 전력 가중 시간 표준편차.
- PALO 점수: p = expit(−4.6137 − 2.9062·|s| + 7.6249·log1p(pooled_rms_ns)), 등급 경계 0.1766 / 0.4629
  (`code/palo_qs_ref/score_parameters.json`).
- 추가 열(최악 사례 확인용): `tap_B`(각 포트 30 % 도달 중 이른 것), `tap_native_minus_B`, `s_at_B_tap`,
  `tap_joint30`/`s_joint30`, `tap_joint20`/`s_joint20`(두 포트 합산 전력 기준 검출기; `results/DETECTOR_COMPARE.json` 참조).

## 합격 조건 (스크립트가 자동 확인)
- 각 route 행 수 = N1 953, N2 941, N3 1341, N4 1274, N5 918, N6 962.
- native tap과 s_FP가 OBSERVATION_FEATURES의 fp_tap, s_fp와 일치 (tap 정확히, |Δs| < 1e−9). 어긋나면 종료 코드 ≠ 0.
- 로컬 smoke test: 같은 H(332 packet)에서 zip 원본 함수와 `pooled_rms_ns` 차이 최대 2.2×10⁻¹⁶.

## 결과 반환
`results/pulse_n1n6/` 두 파일을 `research/fg-v1-test-20261128`에 커밋. manifest의 `mismatch_vs_observation_features`가 0인지,
route별 `late_tap_ge5`(native − B ≥ 5 tap인 packet 수)를 보고.

## v2 재실행 (2026-12-04)
1차 실행(`016840c4`, 스크립트 `44bf5b9d`)은 통과. 검출기 비교를 위해 열을 추가한 v2로 **새 폴더에** 다시 실행한다.
```bash
python3 snowball_pulse_n1n6.py <RESULTS_DIR> --features <OBSERVATION_FEATURES.csv.gz> --output ../results/pulse_n1n6_v2
```
추가 열: `tap_native20`/`s_native20`(같은 포트, 20 %), `tap_joint30`/`s_joint30`, `tap_joint20`/`s_joint20`(두 포트 합산 전력).
PALO 열과 대조 조건은 그대로이며, v1 결과와 PALO 열이 일치해야 한다.
