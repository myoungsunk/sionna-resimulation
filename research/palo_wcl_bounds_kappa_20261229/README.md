# PALO | Heading bound, 공간 상관 기반 κ, Table I 재실행 | 2026-12-29

Paper 1(dual-LP heading observation)이 AWPL에서 scope 사유로 reject된 뒤, 재투고용 이론 근거를 준비하면서 돌린 분석의 입력, 코드, 결과다. 원고 파일은 고치지 않았다.

같은 날 올라온 `analysis/palo-wcl-theory-20261229`와는 별개의 세션에서 만든 패키지다. 두 패키지의 수치를 함께 쓰려면 κ 산출 규칙과 평가 창이 같은지 먼저 확인한다.

## 재실행

```sh
python -m pip install -r requirements.txt
python -X utf8 code/run_all.py
```

- 각 스크립트는 이 폴더 안의 파일만 읽는다.
- `run_all.py`는 11단계를 순서대로 돌리고 표준 출력을 `results/logs/`에 쓴다. 전체 약 11분.
- 검증한 환경은 Linux, Python 3.13.18. 난수를 쓰는 단계(s07, s08)는 seed를 고정했다.

## 단계와 결과 파일

| 단계 | 내용 | 결과 |
|---|---|---|
| s01 | Station sweep 반복 판독의 분산, 잡음 모델, station별 2ψ fit, 잡음 기준 heading bound | `s01_sweep_combos.csv`, `s01_station_fits.csv` |
| s02 | ε의 power 의존성, 고조파 성분, 잔차의 heading·공간 상관, campaign 간 재현성, 단일 측정 역산 오차와 bound 비교, 유효 K | `s02_effective_K.csv` |
| s03 | 30 cm 기준 공간 상관: sweep 대 주행 7건, 상관 길이 5가지 기준, Loop의 κ_s와 누적 bound | `s03_drive_correlation.csv` |
| s04 | 원고 Loop·Zigzag 입력: 경로 길이, 잔차 자기상관, 기준별 κ_s와 누적 bound, 공분산 전개 | `s04_route_bounds.csv` |
| s05 | Table I: 원고 κ 재현, κ_s만 교체, κ_s·κ_r 모두 교체. Fig. 6 시계열 | `s05_table1.csv`, `s05_Fig6_*.csv` |
| s06 | Update 간격 1~10배, 간격마다 κ 재계산. `--fixed`는 κ 고정(2, 4, 7, 10배) | `s06_update_interval_*.csv` |
| s07 | 분산·bound 식의 Monte Carlo 검산, (x₀, y₀, ψ₀) joint Fisher information | `s07_joint_fim.csv` |
| s08 | 2-안테나 위상차 baseline과의 비교: 닫힌 식, Monte Carlo, 보정 계수 | `s08_baseline_zones.csv` |
| s09 | 원고 식 (5) 검산, κ 닫힌 식, 한 번 반사 경로의 경로 차, +,−,+ 탐침 순서의 회전 오차 | `s09_eq5_check.csv` |
| s10 | Heading 후보 4개의 구분, 초기 heading offset에 대한 EKF 수렴 | `s10_candidates.csv`, `s10_initial_offset_capture.csv` |

## 고정한 설정

- 상관 모델: ρ = w·exp(−Δψ/Lψ)·exp(−d/Lx). s는 w 0.8014, Lψ 13.9762°, Lx 0.2276 m. Range는 w 0.7157, Lψ 12.6837°, Lx 0.4733 m. `kappa_fixed_paper_20261228`의 값을 그대로 썼다.
- κ는 각 궤적의 odometry 경로를 따라 합산한다. s는 100 lag, range는 50 lag(둘 다 약 30 s).
- Update 간격을 늘릴 때는 남은 update들에 같은 모델을 적용해 κ를 다시 계산한다(30 s 이내의 쌍).
- EKF는 `awpl_c6_range_error_20261217/code/ekf.py`를 수정 없이 쓴다. κ_s는 `COV['kappa_s']`로, κ_r은 `run(..., kr=)`로 준다.

## 주요 수치

