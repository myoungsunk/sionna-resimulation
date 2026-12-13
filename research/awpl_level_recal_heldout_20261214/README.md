# LEVEL 재보정 held-out 검증 (사전 고정 계획서 실행)

계획서: `PREREGISTERED_PLAN_LEVEL_HELDOUT_20261214.md`
SHA-256 `19b6e7794cf4ad4e1a7bbef1e71427828de428d5359633fc243f054c86de2cf2` (`PREREGISTERED_PLAN_LEVEL_HELDOUT_20261214.md.sha256`).
계획서의 규칙·경계값·판정 기준은 바꾸지 않았다.

## Commit 순서

- 단계 A commit (gate, LEVEL 표, station model, κ_s, 가중치 분포; 필터 비교 실행 전): `ac0f1f2ac`
- 단계 B commit (필터, 판정): 이 README를 고친 commit (`git log -1 -- research/awpl_level_recal_heldout_20261214/out/level_judgement.txt`)

## 판정: 채택 안 함 (기존 보정 유지)

held-out 5개 주행, R2, H2, M5 heading RMSE (seed 중앙값, deg), Δ = LEVEL − CURRENT:

| 주행 | CURRENT | LEVEL | Δ |
|---|---|---|---|
| A1_R19B | 5.1013 | 4.2516 | −0.850 |
| A2_R20 | 6.0542 | 6.4899 | +0.436 |
| B_SEAM055_R20 | 7.1854 | 7.5658 | +0.380 |
| C2S_R20 | 4.1924 | 2.5252 | −1.667 |
| S1_R18 | 5.1311 | 5.3964 | +0.265 |

- 6.1 station: M5 LOSO near −14.97%, mid −10.00%, far −0.24% → 만족.
- 6.2 필터: 개선 2 − 악화 0 = 2 (만족), 최대 Δ +0.436 ≤ 1.0 (만족), Δ 중앙값 +0.265 (0보다 작지 않음, 불만족) → 불만족.
- 6.3: 6.2 불만족이고 모든 주행이 ±0.5° 안은 아님 → **채택 안 함**. 6.4는 LEVEL이 채택이 아니므로 보지 않는다.
- 민감도 변형에 같은 기준을 적용한 값(판정에 쓰지 않음): LEVEL_LO 만족(Δ 중앙값 −0.018), LEVEL_HI 불만족(중앙값 +0.285, 악화 1), LEVEL_SENS 만족(중앙값 −0.118).
- H0·H1: 주행마다 다섯 보정과 M4·M5에서 seed별 trace가 같다(실행 중 assert, 9개 주행 모두 통과).
- 판정 근거와 xy RMSE, NEES, mirror seed, last-60 s, H2s, M4 값은 `out/level_judgement.txt`, 전체 표는 `out/ekf_level_summary.csv`(360행).
- 참고(판정에 쓰지 않음) R2 H2 M5: B 3.667 → 3.461, C2 3.452 → 2.203, A2_R19B 3.168 → 2.908, S2_R18 3.468 → 2.917. B, C2 CURRENT는 `f5208773` 규칙 실행 값과 같다.
- CURRENT를 제외 없는 fd350ad s로 바꿔도(A1 5.1372, B_SEAM 7.1775, 나머지 같음) Δ 중앙값은 S1의 +0.265 그대로라 판정은 같다.

## 기준 자료와 원본

