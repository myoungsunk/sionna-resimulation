# ④ Power-only(dual-LP) 방식의 calibration 비용과 앵커 설치 비용 손익분기 (2026-12-21)

질문: dual-LP 앵커 하나(DR + 1 Range + Dual-LP)가 range 앵커 여러 개(DR + k Range)를 대신할 때, station sweep·편파축 정렬·로봇 추가 하드웨어 비용을 감안해도 싼 조건은 무엇인가.

## 결론 (기준값 기준, 아래 가정에 의존)

1. **비용을 좌우하는 것은 로봇 하드웨어가 아니라 sweep 노동과 재보정 횟수다.** 로봇 1대 추가 부품은 약 21.6 USD(SPDT switch + U.FL cable + 조립)로, 설치 앵커 1개(약 1,099 USD)의 2%다. 로봇 대수는 k_eq가 1에 가까울 때만 결정 변수가 된다.
2. **지금처럼 sweep 하면(26 station × 36 heading, 사람이 지켜봄) 앵커 1개를 쓰는 데 sweep 13.9 h가 든다.** 매년 다시 하면 5년 비용 4,594 USD로, dual-LP 앵커 하나가 range 앵커 5.3개 이상을 대신해야 본전이다(k* = 5.28). 첫 sweep만 하면 k_eq = 2에서 215 USD 이득.
3. **줄인 sweep은 정확도를 조금 잃고 비용을 크게 줄인다.** 측정 EKF 결과(8 주행 평균 H2 heading)로 S26 4.15° → T3(7 station) 4.57° → T4(5 station) 5.47°, DR만 9.93°. T3 × 36 heading은 4.1 h, k* = 2.33. heading을 9개로 줄이면(EKF 미실행, static 근거만) 1.7 h, k* = 1.61.
4. **power-only가 경제적으로 유효한 조건(k_eq = 2, 로봇 5대/앵커, 5년)**: sweep 1회 비용이 약 160 USD 이하이고 재보정이 연 1회 이하일 때. 표로는 `out/validity_conditions.csv` — T4 × 36은 연 0.98회, T3 × 9는 연 1.94회까지 재보정해도 이득. 무인·빠른 cycle이면 거의 항상 이득.
5. **앵커당 유효 면적은 아직 측정 범위가 한계다.** 측정은 앵커에서 수평 3.3 m(앙각 22°)까지만 있고, 먼 구간(|dx| ≥ 2.4 m)의 pose당 heading σ는 19°로 가까운 구간(8–9°)의 약 2배다. 천장 높이에 비례해 넓어진다고 가정하면(앙각 22° 한계 유지) 앵커–tag 높이차 2.5 m에서 반경 6.2 m. 이 가정은 검증되지 않았다.

## 모델 (`scripts/breakeven.py`)

dual-LP 앵커 1개(= coverage cell 1개), horizon Y 동안:

```
C_A     = c_anchor_hw + c_install + t_commission_h * w_labor           설치 앵커 1개 (두 방식 공통)
T_sweep = t_setup_h + n_st * n_yaw * t_pose_s/3600 + (n_st - 1) * t_move_s/3600
C_sweep = T_sweep * (f_sup * w_labor + w_robot)
C_cal   = t_align_h * w_labor + C_sweep * (1 + f_recal_per_year * Y)
C_r     = c_switch + c_cable + c_ant2 + c_pcb_asm                       로봇 1대 추가 (option S)
dC      = (k_eq - 1) * C_A - C_cal - rho * C_r                          > 0 이면 dual-LP가 쌈
rho*    = ((k_eq - 1) * C_A - C_cal) / C_r                              손익분기 로봇 수 (앵커당)
k*      = 1 + (C_cal + rho * C_r) / C_A                                 dual-LP 앵커 1개가 대신해야 할 range 앵커 수
```

- k_eq는 ③의 결과(같은 면적·같은 정확도에서 range 앵커 몇 개와 같은가)를 넣는 자리다. 지금은 변수로 1–4를 훑는다.
- commissioning(앵커 위치 측량·검증)은 두 방식 모두 앵커마다 들어간다. sweep과 정렬만 dual-LP 고유 비용이다.
- 편파축 정렬: 식 (5)에서 ψ₀ = ψₐ − (δ₊ + δ₋)/2이므로 앵커가 δ 돌아가면 heading bias가 같은 크기로 생긴다. sweep을 하면 ψ₀를 station마다 다시 맞추므로 정렬은 대략이면 되고, sweep 없이 모델을 옮길 때(CAL_NONE)는 정렬 오차가 그대로 heading 오차가 된다. 그래서 정렬 비용 자체(15분 가정)보다 "sweep을 생략할 수 있는가"가 중요하다.