모두 `results/logs/`의 해당 로그에서 확인할 수 있다.

| 항목 | 값 | 로그 |
|---|---|---|
| 경로 κ_s / κ_r | Loop 38.25 / 26.99, Zigzag 38.82 / 26.09 | s05 |
| Table I 제안 방법 (κ 모두 교체) | Loop 3.82° / 14.3 cm, Zigzag 2.19° / 12.3 cm | s05 |
| Table I DR + range (κ 모두 교체) | Loop 22.76° / 60.4 cm, Zigzag 5.64° / 21.1 cm | s05 |
| 원고 κ에서의 재현 | Loop 5.36° / 18.0 cm, Zigzag 2.03° / 11.0 cm | s05 |
| 반복 잡음의 표준편차(중앙값) | 0.070 | s01 |
| 식 (4) 잔차 RMS | 전체 0.219, nadir 구간 0.100, 2.25 m 밖 0.275 | s01, s02 |
| 인접 station(0.3 m) 잔차 상관 | 0.32 | s02, s03 |
| 주행 7건의 0.3 m 상관(합산) | 0.12 | s03 |
| 누적 heading offset bound | Loop 2.36°, Zigzag 1.41° | s04 |
| Joint heading bound (range + s) | Loop 2.08°, Zigzag 1.44° | s07 |

## 읽을 때 주의할 점

- 20개 초기값은 서로 다른 주행 20회가 아니다. 궤적당 실측 1회에 초기 pose만 바꾼 것이다.
- s의 잡음 모델에 쓴 합산 power는 pose 표의 `meas_A_dbm`, `meas_B_dbm`에서 왔고, 이 값은 bench 보정 전 기준으로 보인다. s 자체(`s_fp`)는 보정 후 값이다.
- ε은 상수가 아니다. 약한 포트의 power에 따라 0.13에서 0.31까지 변한다(s02). 포트별 판독 파일(`rf_probes_r5.csv`, LFS)을 받지 못해 ε과 noise floor를 분리하지 못했다.
- 유효 K는 식 (4) 잔차 전체를 multipath로 해석한 값이다. Heading 참값 오차와 campaign 간 재현성(약 0.10)이 섞여 있다.
- 0~30 cm 구간의 상관은 측정된 두 지점(같은 pose, 인접 station)을 지수 곡선으로 이은 가정이다. 주행 잔차와 비교한 결과는 s03에 있으나, 이는 평가 자료를 쓴 사후 확인이다.
- s04의 공분산 전개는 위치를 안다고 두었고 원고 EKF의 gyro 잡음 설정을 썼다. s update 없이 전개한 값이 실제 DR 오차보다 커서(Loop 25.7° 대 12.67°), 이 전개의 절댓값을 본문 근거로 쓰지 않는다.
- s08의 baseline 비교는 두 방식이 같은 K를 본다는 전제에 의존한다. Baseline의 위상 잡음과 소자 패턴은 실측이 아니다. 전제 검증용 RT 요청서가 `docs/`에 있다.
- s10의 수렴 판정(마지막 20% 구간의 중앙 오차 15° 이내)은 분석 중에 정한 기준이다. `ekf_off.py`는 `ekf.py`에서 초기 offset과 초기 공분산 인자를 바깥에서 줄 수 있게 한 줄만 바꾼 사본이다.
- s07, s08, s09의 일부는 닫힌 식과 모의실험이며 실측 검증이 아니다.

## 입력의 출처

`provenance.csv`에 파일별 출처 브랜치, commit, 경로, SHA-256이 있다.

- `inputs/Loop.npz`, `inputs/Zigzag.npz`: 원고 필터 입력. `analysis/awpl-c6-range-error-20261217`의 LFS 기록과 SHA-256이 일치한다.
- 이 폴더에서는 `.npz`를 LFS로 올리지 않는다(`.gitattributes`).

## 하지 않은 것

- 그림은 만들지 않았다.
- 원고와 기존 브랜치의 파일은 바꾸지 않았다.
- Office RT, 1 GHz 대역, 2-소자 tag의 RT는 요청서만 작성했다.