| 항목 | 위치 | commit / SHA-256 |
|---|---|---|
| 필터·주행 처리 | `analysis/awpl-meas-ekf-bc2-20261211`, `research/awpl_meas_ekf_bc2_20261211` | `fd350ad2dde0` |
| 재보정 구현 | `analysis/awpl-rxlevel-recal-mw-20261213`, `research/awpl_rxlevel_recal_mw_20261213` (`recal.py`, `station_recal.py`, `run_recal_ekf.py`, `out/`) | `d74370a5bcdc` |
| κ_s 규칙 | 이 branch `research/awpl_rxlevel_recal_vs_rt_20261213/compute_kappa_rule.py` | `f5208773d309` |
| B, C2 주행 원본, station sweep 표 | `data/b_c2_r13_20261211` (Git LFS) | `b2438d92d12e` |
| short-route 주행 원본 | `data/short-routes-20261211`, `data/short_routes_20261211` (Git LFS) | `f9ed2d069826` |
| station sweep 수신별 값 | `data/b_c2_r13_20261211/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv` | `04afdf92fcc2…` |
| EQ5 fit 코드 | `analysis/awpl-station-sweep-eq5-20261209` `station_sweep_eq5.py` | blob `a091b2552a0c` |

held-out 주행의 수신별 원본(`tag_raw.rfb5`)은 5개 주행 모두 있다. 모든 수신에 `fp_dbm_uncorrected`, `rx_dbm_uncorrected`가 들어 있다.
경로는 `data/short_routes_20261211/<run>/F6_execute_E1/collection/capture/rf_stream/` 아래다. 전체 경로와 SHA-256은 `out/gate_drive_txn.csv`의 `raw_paths`, `raw_sha256` 열에 있다.

| 주행 | rfb5 (route_001 아래) | SHA-256 |
|---|---|---|
| A1_R19B | `route_3320719312/point_0001/attempt_01/tag_raw.rfb5` | `ed06b5e8a40a…` |
| A2_R20 | `route_2536951746/…` | `de97ad113cf5…` |
| B_SEAM055_R20 | `route_4119366927/…` 및 `../route_001.piece_0002/tag_raw.rfb5` | `18ba1098bf73…`, `b750797e9341…` |
| C2S_R20 | `route_2946644877/…` | `63744fcaeba5…` |
| S1_R18 | `route_2049463118/…` | `4a23b4740d65…` |

B_SEAM055_R20의 두 조각은 txn이 겹치지 않는다(240 + 1674).

## fd350ad short-route 처리 재구성

`fd350ad`는 short-route용 `rf_txn_<run>.csv`, scan, map-ICP truth를 commit하지 않았다. `prepare_sr_fd350ad.sh`가 fd350ad 코드를 바꾸지 않고 다시 만든다:
`short_routes/rf_txn_export_sr.py` → `short_routes/mkscans.py` → `mapicp.py` → `run_rs.py`.
scan 수는 `fd350ad`의 `out/truth_sr_quality.csv`와 같다(S1 5125, A1 4107, A2_R20 3124, C2S 3211, B_SEAM 5944 등).
다시 만든 `rf_txn_<run>.csv`의 SHA-256은 `out/gate_drive_txn.csv`의 `baseline_sha256` 열에 있다.

## 단계 A 재현 gate (모두 통과)

| gate | 내용 | 결과 |
|---|---|---|
| `gate_station.csv` | station pose s, `rf_probes_r5.csv`에서 다시 계산 vs `d74370a` `station_sweep_points_recal.csv` | CURRENT 899 pose 최대 4.4e-16, PRIMARY 895 pose 3.3e-16, SENS 895 pose 4.4e-16 |
| `gate_bc2_txn.csv` | B, C2 거래별 s, rfb5에서 다시 계산 vs `d74370a` `rf_txn_{B,C2}_recal.csv` | B 2695, C2 1407 거래, CURRENT·PRIMARY·SENS 모두 차이 0, 공통 거래 집합 같음 |
| `gate_drive_txn.csv` | 모든 주행의 CURRENT 거래별 s (rfb5, `fp_dbm_uncorrected`에 기존 보정) vs fd350ad 표의 `s` | held-out A1 972, A2_R20 961, B_SEAM 1896, C2S 968, S1 1518 거래, 차이 0, 누락·초과 0 |
| `gate_station_model.csv` | 이 폴더의 station model 경로로 `d74370a`의 CURRENT·PRIMARY·SENS station 계수·LOSO·σ_p 재현 | 계수 8.9e-16, LOSO·σ_p 1.1e-16 |
| `gate_heldout_filter.csv` | held-out R2 H0, H2 (M5) | 아래 표 |

