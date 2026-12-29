# PALO | RT P1 확인, dual-LP 대 2소자 위상차 비교, PDoA EKF | 2026-12-29

`data/f6-baseline-compare-rt-20261229` 브랜치의 RT 결과(`P1_R5`, 실측 pose 864개)를 받아 돌린 분석의 기록과 결과다. 원고 파일은 고치지 않았다. 그림은 만들지 않았다.

## 내용

`analysis_record.ipynb`에 실행한 코드와 출력이 순서대로 들어 있다.

| 절 | 내용 | 결과 파일 |
|---|---|---|
| 1 | RT 파일(A, B, C, B_co)의 무결성, pose 동일성, Fig. 3 재현(0.01324 / 0.09611) | 없음 |
| 2 | 구성별 K, heading 오차, sweep 간 잔차 상관 | `rt_p1r5_per_sweep.csv`, `rt_p1r5_residual_correlation.csv` |
| 3 | dual-LP 잔차를 LoS(패턴) 성분과 multipath 성분으로 분리 | `rt_p1r5_error_split.csv` |
| 4 | 같은 pose의 실측 s와 RT 비교 | `rt_vs_measured_residual.csv`, `rt_vs_measured_harmonics.csv` |
| 5 | RT first path 채널에 잡음, 수신기 오차, 위치 오차, B의 잔여 계통 위상 오차를 더한 Monte Carlo | `rt_p1r5_A_vs_B_error_budget.csv` |
| 6 | PDoA 기반 EKF를 Loop·Zigzag에 실행 (합성 PDoA) | `pdoa_ekf_table.csv`, `pdoa_ekf_observability.csv` |
| 7 | Loop에서의 발산 진단 | 없음 (출력만) |

구성 표기: A는 dual-LP, B는 LP 2소자 위상차(설치된 + 포트 방향), B_co는 −90° 돌린 LP 2소자, C는 RHCP 2소자.

## 주요 결과

- RT의 2ψ 의존성은 실측과 위상이 평균 −3° 차이로 일치한다. 2ψ 모델 잔차는 pose별로 일치하지 않는다(상관 0.088).
- RT 안에서 dual-LP의 2ψ 모델 잔차는 대부분 LoS 성분이다(구간별 0.030 / 0.098 / 0.135 / 0.144, multipath 몫 0.004~0.040).
- 5절 조건(noise floor −105 dBm, A 이득 오차 0.20, B 위상 오차 5°, 위치 오차 5 cm)에서 heading 오차는 A 3.87 / 5.70 / 7.23 / 8.19°, B 관측 불가 / 7.29 / 5.68 / 6.75° (수평 거리 0–0.45 / 0.45–1.65 / 1.65–2.25 / 2.25–3.4 m). 1.65 m 밖에서는 B의 잔여 계통 위상 오차가 7.6° / 8.5° 이상일 때 A가 작다.
- EKF: Zigzag에서 B2(원고 구조 + PDoA)는 계통 오차 0°일 때 1.76~2.47° / 4.8~6.6 cm, 제안 방법은 2.19° / 12.3 cm. Loop에서 B2는 모든 설정에서 발산했고(30.8~47.9°, 오차 없는 PDoA로도 5.7~30.6°), 제안 방법은 3.82° / 14.3 cm. 발산은 anchor 중심 회전의 형태다.

## 읽을 때 주의할 점

- 6절의 PDoA는 실측이 아니라 합성값이다. 기하 위상차에 무작위 5°, RT B의 station 보정 후 잔차, 잔여 계통 오차를 더했다. 궤적의 측방 위치는 RT 조회에서 무시했다.
- B2의 조정은 PDoA 잡음 공분산 두 가지뿐이다. Loop의 오차 없는 PDoA 시험에서 공분산에 따라 결과가 5.7°와 30.6°로 갈렸다.
- B1은 Ichekhlef 외(arXiv 2303.11443, preprint) Case 2의 상태와 예측식을 따르고 관측식은 천장 anchor 기하로 바꿨다. 논문의 Q로는 수렴하지 않아 odometry 기반 Q를 추가로 돌렸다.
- 5절에서 열잡음은 실측에서 추정한 전력 영역 값을 진폭 영역 잡음으로 바꿔 넣었다. B의 잔여 계통 오차 형태(입사 방위각의 2배각·3배각)와 위치 오차 5 cm는 가정이다.
- RT의 B는 A의 + 포트 패턴을 복제한 이상적 소자다. 소자 간 결합과 위상 중심 이동은 들어 있지 않다.
- RT는 반사 3회까지이고 diffuse scattering과 diffraction이 없다.
- 2~4절의 판정 기준(예: K 차이 3 dB)은 계산 전에 분석자가 정한 값이다.

## 재실행

`analysis_record.ipynb`는 실행 기록이며 경로가 실행 당시의 것이다. 다시 돌리려면 각 셀 위쪽의 경로 상수를 바꾼다.

- `D`: `data/f6-baseline-compare-rt-20261229` 브랜치(commit ffe3a26)의 `data/F6_BASELINE_COMPARE_RT_20261229/P1_R5/`
- `CODE`, `S`: 이 브랜치의 `research/palo_wcl_bounds_kappa_20261229/code`와 `inputs/sweep/`

셀은 위에서 아래로 kernel 상태를 공유한다. 4절의 두 번째 셀은 열 이름 충돌로 중단된 기록이고, 세 번째 셀이 이어서 실행한 것이다. 5절과 6절은 난수 seed를 고정했다.
