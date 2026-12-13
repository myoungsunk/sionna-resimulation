# RX-level FP 재보정 결과 vs Sionna RT (2026-12-13)

재보정 후보(CURRENT / PRIMARY / SENS)의 s를 RT와 비교했다. 이 폴더만 추가했고 다른 파일은 바꾸지 않았다.

브랜치 기반: 이 브랜치(`claude/project-thread-goeicc`)는 main `95ec6c0`에서 시작했고, 재보정 브랜치 `analysis/awpl-rxlevel-recal-mw-20261213`(`d74370a`)을 merge해서 재보정 입력(`research/awpl_rxlevel_recal_mw_20261213/`)이 같은 트리에 있다. `analysis/...` 이름의 새 브랜치는 이 작업 환경에서 push 권한이 없어 만들지 않았다.

## 입력

- 재보정: `analysis/awpl-rxlevel-recal-mw-20261213` (`d74370a`), `research/awpl_rxlevel_recal_mw_20261213/out/`
- station sweep RT: 같은 out의 `station_sweep_points_recal.csv` `s_sim` (EQ5 표, RT first path, 같은 pose)
- 주행 RT: `data/f6-meastraj-rt-20261212` (`94526b1`), `F6_RF_PACKAGE_MEASTRAJ_20261212/{B,C2}/` (`RF_MEASUREMENTS.csv`, `H_full.npy` Git LFS, SHA256 일치)
- first-path 정의: `analysis/awpl-rt-vs-meas-xpol-20261213` (`911d8c1`) `run_meastraj_filter.py`의 `fp_obs` (TX0, Hann window, 4x zero-pad IFFT, 0.3·max 첫 bin, s = (P_RX1 − P_RX0)/(P_RX0 + P_RX1))
- 포트 대응: 측정 port A ↔ RT RX1 (LP_minus45), port B ↔ RT RX0 (LP_plus45). txn 번호로 정렬. zone |x_map − 5.3586| < 0.8 / 0.8–2 / ≥ 2 m.

## 파일

| 스크립트 | 출력 | 내용 |
|---|---|---|
| `compare_recal_vs_rt.py` | `stats_vs_rt.csv`, `station_pose_vs_rt.csv`, `station_fit_vs_rt.csv`, `station_fit_vs_rt_summary.csv`, `drive_txn_vs_rt.csv` | station sweep (pose별, station별 2ψ fit) + 주행 RT wideband(TX0) 기준 |
| `b_vs_c2_diagnosis.py` | `b_vs_c2_diagnosis.csv` | B near 악화 진단, RT wideband 기준 |
| `compare_recal_vs_rt_firstpath.py` | `stats_vs_rt_firstpath.csv`, `b_vs_c2_diagnosis_firstpath.csv`, `drive_txn_vs_rt_firstpath.csv` | 주행 RT first-path 기준 비교 + 같은 진단 |
| `port_correction_per_reception.py` | `port_correction_per_reception.csv`, `port_level_per_txn_summary.csv` | raw `tag_raw.rfb5`(SHA256 고정)에서 수신 1건마다 포트별 보정량, per-txn 포트 레벨과 A − B |
| `compute_kappa_rule.py` | `kappa_rule.json` | κ_s 규칙. S2 잔차만 읽고 필터는 돌리지 않음 |
| `run_recal_ekf_kappa.py` | `ekf_recal_kappa_summary.csv`, `ekf_recal_kappa_judgement.txt`, `ekf_recal_kappa_s0_gate.csv` | κ를 `kappa_rule.json`에서 읽어 필터 재실행 |

`port_correction_per_reception.py`로 다시 만든 per-txn s는 `drive_txn_vs_rt_firstpath.csv`와 같다(최대 차이 0).

검증: first-path 기준 CURRENT(= 측정 s) corr가 `meastraj_pose_matched_s.csv`와 같다 (B all 0.9216, near −0.2287, C2 all 0.5967).

## 결과 (CURRENT → PRIMARY)