## 입력 값과 출처 (`inputs/params.csv`)

| 항목 | 기준값 | 범위 | 상태 | 출처 |
|---|---|---|---|---|
| SPDT switch | 13.85 USD | 12.88–20.77 | PUBLIC | HMC1118 (9 kHz–13 GHz), findchips: Newark 250개 13.85, 1개 20.77, Verical 12.88 (2026-12-21). SKY13588은 6 GHz까지라 ch5(6.5 GHz)에 못 씀 |
| 두 번째 포트 cable | 2.73 USD | 2.73–5.73 | PUBLIC | Hirose U.FL-2LP-066J1-A, findchips (Unikey) |
| 두 번째 안테나 | 0 | 0–4.61 | ASSUMED/PUBLIC | dual-port patch면 0. 별도 칩 안테나면 Taoglas UWC.01 Newark 1개 4.61 |
| PCB·조립 추가 | 5 USD | 2–15 | ASSUMED | |
| (option T) 두 번째 transceiver | 19.42 USD | 17.55–27.42 | PUBLIC | DWM3000TR13, findchips: Newark 100개 19.42, 250개 17.55, 1개 27.42 |
| 앵커 하드웨어 | 579 USD | 80–1,000 | PUBLIC + ASSUMED | RobotShop UbiTrack indoor anchor A1 (PoE). Pozyx 4 anchor + 6 tag kit 4,970 USD부터(분리 가격 없음) |
| 앵커 설치 | 500 USD | 50–1,000 | PUBLIC(전언) + ASSUMED | Qorvo forum: 미국에서 전원 tap + socket 약 500 USD(전언). Pozyx: 하루 15–20개 설치, PoE 5개 daisy chain |
| commissioning | 0.4 h/앵커 | 0.2–1.0 | PUBLIC | Pozyx FAQ: 앵커 100개에 약 5일 |
| pose 1개 cycle | 45.6 s | 15–47 | MEASURED | R5 sweep(12-04~06): station 중앙값 27.36분 / 36 heading. RF capture 9.87 s, 나머지는 회전·정렬 |
| station 이동 | 220 s | 30–264 | MEASURED | station 간 간격 중앙값 264 s − pose cycle 44.6 s |
| 감독 비율 f_sup | 1.0 | 0.1–1.0 | ASSUMED | R5는 재시도·캠페인 재시작이 있어 사람이 지켜봤다고 봄 |
| 정렬 시간 | 0.25 h | 0.1–0.5 | ASSUMED | |
| sweep 준비 | 0.5 h | 0.25–1 | ASSUMED | |
| 인건비 | 50 USD/h | 25–100 | **MSK 입력 필요** | |
| 로봇 기회비용 | 5 USD/h | 0–20 | ASSUMED | |
| 재보정 횟수 | 연 1회 | 0–4 | **MSK 입력 필요** | |
| 기간 | 5년 | 3–10 | **MSK 입력 필요** | |
| 로봇 수 / dual-LP 앵커 | 5 | 1–50 | **MSK 입력 필요** | |
| k_eq | 2 | 1–4 | **③ 결과** | |

## Sweep 소요 시간 실측 (`out/sweep_timing_summary.csv`)

R5 station sweep 원본(branch `data/cir-r5-sweep-20261214`, zip sha256 e0dfe034…)의 각 `tag_raw.rfb5` JSON에서 `boot`, `tx_start_us`, `esp_us`만 정규식으로 읽었다(vendor 코드 실행 안 함, `scripts/sweep_timing.py`).

- 1,018 pose 중 COMPLETE 80%(PARTIAL 158, RF_UNCONFIRMED 44).
- pose 1개: RF capture 9.87 s(RESULT 30개), 시작–시작 cycle 중앙값 44.6 s(IQR 42.7–46.7).
- 36 heading station 1개: 중앙값 27.4분(26.2–31.1, 25 station).
- station 변경: 264 s.
- S26 전체를 한 번에 하면 약 13.9 h(실제로는 3일, 6 캠페인).
- 참고: LiDAR만 쓰는 trackA TEACH(18 station × 5 heading, RF 없음)는 21.2분.

