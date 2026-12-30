# WCL 논문용 자료 목록 (2026-12-30)

저장소 `myoungsunk/sionna-resimulation`. 표기는 `브랜치 @ commit : 경로`.
"확인" 열: 재계산 = 이 대화에서 다시 계산함, 대조 = 저장값과 일치 확인, 미확인 = 저장값을 그대로 인용.

## A. 본문에 쓰는 자료 (근본 체인 6고리)

| 고리 | 자료 | 위치 | 확인 |
|---|---|---|---|
| 1 | 공통 회전 개념도 | `analysis/palo-wcl-core-chain-20261230 : research/palo_wcl_core_chain_20261230/figures/fig1_common_rotation.png` | 개념도 |
| 2 | 제외 위치 RMSE (0.307 / 0.264 / 0.247) | `analysis/palo-wcl-theory-20261229 @ 7aaa809 : research/palo_wcl_theory_20261229/tables/s6_factor_summary.csv` | 미확인 |
| 2 | 위치 평균만의 RMSE (0.627), station 계수 | 같은 패키지 `tables/`, `input/replay.zip` 안 `c6/calibration/stations_22.csv` | 대조 |
| 2, 5 | Station 응답과 축 그림 | `…core_chain_20261230/figures/fig2_station_response.png`, `results/fig2_station_axis_values.csv` | 재계산 |
| 3 | 감도식, 필요충분조건, 유한 회전식의 유도 검토 | `analysis/palo-rt-baseline-pdoa-ekf-20261229 @ 2a6f31a : research/palo_rt_baseline_pdoa_ekf_20261229/docs/formalization_review_20261229.md` | 손 유도 확인 |
| 4 | 주행 8건의 β 추정 | 같은 패키지 `results/measured_axis_bearing_slope_by_recording.csv`, `…_sensitivity.csv`, `ADDENDUM_axis_bearing.md` | 재계산 |
| 4 | RT 같은 반경 쌍 | 같은 패키지 `results/closed_form_axis_vs_rt_p3_pairs.csv`, `rotation_information_p3_pairs.csv` | 재계산 |
| 4 | β와 RT secant 그림 | `…core_chain_20261230/figures/fig3_axis_bearing.png` | 재계산 |
| 6 | 기록별 heading RMSE | `analysis/palo-wcl-theory-20261229 @ 7aaa809 : …/briefing/paired_by_recording.csv` | 미확인 |
| 6 | Tracking 그림 | `…core_chain_20261230/figures/fig4_tracking.png`, `results/fig4_tracking_values.csv` | 값은 미확인 |

## B. 입력 자료

| 자료 | 위치 |
|---|---|
| 주행 8건 replay 입력, station 계수, 필터 코드 | `analysis/palo-wcl-theory-20261229 @ 7aaa809 : …/input/replay.zip` |
| RT 이상 격자 6세트 (P1, P2a, P2b, P3, Office, P1_1GHz) | `data/f6-baseline-compare-rt-20261229 @ 68ba23e : data/F6_BASELINE_COMPARE_RT_20261229/Ideal/` |
| RT 실측 좌표 세트 (A, B, B_co, C) | `data/f6-baseline-compare-rt-20261229 @ ffe3a26 : …/P1_R5/` |
| 원고 필터 입력 (Loop, Zigzag), 측정 sweep 표 | `analysis/palo-wcl-bounds-kappa-20261229 @ 54a6f2d : research/palo_wcl_bounds_kappa_20261229/` |

## C. 리비전용 예비 (본문 제외)

| 예상 지적 | 자료 | 위치 |
|---|---|---|
| 잔차가 큰데 모델이 맞는가 | 저차 조화 추가 시 감소량, 잔차/잡음 비 | `palo_wcl_theory_20261229/tables/`, 이 패키지 `results/pattern_closed_form_*_by_zone.csv` |
| 왜 패턴으로 모델링하지 않는가 | 패턴 closed form 시험 | 이 패키지 `results/pattern_closed_form_vs_rt_and_measured_by_zone.csv`, `…_by_sweep.csv` |
| RT와 실측이 얼마나 맞는가 | 잔차 상관, 조화별 비교 | `palo_rt_baseline_pdoa_ekf_20261229/results/rt_vs_measured_residual.csv`, `rt_vs_measured_harmonics.csv` |
| 정보량과 bound | K-factor 닫힌 식, joint FIM, 누적 bound | `palo_wcl_bounds_kappa_20261229/` (README 참조) |
| 상관 길이와 분산 배율 | 고정 상관 모델, 갱신 간격별 κ | `palo_wcl_bounds_kappa_20261229/` |
| 위상차 방식과의 비교 | PDoA 필터, 요소 오차별 비교 | `palo_rt_baseline_pdoa_ekf_20261229/results/pdoa_ekf_table.csv`, `pdoa_ekf_observability.csv`, `rt_p1r5_A_vs_B_error_budget.csv` |
| β의 기록 간 차이 | 반경·모델별 민감도 | `…/results/measured_axis_bearing_slope_sensitivity.csv` |
| 축이 고정되는 이유 | Ludwig-3 쌍과 dipole 대비 | `…/results/closed_form_axis_vs_rt_p3_locations.csv`, `closed_form_axis_model_fit_to_rt_los.csv` |
| First-path 섭동과 축 정의 | 두 정의의 비교, 1차 섭동식 | `…/results/stokes_axis_shift_definitions.csv`, `ADDENDUM_stokes_model.md` |
| 다른 환경·대역 | Office, 1 GHz, 2 cm 간격 | `…/results/rt_ideal_per_station.csv`, `rt_ideal_2cm_correlation.csv`, `ADDENDUM_ideal_grid.md` |
| 초기 회전에서 복귀하는가 | 10°/20°/45° 초기값 | `…/results/pdoa_ekf_observability.csv` |

## D. 원고에 쓰기 전에 필요한 일

1. 고리 6의 heading RMSE를 독립적으로 재현한다.
2. 참고문헌의 서지를 원문에서 확인한다. Riz 등, Ibrahim 등은 내용을 확인했고, Bae·Jang은 제목과 게재지만 확인했다. 나머지는 확인하지 않았다.
3. Cao 등 (arXiv 2005.10648, 단일 anchor와 heading 측정의 observability)을 인용에 추가한다.
4. Acknowledgment의 AI 사용 문구를 실제 사용 범위에 맞춘다.