station sweep (`stats_vs_rt.csv`, `station_fit_vs_rt_summary.csv`)
- 전체 RMSE 0.351 → 0.325, corr 0.854 → 0.877. near RMSE 0.269 → 0.208.
- near 2ψ amplitude 0.78 → 0.86 (RT 0.97). far amplitude 0.59 → 0.66 (RT 0.92).

주행, RT first-path 기준 (`stats_vs_rt_firstpath.csv`)
- B all: RMSE 0.282 → 0.255, corr 0.921 → 0.936
- B near: RMSE 0.154 → 0.165, offset −0.055 → −0.073 (SENS RMSE 0.187)
- B mid / far: RMSE 0.229 → 0.195 / 0.361 → 0.326
- C2 near: RMSE 0.267 → 0.230, corr 0.596 → 0.678
- C2 far: RMSE 0.447 → 0.453, offset −0.35 그대로

wideband 기준(`stats_vs_rt.csv`)과 방향은 같다. first-path 기준에서 B all 개선과 B near 악화가 둘 다 더 크다.

## B near 악화 진단 (`b_vs_c2_diagnosis_firstpath.csv`)

- RT first-path s 평균 0.915, std 0.026 (wideband 0.899). near는 RT s 변화가 작아 corr는 의미가 없다.
- 측정 s 평균 CURRENT 0.860 → PRIMARY 0.842. RT에서 멀어진다.
- A − B: RT first-path 13.8 dB, 측정 CURRENT 13.4 → PRIMARY 12.7 dB (txn 평균에 식을 적용한 근사).
- 원인(수신 1건마다 보정량을 직접 계산, `port_correction_per_reception.py`): B near는 port A ≫ port B (raw FP −84.5 / −90.5 dBm).
  - port A: 890건 모두 −88 dBm 위. 보정량 CURRENT +8.18 dB → PRIMARY +11.14 dB (SENS +10.24). 새 곡선이 A를 덜 올리는 것이 아니라 더 올린다.
  - port B: 889건 중 67%(595건)가 −88 dBm 이하. CURRENT는 이 구간에서 0 dB, PRIMARY는 +3.81 dB. port B 전체 평균 +0.82 → +4.50 dB (SENS +4.22).
  - 그래서 per-txn mW 평균 레벨로 A는 +2.93 dB(−76.26 → −73.33), B는 +3.65 dB(−89.64 → −85.99) 오르고, A − B는 13.38 → 12.66 dB (SENS 12.03, 보정 전 6.01, RT 13.83).
  - B near 악화는 port B가 −88 dBm 아래로 많이 내려가는 주행에서 새 곡선이 그 구간을 올리기 때문이다. C2 near는 port B 96%가 −88 dBm 위라 CURRENT도 이미 +6.34 dB를 준다(PRIMARY +8.76). A − B 2.39 → 2.47 dB, RT 3.42.
  - 다시 볼 곳: port B −88 ~ −95 dBm 구간의 곡선.
- port B FP 레벨 vs RT first-path corr: B 0.43, C2 0.84 (wideband 레벨 기준 0.50 / 0.89).

## κ_s 재설정 후 필터 재실행 (`run_recal_ekf_kappa.py`)

S3(`run_recal_ekf.py`, `d74370a`)를 바꾸지 않고 감싸서 κ_s만 보정별로 바꿨다. 나머지 설정은 S3와 같다(run_ekf5f variant A, ZUPT, NIS 10.83, DYF (1, 1.68, 1.27), R_rr, seed 10–29, R2·box 시작, M4/M5, H0/H1/H2/H2s).

κ_s 규칙(`fd350ad` run_v3.py·rs/common_rs.py와 같은 식):
- run별 ρ = 시간순 M5 잔차(s − h_s(truth x, yaw))의 lag-1 autocorr, κ_run = (1+ρ)/(1−ρ), κ_s = mean(κ_B, κ_C2).
- 각 보정의 s와 그 보정의 M5 계수 사용 = S2 `drive_residuals_recal.csv` (M5, zone all).
- PRIMARY 9.135, SENS 9.174. CURRENT는 게시값 7.309 유지(같은 식 S2 값 7.300).
- DYF는 다시 계산하지 않았다.

