# RX-level FP 재보정 결과 vs Sionna RT (2026-12-13)

재보정 후보(CURRENT / PRIMARY / SENS)의 s를 RT와 비교했다. 이 폴더만 추가했고 다른 파일은 바꾸지 않았다.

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
- 원인: B는 port A ≫ port B (near raw FP −84.5 / −90.5 dBm). −88 dBm 늘림 구간에 port A 100%, port B 31% (C2 100% / 95%). 재보정이 port A를 더 많이 올려 A − B 차가 줄어든다.
- port B FP 레벨 vs RT first-path corr: B 0.43, C2 0.84 (wideband 레벨 기준 0.50 / 0.89).

## κ_s 재설정 후 필터 재실행 (`run_recal_ekf_kappa.py`)

S3(`run_recal_ekf.py`, `d74370a`)를 바꾸지 않고 감싸서 κ_s만 보정별로 바꿨다. 나머지 설정은 S3와 같다(run_ekf5f variant A, ZUPT, NIS 10.83, DYF (1, 1.68, 1.27), R_rr, seed 10–29, R2·box 시작, M4/M5, H0/H1/H2/H2s).

κ_s 규칙(필터 결과를 보기 전에 고정, `fd350ad` run_v3.py·rs/common_rs.py와 같은 식):
- run별 ρ = 시간순 M5 잔차(s − h_s(truth x, yaw))의 lag-1 autocorr, κ_run = (1+ρ)/(1−ρ), κ_s = mean(κ_B, κ_C2).
- 각 보정의 s와 그 보정의 M5 계수 사용 = S2 `drive_residuals_recal.csv` (M5, zone all).
- PRIMARY 9.135, SENS 9.174. CURRENT는 게시값 7.309 유지(같은 식 S2 값 7.300).
- DYF는 다시 계산하지 않았다.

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
