# 추가분 | 편파 coherency matrix 모델의 검산 | 2026-12-29

`README.md`, `ADDENDUM_ideal_grid.md`에 이어지는 추가분이다. 기록은 `analysis_record_stokes_model.ipynb`, 검토 메모는 `docs/formalization_review_20261229.md`에 있다.

| 절 | 내용 | 결과 파일 |
|---|---|---|
| 1 | 합 전력의 heading 불변성과 offset, 대역 평균 전력의 η를 LoS와 multipath의 Stokes 합으로 예측, first path 축 이동을 1/(2√K)와 비교 | `results/stokes_model_vs_rt.csv`, `results/stokes_model_vs_measured.csv` |
| 2 | 축의 두 정의(전력차 기반, 정규화된 s 기반) 비교, 1차 섭동식 검산, P3의 같은 반경 station 쌍으로 공통 회전 비교 | `results/stokes_axis_shift_definitions.csv`, `results/rotation_information_p3_pairs.csv` |

## 주요 결과

- LoS만으로도 두 포트 전력의 합이 heading에 따라 0.4~3.5 dB 변하고 offset이 0.02~0.04다(이상 포트라면 둘 다 0).
- 대역 평균 전력의 η: Stokes 합 예측의 평균 오차 0.017(복도), 0.012(Office), 0.007(1 GHz). Multipath를 무편파로 두면 0.046, 0.019, 0.043.
- First path 축 이동의 rms를 1/(2√K)와 비교한 비는 정의에 따라 다르다. 전력차 기반 1.03 / 1.10 / 0.94, 원고의 관측량인 정규화된 s 기반 0.70 / 0.70 / 0.80.
- 1차 섭동식은 정규화된 s 기반 축 이동을 rmse 0.042° / 0.027° / 0.0015°, 상관 0.9986 이상으로 재현한다.
- P3의 20개 쌍에서 ∂ψ₀/∂φ는 −0.14 ~ +0.17(평균 −0.006)이고, 공통 회전 시의 응답 차이는 heading만 돌릴 때의 0.83 ~ 1.16배다. 닫힌 식과 수치가 일치한다.
- Heading에 따라 검출 tap이 달라지는 station이 세트별로 7~11개(21개 중) 있다.

## 읽을 때 주의할 점

- 1절은 축을 전력차 기반으로 구했다. 원고의 관측량에 대한 검증으로 읽으면 안 된다.
- 1차 섭동식의 검산은 같은 RT의 LoS와 multipath 성분을 넣은 것이라, 모르는 채널에 대한 예측 정확도가 아니다.
- 대역 평균 전력의 축 이동 한계식은 교차항이 있는 실제 채널에서 성립하지 않는다(복도 13/21, Office 11/21 station이 초과).
- `stokes_model_vs_measured.csv`는 bench 보정 전 포트 전력을 fit한 것이고 일부 station에서 η가 1을 넘는다. 합 전력 변동 열만 참고용으로 쓴다.
- P3 비교는 유한한 회전각(11~90°)에 대한 것이다. 미소 회전의 미분을 직접 검증한 것은 아니다.