held-out 필터 재현 (heading RMSE, seed 중앙값, deg):

| 주행 | arm | 계획서 표 | fd350ad csv | fd350ad `run_rs.py` 재실행 | 단계 B 경로 (fd350ad s, κ 7.309) |
|---|---|---|---|---|---|
| A1_R19B | H0 | 5.07 | 5.0739 | 5.0739 | 5.0739 |
| A1_R19B | H2 | 5.14 | 5.1377 | 5.1377 | 5.1372 |
| A2_R20 | H0 | 4.09 | 4.0892 | 4.0892 | 4.0892 |
| A2_R20 | H2 | 6.05 | 6.0527 | 6.0527 | 6.0542 |
| B_SEAM055_R20 | H0 | 7.76 | 7.7620 | 7.7620 | 7.7620 |
| B_SEAM055_R20 | H2 | 7.18 | 7.1755 | 7.1755 | 7.1775 |
| C2S_R20 | H0 | 4.53 | 4.5267 | 4.5267 | 4.5267 |
| C2S_R20 | H2 | 4.19 | 4.1919 | 4.1919 | 4.1924 |
| S1_R18 | H0 | 7.16 | 7.1578 | 7.1578 | 7.1578 |
| S1_R18 | H2 | 5.13 | 5.1305 | 5.1305 | 5.1311 |

`run_rs.py` 재실행은 fd350ad 표의 R2·P01·R1 모든 행(열 head/xy/NEES)과 소수 4자리까지 같다.
단계 B 경로의 H2가 0.0005–0.002° 다른 것은 f(|dy|) 값 때문이다. fd350ad는 반올림 전 값 (1, 1.68439, 1.26768)을 쓰고, `d74370a`·`f5208773`·계획서는 (1, 1.68, 1.27)을 쓴다.
A2_R20에서 단계 B 경로에 fd350ad의 f(|dy|)와 κ_s(7.30878)를 넣으면 6.052656으로 fd350ad와 같다. `d74370a`의 C2 CURRENT(제외 거래 0)도 같은 크기로 다르다(3.4515 vs 3.4505).

## 단계 A 산출물 (`out/`)

- `station_sweep_points_level.csv`: `d74370a` station 표에서 PRIMARY·SENS 열을 빼고 네 변형의 s, packet std를 더했다. 변형의 지원 거래 수는 `d74370a`의 공통 거래 수와 pose마다 같다.
- `station_model_level.csv`, `zone_table_level.csv`: `d74370a` `station_recal.station_models`를 그대로 썼다 (모드 수에 맞춘 행 수 확인만 바꿈).
- `rf_txn_<run>_level.csv`: fd350ad 표 열 그대로 + `s_CURRENT`, `s_LEVEL`, `s_LEVEL_LO`, `s_LEVEL_HI`, `s_LEVEL_SENS`, `s_common_valid`, `m_dbm`, `w_<변형>`, `s_CURRENT_all`.
  - `s_CURRENT_all`은 제외 전 CURRENT s(gate용)다.
  - 제외된 거래(`rx_dbm_uncorrected` 없는 수신이 있는 거래): A1_R19B 11, B_SEAM055_R20 3, S2_R18 1, B 5, 나머지 0. `d74370a`처럼 CURRENT를 포함한 모든 보정에서 뺐다.
- `kappa_rule.json`: `f5208773` `compute_kappa_rule.py`와 같은 식·같은 코드 경로(`d74370a` `run_recal_ekf.residual_rows`), B와 C2만 사용.
  - κ_s: LEVEL 8.7133, LEVEL_LO 8.8574, LEVEL_HI 8.4369, LEVEL_SENS 8.8080. CURRENT는 7.309 유지(같은 규칙 값 7.3000은 `f5208773`과 같음).
