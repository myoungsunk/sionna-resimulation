# RT vs 실측 비교, 안테나 교차편파 (2026-12-12 ~ 13)

기준 commit: `fd350ad` (`analysis/awpl-meas-ekf-bc2-20261211`). 이 폴더만 추가했고 기존 파일은 수정하지 않았다.
raw 데이터(VNA s2p, DWM1000 bench zip, rosbag, RT H_full)는 들어 있지 않다.

## vna_xpol/ — VNA 2x2 교차편파 (raw_data_0724)

- `vna_xpol_calibrate.py` → `out/vna_xpol_leakage.csv`
  - LoS reference(1350, 1800 mm), 직접파 ±1 ns gating, 6.24–6.74 GHz.
  - switch branch 위상은 Open 세션 반사로 보정(tag 편도 −4.4°, anchor 편도 −20°). Two_short 세션은 포트 하나의 반사 지점이 89/178 ps 달라 쓰지 않았다.
  - XPD 18.9/14.1 dB(1350 mm), 16.5/12.4 dB(1800 mm). 누설 b(anchor p20) 0.108∠113°, a(anchor p21) 0.194∠146° (1350 mm).
  - 반대칭 성분 (a−b)/2 = −0.06(실수) → 회전 약 3.3°. 두 거리에서 같다.
- `rt_sweep_xpol_emulation.py` → `out/rt_sweep_xpol_emulation.csv`
  - RT station sweep에 누설을 넣고 실측 station sweep과 비교(|dx| < 2 m, 14 station).
  - ψ0 평균 차이 3.0° → 1° 이내(맞는 조합), rms 5.8° → 4.8–5.0°. η는 0.89–0.98로 실측(near 0.78)을 설명하지 못한다.
  - 포트 극성에 따라 부호가 뒤집히므로 부호는 양쪽 모두 돌렸다. anchor 포트(p20/p21)는 구분되지 않는다.

## meastraj_rt_filter/ — 실측 궤적 RT 패키지(B, C2)를 v5 필터로

- `run_meastraj_filter.py` → `out/` (P01·R2 기준, MEAS/RT, pose-matched s 비교)
- `out_box/` 노란 박스 출발점 기준 재실행(B 전체·lap별, C2). 실행 코드는 저장하지 않았고 결과만 있다.
- `out_rot/` anchor 회전 에뮬레이션(δ = 0, 3, 8°). 결과만 있다.

## cross_code/ — 코드 교차 실행

- `x1_rt_in_meas_code.py` (RT 데이터 + 실측 코드), `x2_meas_in_rt_code.py` (실측 데이터 + RT 코드), 결과는 `out_x1/`, `out_x2/`.

## dwm1000_bench/

- `port_ratio_by_session.csv`: RF_LP_SELECTED_7_DATASETS_20261002의 세션별 포트 A/B 수신 전력(전체·first-path).

## 기타

- `RT_PLAN_MEASURED_TRAJECTORY_20261212.md`: 실측 궤적 RT 시뮬레이션 계획서.
