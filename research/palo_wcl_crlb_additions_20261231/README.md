# PALO | WCL 재투고용 추가 검증: common rotation, heading CRLB | 2026-12-31

AWPL 원고(ver.3.8)에 더할 이론 근거를 계산한 코드, 입력, 결과다. 원고 파일은 고치지 않았고 그림은 만들지 않았다.

## 재실행

```sh
python -m pip install -r requirements.txt
python -X utf8 code/run_all.py
```

같은 브랜치의 `research/palo_wcl_bounds_kappa_20261229`(보정 계수, Loop·Zigzag 입력, 상관 모델)와 `research/palo_rt_baseline_pdoa_ekf_20261229`(RT 정차점별 결과)를 읽는다. 전체 약 10초. 난수를 쓰지 않는다.

## 내용

| 코드 | 내용 | 결과 |
|---|---|---|
| 01 | nadir에서 s 1회 측정의 heading CRLB(RT 응답 + 실측 잡음)와 실측 오차 | `nadir_crlb.csv` |
| 02 | 모델 오차가 Gaussian에 가까운지 확인. 크기는 항상 다른 위치에서 구함 | `gaussian_check.csv` |
| 03 | Loop·Zigzag 시작 pose의 Fisher information rank, 상관된 Gaussian 모델 오차를 넣은 CRLB, 주행 8건의 실제 잔차가 만드는 heading 치우침 | `rank_check.csv`, `trajectory_crlb.csv`, `drive_offset_check.csv` |
| 04 | 원고에는 쓰지 않음. 세 계수 보간과 측정 곡선 보간의 비교, 다른 위치에서 예측한 heading 오차 | `interpolation_comparison.csv`, `heldout_heading_error.csv` |

## 주요 수치

| 항목 | 값 |
|---|---|
| nadir CRLB (RT 응답 / 실측 contrast) | 2.19° / 2.31° |
| nadir 실측 오차 (잡음 부분 / 전체) | 2.25° / 3.82° |
| Fisher information rank | 거리만 2, 거리 + s 3 (두 궤적 모두) |
| 시작 heading CRLB, 잡음만 | Loop 0.12°, Zigzag 0.07° |
| 시작 heading CRLB, 상관된 Gaussian 모델 오차 | Loop 2.33°, Zigzag 1.41° |
| EKF heading RMSE (κ_s, κ_r 교체 후) | Loop 3.82°, Zigzag 2.19° |
| 주행 8건의 치우침 / CRLB, RMS | 0.72 (독립으로 두면 5.02) |

## 읽을 때 주의할 점

- nadir 값은 |sin 2(ψ − ψ₀)| ≥ 0.7인 heading 16개, 479회 판독의 RMS다.
- 궤적 CRLB는 시작 pose의 한계이고 상대 이동을 정확히 안다고 둔 값이다. EKF RMSE는 주행 전체의 값이므로 정의가 다르다.
- 모델 오차는 Gaussian보다 꼬리가 두껍다. 중심선에서 한 위치를 뺀 시험은 ±1σ 73.4%, ±1.96σ 93.7%, 초과 첨도 3.0이다.
- 상관 모델은 정지 측정에서 정한 2026-12-28 고정값이다. 0~30 cm 구간은 지수 감쇠로 이은 가정이다.
- `b_loop3_rf`는 Loop와 같은 주행 기록(구간만 더 김)이어서 03의 비교에서 뺐다. 남은 8건에도 비슷한 경로가 있어 서로 독립이라고 볼 수 없다.
- 04의 중심선 밖 35곳 중 5곳은 보정 구간의 바깥이다.