- `drive_residuals_level.csv`: 모든 주행, 보정, M4/M5, zone별 s 잔차 rms와 lag-1 (필터 출력 사용 안 함).
- `weight_distribution.csv`: 변형·주행·zone별 w = 0, 0 < w < 1, w = 1 비율.
  - 주행은 전체(`all`)와 R2 구간(`R2_window`)을 같이 적었다. zone은 truth x 기준이고, truth 범위 밖 거래는 `outside_truth`다.
  - station sweep은 station별·zone별로 적었다.

## 계획서와 다르게 한 점 / 계획서가 정하지 않아 정한 점

- `m`의 수신 범위: s에 들어가는 수신과 같게 했다. station은 `d74370a` `used_receptions`(POLL 제외, ctrl 0/1, received)이고, 주행은 `probe_ports`(A/B probe, received, `fp_dbm` 있음)다.
- station 수신별 값은 `d74370a`가 쓴 원시 캡처 묶음(로컬 zip) 대신 `rf_probes_r5.csv`의 레지스터 값에서 계산했다. CURRENT·PRIMARY·SENS pose s가 4e-16 안에서 같다(`gate_station.csv`).
- 단계 B의 CURRENT는 `d74370a`처럼 제외 거래를 뺀 공통 거래 집합을 쓴다. fd350ad 표 값(제외 없음)은 위 재현 gate에만 썼다.
- 단계 A commit 뒤 `level_recal.py`를 두 군데 고쳤다. 둘 다 계산 방법은 바꾸지 않는다.
  - `stageB`가 `d74370a` 코드 폴더를 import 경로에 넣지 않아 바로 멈췄다. 한 줄을 더했다(필터 결과가 나오기 전).
  - `judge`의 판정문에서 민감도 변형 줄을 "판정에 쓰지 않음"으로 표시하고, 5절의 함께 적는 값을 더했다.
- `ekf_level_summary.csv`에는 `ekf_rs_summary.csv` 열과 `calibration` 외에 `d74370a` `summary_row`가 내는 `model`, `segment`, 평가 구간 열이 더 있다. 모든 행은 R2 시작, segment `full`이다.
- 단계 A commit에 `__pycache__/level_recal.cpython-313.pyc`가 잘못 들어가 단계 B commit에서 지웠다.

## 한계 (계획서 8절 그대로)

- 경계값 L은 bench에서 정했지만, 전력으로 제한한다는 선택은 B 추적 결과를 본 뒤에 나왔다.
- held-out 주행은 5개이고 길이가 227–449 s다. 판정의 통계적 힘은 약하다.
- held-out 주행은 B·C2와 같은 복도, 같은 anchor, 같은 날짜대의 측정이다. 다른 환경으로 일반화되지 않는다.
- bench 송신 단계가 실제로 2 dB인지 확인되지 않았다. anchor 바로 아래는 bench 범위보다 0.7 dB 위라 외삽이다.
- κ_s는 B·C2 잔차에서 구한 값을 held-out 주행에 그대로 쓴다.
- station sweep과 주행의 anchor 송신 전력이 같다고 가정한다.

## 재실행

```
prepare_sr_fd350ad.sh <fd350ad stage> <data/short_routes_20261211> <SR_ROOT> <SR_WORK>
python -I level_recal.py stageA --recal <d74370a recal dir> --stage <fd350ad stage> --probes <probes.pkl> --eq5 <station_sweep_eq5.py> \
    --bc2-data <data/b_c2_r13_20261211> --sr-data <data/short_routes_20261211> --sr-root <SR_ROOT> --sr-work <SR_WORK> \
    --rs-repro <SR_WORK>/out --work <scratch> --out out
python -I level_recal.py stageB <same arguments> --runs A1_R19B     (주행마다)
python -I level_recal.py judge --out out
```
`probes.pkl`은 `../awpl_rxlevel_recal_vs_rt_20261213/band_m88_m95/station_repro.py`가 `rf_probes_r5.csv`에서 만든다.