κ 규칙이 필터 결과와 독립인지 확인하는 방법:
- "필터 결과를 보기 전에 규칙을 정했다"는 순서는 처음 결과가 한 커밋에 같이 들어가서(`ff49247`) 지금 증명할 수 없다.
- 확인할 수 있는 것은 규칙의 입력이다. `compute_kappa_rule.py`는 S2 입력(`rf_txn_B/C2_recal.csv`, `station_model_recal.csv`, `zone_table_recal.csv`)만 임시 폴더에 복사해 바꾸지 않은 `run_recal_ekf.py` S2를 다시 돌린다. 필터 함수는 부르지 않고, 필터 출력 파일은 읽지 않는다. 다시 계산한 잔차는 게시된 `drive_residuals_recal.csv`와 같다(48행, 최대 차이 9.6e-14).
- 결과 `kappa_rule.json`에 κ 값과 입력 SHA256을 적었고, 이 두 파일만 따로 커밋했다(`a07e1e4`). 그다음 커밋에서 `run_recal_ekf_kappa.py`가 κ를 이 JSON에서 읽는다.
- 다시 해보기: `python -I compute_kappa_rule.py <research/awpl_rxlevel_recal_mw_20261213> <stage> <out>`.
- κ를 JSON에서 읽도록 바꾼 뒤 필터를 다시 돌린 결과: 판정 파일과 S0 gate는 이전과 같고, summary 288행은 부동소수점 차이(최대 1.3e-12)만 있다.

입력 stage: 필터 코드 `fd350ad`, 주행 데이터 `b2438d9` (`data/b_c2_r13_20261211`, Git LFS), EQ5 `a5b3b7e`. 고정 해시(`recal_manifest.json`) 모두 일치. `sweep_txn.pkl`, `mapicp_*.pkl`은 `sweep.py`, `mapicp.py`로 다시 만들었다.

검증(`ekf_recal_kappa_s0_gate.csv`): 게시 R2 H0/H1/H2 6개 조건 차이 0. κ 고정(`config = fixed`)은 게시 S3 144행과 차이 0.

결과, R2 H2 M5 heading RMSE (seed 중앙값), NEW − CURRENT (`ekf_recal_kappa_judgement.txt`):

| 주행 | κ 고정 PRIMARY / SENS | κ 규칙 PRIMARY / SENS | run별 κ (민감도) PRIMARY |
|---|---|---|---|
| B | +2.18° / +2.20° | +1.38° / +1.40° | +1.26° |
| C2 | −1.29° / −1.14° | −1.26° / −1.12° | −1.31° |

- 판정은 그대로 "채택 안 함"(B > +0.5°).
- κ_s는 B 악화 2.18° 중 약 0.8°를 설명한다.
- box 시작에서는 B M5 PRIMARY가 −0.10°(κ 고정) / +0.41°(규칙)이다. lap1 +1.31° / +1.52°, lap2 −1.36° / −2.14°. 남은 악화는 B 초반 구간과 시작 조건에 몰려 있다(`ekf_recal_kappa_summary.csv`).

## 채택 판단을 나눠서 보면

- 측정 보정으로서: RT와의 차이가 station sweep 모든 zone(near RMSE 0.269 → 0.208)과 두 주행 전체(B 0.282 → 0.255, C2 near 0.267 → 0.230)에서 줄었다. 예외는 B near(0.154 → 0.165)이고, 원인은 위 port B −88 dBm 아래 구간이다. 줄어든 양은 남은 RT 차이(RMSE 0.26–0.33)에 비해 작다.
- 필터 성능으로서: 미리 정한 규칙(R2, H2, M5, NEW − CURRENT > +0.5°면 채택 안 함)으로 B가 +1.38°(κ 규칙)라 "채택 안 함" 그대로다.
- 그래서 기록은 "측정 보정으로 채택 가능, 필터 성능 개선의 근거는 아님"으로 나누고, port B −88 ~ −95 dBm 구간 곡선을 다시 확인한 뒤 필터 판정을 다시 보는 것이 맞다.
