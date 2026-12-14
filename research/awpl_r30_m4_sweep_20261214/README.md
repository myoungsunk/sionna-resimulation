# R30 주행 EKF: DYF 제거 기준선, station 수, κ_s 출처, sweep 잔차 분해, Schmidt–Kalman (2026-12-14)

필터 코드는 `research/awpl_meas_ekf_bc2_20261211` (fd350ad, `run_v4.py`, `ekf_v2.py`, `model.py`)를 고치지 않고 썼다.
바꾼 것은 `short_routes/route_start_times.csv` 하나다. R30 6개 주행의 시작 행을 넣은 판이 `inputs/route_start_times_r30.csv`, 원본이 `inputs/route_start_times_fd350ad.csv`다.

- 데이터: B, C2는 `data/b_c2_r13_20261211`, R30 6개 주행은 `origin/data/r30-rf-raw-20261213`, station sweep과 eq5는 fd350ad와 같다.
- 스크립트의 `/home/user/work/...` 경로는 실행한 작업 컨테이너의 폴더다. `runners/*.sh`가 환경 변수를 정한다.
- 공통 설정: 데이터 시작점(P01, t0 = max(첫 거래 시각, 첫 GT 시각) − 0.5 s). 이전 판에 "R2(실제 주행 시작)"라고 쓴 것은 잘못된 표기다. 시드 10–29의 중앙값, NIS gate 10.83, mirror seed는 |eh| > 30°인 시간이 10%를 넘는 시드다.
- 거리는 포트 A만 쓴다(v4와 같음). H0 = DR, H1 = DR + 거리, H2 = DR + 거리 + s.

## 1. PDF(v4) 설정 재현과 변형 (`scripts/run_v4_r30.py`, `scripts/run_var_r30.py`)

- `out/per_run/ekf_v4pdf_<run>.csv`: PDF 설정 그대로.
- `out/per_run/ekf_var_<run>.csv`, `out/var_table.csv`: κ_s=1, DYF=1, 시작 P01, 포트 A+B(B 오프셋 0.0263 m), 강한 포트.
- `scripts/an/`: 좌표계 확인(진행 방향 = truth yaw, ψ 부호), 포트별 거리 잔차(`out/legs_drive.csv`), DYF 구성 확인.

## 2. DYF 제거 기준선 (DYF=1)

`out/table1_v4_dyf1.csv`. H2 M4 heading RMSE(°): B 5.22, C2 3.27, b_loop3 3.05, b_seam055 3.86, c2a 5.16, c2s 5.47, c2t 4.29, c2orig 2.90.

## 3. station 수와 κ_s 출처 (`scripts/r9/`)

- 부분집합: S26, P22(겹치는 4쌍 병합), T2(11), T3(7), T4(5), LUT5. 계수, b0/b1, R_ss, R_rr를 모두 부분집합 안에서 LOSO로 다시 구한다(`sub.py`).
- gate(`out/logs/gate9.txt`): S26이 기준선의 ZS, R_rr, b0/b1을 그대로 재현한다.
- κ_s: sweep 정지 자세 lag-1 ρ 0.7728 → 7.803. 검증에 안 쓴 5개 주행 ρ 0.8475 → 12.119.
- 결과 `out/ekf_r9_all.csv`. H2 M4 8개 주행 평균 heading: S26 4.15, P22 4.22, T2 4.59, T3 4.57, T4 5.47, LUT5 5.63. κ 출처 sweep 4.16, held-out 4.33.

## 4. sweep 잔차 분해와 Schmidt–Kalman consider bias

- 분해(`decomp.py`, `skf_stats.py`, `lx.py`, 로그 `out/logs/`): near/mid/far 분산. station bias 0.0091/0.0011/0.0017, ψ 의존 0.0372/0.0503/0.0791, 거래당 잡음 0.0139/0.0120/0.0243. Lx 0.21 m, Lψ 12.5°.
- `skf.py`: run_ekf2 H2에 consider 공분산 Pxu를 더한 판. gate(`out/logs/gate_skf.txt`): B=0이면 run_ekf2와 시드별 heading 차이 최대 1.2e-14.
- 결과 `out/ekf_skf_all.csv`. H2 8개 주행 평균 heading M4/M5: v4(주행별 κ) 4.15/4.11, κ=1 5.59/6.56, κ_sweep 4.16/4.13, SKF 5.73/5.77, SKF L×0.5 5.16/5.84, L×2 6.78/6.91, SKF 계획안 6.04/5.64. s NIS: v4 0.12, SKF 0.96. NEES(위치+heading, 3자유도) M4: v4 25.6, SKF 26.4. mirror seed는 모든 arm에서 0.

## 5. near/mid/far station 선택 설계 (EKF 실행 안 함)

`scripts/r9/design.py`, `out/logs/design.txt`: 후보 station 배치마다 빠진 station에서의 s 예측 RMS와 집합 안 LOSO R_ss. `zfrac.py`, `out/logs/zfrac.txt`: 주행별 구간 비율과 dx 범위.
