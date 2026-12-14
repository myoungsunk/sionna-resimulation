# R30 주행 EKF 후속: 재보정, station 부분집합 위치 정확도, 자이로 바이어스, ζ 진단, 궤적, station 영향도 (2026-12-14)

`research/awpl_r30_m4_sweep_20261214`(a676f5d63)에 이어지는 결과다. 필터 코드는 `research/awpl_meas_ekf_bc2_20261211`(fd350ad)를 고치지 않고 썼고, 시작 행 표는 a676f5d63의 `inputs/route_start_times_r30.csv`와 같다.

- 기준선: S26(26개 station), DYF 끔, κ_s 7.80(sweep 정지 자세 lag-1 ρ 0.773), CURRENT 보정, H2 = DR + 거리(포트 A) + s, 모델 M4.
- 공통 설정: 데이터 시작점(P01, t0 = max(첫 거래 시각, 첫 GT 시각) − 0.5 s). 이전 판에 "R2(실제 주행 시작)"라고 쓴 것은 잘못된 표기다. 시드 10–29 중앙값, NIS gate 10.83. mirror seed는 |eh| > 30°인 시간이 10%를 넘는 시드다.
- 논문 기준 주행은 **b_loop3과 C2**다. 표와 그림에서 이 두 주행을 따로 표시했다.
- 스크립트의 `/home/user/work/...`는 실행한 작업 컨테이너의 폴더다. 환경 변수는 `runners/*.sh`가 정한다.

## 1. R_ss와 κ_s

R_ss(z) = κ_s (σ²_LOSO(z) + σ_p²). σ_LOSO(z)는 sweep 모델의 leave-one-station-out 자세 단위 잔차 RMS, σ_p = 0.0906은 정지 sweep의 거래당 잡음, κ_s는 정지 잔차의 lag-1 상관을 반영한 거래당 분산 확대다. Table I의 √R_ss는 κ_s 적용 전 값이다(`out/recal/sweep_cal_summary.csv`에 전후 값 모두 있음).

## 2. 수신 전력 보정 CURRENT / PRIMARY / SENS (`scripts/rc/`)

- CURRENT: fp > −88 dBm이면 fp + 2.3334·(fp + 88). PRIMARY, SENS는 1.04 m bench 곡선(보드 한 쌍)에서 raw FP와 RX로 만든 곡선이고, SENS는 무릎이 더 이르고 완만하다.
- `drive_s.py`: 주행 거래별 s를 세 보정으로 다시 계산(`out/recal/per_run/s_<run>.csv`, gate `out/recal/drive_gate.csv`). CURRENT는 기존 csv와 8개 주행 모두 차이 0.
- `sweep_cal.py`: 보정별 station 모델, ZS, σ_p, κ(`out/recal/sweep_cal_summary.csv`). CURRENT는 오늘 값을 1e-17까지 재현한다.
- `run_rc.py`: 8개 주행 EKF(`out/recal/ekf_rc_all.csv`).
  - σ_p: 0.0906 / 0.0701 / 0.0676, κ: 7.80 / 8.76 / 8.76.
  - H2 M4 평균 heading: 4.15 / 4.00 / 3.83°, H2 M5: 4.13 / 4.09 / 4.01°.
  - xy: 18.4 / 18.4 / 18.3 cm, NEES: 25.8 / 26.2 / 25.4, mirror 0.
  - B 경로 계열은 나빠지고 C2 계열은 좋아진다.
- `portchk.py`(`out/recal/portchk.csv`): B 경로 near 구간에서 포트 A는 항상 −88 dBm 위(중앙값 −76), 포트 B는 25–33%만 위(중앙값 −90). C2 계열은 두 포트 모두 약 90%가 위.

## 3. station 부분집합의 위치 정확도 (`scripts/r9/run_z.py`, `run_zk.py`, `scripts/rc/run_z2.py`)

`out/station_subset/`. H2 M4 8개 주행 평균.

| 집합 | xy (cm) | NEES | 거리 NIS |
|---|---|---|---|
| S26 | 18.4 | 25.8 | 0.55 |
| Z13 | 20.0 | 28.2 | 0.55 |
| Z11 | 20.6 | 28.7 | 0.59 |
| Z9 | 20.3 | 27.4 | 0.57 |

station을 줄이면 heading뿐 아니라 위치 정확도도 1.6–2.2 cm 떨어진다.

## 4. 자이로 바이어스 (`scripts/rc/gyro*.py`, `out/gyro/`)

- /imu 자이로는 |ω| < 0.244°/s에서 0을 낸다(양자 0.061°/s). 정지 표본의 67–73%가 정확히 0이다(`gyro_deadband_asym.csv`).
- GT 구간 오프셋: B −0.016, b_loop3 −0.021°/s, 나머지 +0.026 ~ +0.035°/s. 스케일 −0.6 ~ −1.1%(모든 주행).
- 주행 안 추세는 10분당 0.02°/s 이하로 잡음 수준이다. 필터 b_g 끝값은 GT 오프셋에 가깝고, 중간 이탈은 최대 0.11°/s.
- 결론: random walk 모델은 유지한다. 빠진 것은 스케일과 deadband다.

