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
