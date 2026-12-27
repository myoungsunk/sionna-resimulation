# Lane C 메모: 비용표 입력 중 실측이 아닌 것 (커밋 76dbd698)

행 번호는 헤더를 1행으로 센 원본 파일 기준이다. 경로는 `research/economics_poweronly_breakeven_20261221/` 아래다.

## 계산에 실제로 들어간 값
- `scripts/breakeven.py:37-41`의 `with_sc`는 `t_pose_s`, `t_move_s`, `f_sup` 세 개만 `inputs/cal_scenarios.csv`에서 덮어쓴다. 소요 시간은 `breakeven.py:27`에서 계산하고, 준비 시간 0.5 h와 로봇 시간당 5 USD는 `params.csv`에서 온다.
- 가이드 검산 대상 4개 설계는 모두 45.6 s/방향, 220 s/이동, 감독 비율 1.0이다 (`cal_scenarios.csv` 2, 4, 5, 6행). 시간당 비용은 1.0 × 50 + 5 = 55 USD다.
- `out/scenario_costs.csv`에는 이 세 입력의 열이 없다. C_sweep / T_sweep_h = 55로만 되짚을 수 있다.
- `params.csv`의 세 값만 바꿔 실행하면 `scenario_costs.csv`가 바이트까지 그대로였다.

## 가정이거나 사용자가 정할 입력
| 항목 | 기준값 (범위) | 위치 | 원본 상태 표기 | 실제 비용 판정에 필요한 것 |
|---|---|---|---|---|
| 앵커 장치 | 579 USD (80–1,000) | params.csv:7 | PUBLIC+ASSUMED | 사용할 앵커의 견적. 상용 PoE와 자체 제작을 구분 |
| 앵커 설치 | 500 USD (50–1,000) | params.csv:8 | PUBLIC(secondhand)+ASSUMED, 포럼 전언 | 현장 배선·전원·설치 견적 |
| 앵커 측량·검증 | 0.4 h (0.2–1.0) | params.csv:9 | PUBLIC, 타사 FAQ | 앵커당 실제 인시 |
| 인건비 | 50 USD/h (25–100) | params.csv:10 | USER_INPUT | 실제 인건비 단가(통화·직종) |
| 로봇 점유비 | 5 USD/h (0–20) | params.csv:11 | ASSUMED | 로봇 시간당 비용 |
| 감독 비율 | 1.0 (0.1–1.0) | params.csv:12, 실제 사용은 cal_scenarios.csv:2-7의 f_sup | ASSUMED | 스윕별 실제 감독 인시 |
| 초기 정렬 | 0.25 h = 12.50 USD (0.1–0.5 h) | params.csv:13 | ASSUMED | 앵커당 정렬 인시 |
| 스윕 준비 | 0.5 h (0.25–1.0) | params.csv:14 | ASSUMED | 스윕별 준비 시간 |
| 재보정 횟수 | 연 1회 (0–4) | params.csv:17 | USER_INPUT | 재장착·시설 변경 뒤 재검증 기록 |
| 기간 | 5년 (3–10) | params.csv:18 | USER_INPUT | 평가 기간 |
| 대체 앵커 비율 k_eq | 2 (1–4) | params.csv:19 | FROM_TASK3 | 같은 기준을 통과한 배치 비교 결과 |
| 로봇 수 | dual-LP 앵커당 5대 (1–50) | params.csv:20 | USER_INPUT | 시설 전체 로봇 수와 앵커 수 |
| 로봇당 추가비 | 21.58 USD = 13.85 + 2.73 + 0 + 5 | params.csv:2-5 | 스위치·케이블 PUBLIC, 안테나·조립 ASSUMED | 부품 견적과 조립 인시 |

앵커 1대 1,099 USD = 579 + 500 + 0.4 × 50. 따라서 인건비를 바꾸면 앵커 비용, 정렬 비용, 스윕 비용이 함께 바뀐다.

## 실측에 근거한 입력과 그 한계
- 45.6 s/방향 (params.csv:15), 220 s/이동 (params.csv:16): R5 스윕의 RF 시각에서 나온 중앙값이다. ZIP 원본에서 다시 뽑아도 같았다. 사람의 준비·감독·재시도 인시는 이 기록에 없다.
- 45.6 s는 기록 35건 이상인 25개 지점의 소요 시간을 36으로 나눈 값이다. 같은 자료에서 36개 방향이 모두 기록된 지점은 19개, 36개 방향이 모두 COMPLETE인 지점은 8개다. 36방향 완료 비용으로 읽으면 낮게 잡힐 수 있다.
- CAL-T4 × 36과 CAL-T3 × 36 등의 소요 시간은 이 중앙값으로 계산한 계획 시간이며, 그 설계만 따로 측정한 시간이 아니다.
- CAL-T3 × 9는 EKF 미실행이다 (cal_scenarios.csv:6, NOT_RUN).
- CAL-T3 × 9 FAST의 15 s, 30 s, 감독 0.1은 모두 가정이다 (cal_scenarios.csv:7).