## 그림

| 파일 | 내용 |
|---|---|
| `figs/sweep_time_vs_heading.png` | sweep 시간(앵커당) 대 측정 EKF heading RMSE. 점선은 EKF를 아직 안 돌린 시나리오 |
| `figs/breakeven_rho_vs_k.png` | k_eq에 따른 손익분기 로봇 수. 선 아래가 dual-LP 이득. 음수면 로봇이 0대여도 손해 |
| `figs/kstar_vs_anchor_cost.png` | 설치 앵커 비용에 따른 k* (로봇 5대/앵커, 5년, 연 1회 재보정) |
| `figs/tornado_dC_T3_36.png` | T3 × 36 시나리오에서 변수별 low/high가 dC에 주는 영향 |
| `figs/info_vs_distance.png` | station별 η와 pose당 heading σ (측정·RT) — 앵커당 유효 반경 근거 |

## 시나리오 결과 (`out/scenario_costs.csv`, `out/validity_conditions.csv`, option S, 기준값)

| 시나리오 | sweep h | C_cal 5년 | dC (k=2) | k* | heading RMSE | 최대 재보정/년 |
|---|---|---|---|---|---|---|
| S26 × 36 (실측 그대로) | 13.9 | 4,594 | −3,603 | 5.28 | 4.15° | 0.06 |
| T2 11 × 36 | 6.1 | 2,034 | −1,043 | 2.95 | 4.59° | 0.38 |
| T3 7 × 36 | 4.1 | 1,352 | −361 | 2.33 | 4.57° | 0.68 |
| T4 5 × 36 | 3.0 | 1,011 | −19 | 2.02 | 5.47° | 0.98 |
| T3 7 × 9 heading | 1.7 | 562 | +429 | 1.61 | EKF 미실행 | 1.94 |
| T3 7 × 9, 무인·빠른 cycle | 0.8 | 61 | +930 | 1.15 | EKF 미실행 | 23.9 |
| sweep 없음 (전이) | 0 | 13 | +979 | 1.11 | 미검증 | – |

tornado(T3 × 36)에서 영향이 큰 순서: 재보정 횟수 > k_eq > 인건비 > 기간 > 감독 비율 > 로봇 수 > 설치비·앵커 하드웨어.

## 한계

- heading RMSE의 station subset 값(S26/T2/T3/T4)은 2026-12-14 작업 기록(Round 9, CURRENT 보정, 8 주행 평균 H2 M4)에서 옮겼다. 이 폴더에서 다시 돌리지 않았고, 논문 기준선(PRIMARY 보정)과 다를 수 있다.
- heading 9개 sweep은 static 곡선 오차(가까운 곳 Δψ₀ 0.9°, 먼 곳 3.3°)만 있고 EKF 결과는 없다.
- 유효 면적: 측정은 수평 3.3 m, 앙각 22°까지뿐이다. 높이에 비례해 넓어진다는 것은 가정이다(②의 정보량 분석으로 확인할 일).
- 앵커 하드웨어·설치비는 공개 견적이 거의 없어 소매가 1개와 포럼 전언 1개에 기댄다. 지역(한국) 단가는 MSK 입력이 필요하다.
- 통신 점유율(route B probe 추가)이 로봇 수를 제한해 앵커를 더 늘려야 하는 효과는 넣지 않았다(③과 연결).
- 가격은 2026-12-21 findchips·소매 페이지에서 읽은 값이다. 구매·견적 요청은 하지 않았다.

## MSK가 정해 줄 입력

1. 인건비(KRW/h, 연구원·설치 기사 구분 여부)
2. 재보정이 필요한 상황과 연간 횟수(앵커 이동·레이아웃 변경 빈도)
3. 평가 기간(년)
4. 대상 현장의 로봇 수와 면적(또는 dual-LP 앵커 수), 천장 높이
5. 앵커 하드웨어를 상용(PoE)으로 볼지, 자체 DWM3000 보드로 볼지
6. sweep을 무인으로 돌릴 수 있는지(f_sup)
7. ③의 k_eq

## 다시 만드는 법

```
./run_all.sh                                        # 이 폴더 파일만으로 out/, figs/ 재생성
./run_all.sh --from-zip <CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip>   # sweep 시각부터 다시
```

numpy, pandas, matplotlib 필요. `run_manifest.json`에 입력·스크립트·출력 sha256과 명령이 있다.