## 5. DR(H0) 오차 분해 (`scripts/zeta/h0dec.py`, `out/zeta/h0dec.csv`)

주행 끝 heading 오차 E = deadband + 오프셋 + 스케일.
- B −10.9° (−2.6, +0.8, −8.6)
- b_loop3 −25.2° (−8.9, +13.5, −30.3)
- C2 +11.8° (+4.3, +7.4, +0.4)

한 방향으로 도는 루프는 순회전량에 비례해 스케일 오차가 쌓인다.

## 6. ζ 잔차 진단 (`scripts/zeta/`, `out/zeta/`)

- `rec.py`로 시드별 궤적·사전·갱신을 기록(rec_*.pkl은 165 MB라 올리지 않음), `zeta.py`로 1 m / 2 m 창별 ζ₁(휠–IMU, R30만), ζ₂(s 잔차), ζ₃(거리 잔차)를 계산(`zeta_windows.csv`).
- 라벨: |e| > 3σ̂, |e| > 6°. 경보: robust z > 3. 결과 `zeta_detect.csv`.
- 기존 검사는 감지율과 오경보율이 비슷하다(17–35% vs 19–32%).
- ζ₂만 정보가 있다(AUC 0.57–0.70). 2 m, 6° 기준 Pd 11.5%, Pfa 0.7%. 기존 검사가 놓친 창에서 새 Pd 17.7%, 새 Pfa 1.0%.
- ζ₁(AUC 0.36–0.51)과 ζ₃(0.41–0.50)는 정보가 없다.

## 7. 시스템 계산 궤적 (`scripts/zeta/plot.py`, `figures/traj_*.png`)

H0/H1/H2가 계산한 궤적과 GT. 시드는 중앙값에 가장 가까운 것(`out/zeta/traj_seed.csv`). C2 계열에서 H2는 y 방향으로 0.2–0.3 m 어긋난다.

## 8. station 영향도 (`scripts/st/`, `out/station_influence/`, `figures/station_influence.png`)

26개 station을 하나씩 빼고 계수, b0/b1, R_ss, R_rr, κ_s를 다시 구한 뒤 8개 주행 H2 M4 EKF를 돌렸다(`run_loso.py`, 결과 `station_drop_ekf_all.csv`, 요약 `station_influence.csv`). `st_loso_resid.py`는 station별 sweep LOSO 잔차(`station_sweep_loso.csv`).

S26 기준선 heading(°) / xy(cm): b_loop3 3.03 / 13.5, C2 3.20 / 16.5, B 5.15 / 14.1, b_seam055 3.89 / 14.1, c2a 5.22 / 24.1, c2orig 2.90 / 21.8, c2s 5.54 / 23.0, c2t 4.31 / 19.7.

- station 하나를 빼면 8개 주행 평균 heading이 −0.19 ~ +0.23° 바뀐다.
- 가장 큰 증가는 앵커 바로 아래(dx 0) P012/P001: 평균 +0.23°, 최대 +0.90°, NEES +2.5.
- 논문 주행 기준: b_loop3은 P011(dx −0.29) +0.35°, C2는 P011 +0.63°, P009(dx −0.90) +0.44°.
- dx > 2.4 m인 먼 station은 거의 영향이 없다(|Δ| < 0.02°).
- 빼면 오히려 좋아지는 station도 있다: P013/P006 −0.19°, P013/P003 −0.17°, P008 −0.16°.
- Δxy 평균 −0.5 ~ +0.4 cm. b_loop3 최대 +1.39 cm(P009), C2 최대 +1.11 cm(P011). mirror는 모두 0.
- sweep LOSO s RMS는 dx +0.3 근처에서 가장 작고(0.15) 양 끝에서 가장 크다(0.31–0.33). 거리 LOSO RMS는 near 10.5 cm, far 쪽 최대 25 cm.
- 결론: station 하나는 대체 가능하다. 여러 개를 함께 빼면(3장의 Z 집합) +0.6–1.0°가 된다.

## 9. 논문 주행 C2의 완주 여부

`data/b_c2_r13_20261211` README: C2는 계획 99단계 중 17단계에서 안전 정지했다. 그래도 GT 구간은 426 s, 경로 7.6 m, 앵커 기준 dx −3.34 ~ +2.54 m로 한 번에 전체 dx 범위를 지난다. c2t는 377 s, 5.9 m, dx −3.32 ~ +1.11 m로 먼 + 쪽에 닿지 않는다. b_loop3은 1494 s, 31.0 m, dx −3.33 ~ +2.02 m.

## 논문 고정 데이터

논문에 쓰는 최종 기준선(보정 PRIMARY, 박스 시작)은 `research/awpl_paper1_fixed_20261214`에 있다. 이 폴더의 값은 CURRENT 보정과 P01 시작 기준이다.
