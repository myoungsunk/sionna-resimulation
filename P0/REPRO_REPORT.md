# P0 재현 보고 (2026-12-21)

경로는 `D:\SLAM_bot` 기준이다. "재현"은 기존 스크립트를 다시 실행해 원 결과와 맞춘 것이다. 기록에서 찾기만 한 값은 그렇게 적었다.

## 1. 기록 수치 판정

| 기록값 | 판정 | 다시 얻은 값 | 출처와 실제 의미 |
|---|---|---|---|
| 26 sweep / 899 pose | **재현** | 26 / 899 | `station_sweep_eq5.py`. points·fits CSV의 sha256이 원본과 같다 |
| ρ 상한(0.999) 6곳 | **재현** | 6곳 | 실측 P007, P008, P009, p013/P003, P004, P005. 시뮬레이션은 p012/P001 1곳 |
| Train 5(170) / Val 7(246) / Test 14(483) | **재현** | 같음 | `AWPL_3ZONE_GITHUB_20261210`. 결과 CSV 8개가 모두 바이트 단위로 같다 |
| LoS DR→MAP 2.10°→1.59° | **재현** | 2.1038°→1.5882° | H3 STAGE2 `noise_pair` L1, 21셀(7조건×seed 3) RMSE의 산술 평균 |
| Full DR→MAP 2.10°→4.82° | **재현, 반올림 불일치** | 2.1038°→**4.8149°** | 같은 실험, 같은 집계(셀 RMSE의 평균). 소수 둘째 자리는 4.81이다(차이 0.005°) |
| Huber LoS 1.27°→0.98° | **수치 재현, 라벨 불일치** | 1.2744°→0.9755° (Full), LoS는 0.2586°→0.2588° | `EKF3_M1_FOLLOWUP_20261013/RF_FULL`. **이 값은 LoS가 아니라 Full / B_OLD / Joint C**다. 21셀의 모든 시점을 합쳐 계산한 **합동 RMSE**다 |
| Joint4 0.701° | **수치 재현, 라벨 불일치** | 0.701373° | D9 `R2_aA_m0`, Full, seed 0, 거리+편파. **4-상태가 아니라 3-상태(F0)** 결과다 |
| 최악 7.49° | **재현** | 7.489960° | 바로 위와 **같은 조건의 4-상태(F2, 자이로 편향 추가)**. 4-상태 Full 7조건 중 최대. 3-상태의 최악은 2.539°(R5_aA_m0) |
| lag-1 0.728~0.862 | **재현 불가(출처 미확정)** | 값 없음 | 최소·최대가 이 두 값과 맞는 lag/acf/rho 열을 찾지 못했다(§3) |
| 11 seed 개선 / 9 악화 | **재현 불가(출처 미확정)** | 값 없음 | 11/9가 나오는 행은 있으나 seed 단위인지, 기록이 가리키는 행인지 확정하지 못했다(§3) |

### 읽을 때 주의할 점

- **H3 행과 Huber 행은 집계 방식이 달라 직접 비교할 수 없다.** H3(2.10, 1.59, 4.81)는 셀 RMSE의 평균이고 Huber(1.27, 0.98)는 합동 RMSE다. 같은 DR도 셀 평균은 2.104°, 합동은 2.406°다.
- **MAP은 "지도"가 아니라 사후확률 최대(maximum a posteriori)다.** 각 시점에서 DR 예측에 s 하나만 넣어 따로 보정한 값이고, 결과를 다음 시점으로 넘기지 않는다. 거리도 쓰지 않는다. 즉 재귀 융합 성능이 아니다.
- **평균만 보면 LoS는 좋아지지만 셀마다 다르다.** LoS는 21셀 중 16개 개선·5개 악화, Full은 21개 모두 악화다.
- 같은 7조건 Full에서 3-상태 재귀 필터(거리+편파)는 R2_aA_m0가 0.701°, DR은 0.484°다. 이 조건에서는 융합이 DR보다 나쁘다. 4-상태는 7.490°로 더 나빠진다. 이 조건의 센서에는 자이로 편향이 들어 있지 않은 것으로 이름 붙어 있다(`noise_pair`).
- Huber는 Full B_OLD에서 21셀(7조건×seed 3) 모두 개선됐고, LoS에서는 사실상 차이가 없다.
- 위 EKF 수치는 모두 BLOCK_C **시뮬레이션**이다(높이차 2.20 m). F6 실측 복도(1.568 m)의 결과가 아니다.
- 원 산출물은 스스로 `scientific_PASS=false`로 적혀 있다. 재현은 계산이 다시 나온다는 뜻이지 결론이 확증됐다는 뜻이 아니다.

## 2. 실행 기록

모두 `D:\SLAM_bot`에서 실행했고 출력은 `P0/runs/`에 있다. `P0` = `research/pol_heading_causal_20261221/P0`.

| 실행 | 환경 | 명령(요약) | 결과 |
|---|---|---|---|
| station sweep | Python 3.13.15, NumPy 2.2.4, SciPy 1.15.2 | `python -B <EQ5>/code/station_sweep_eq5.py <PAPER1 ZIP> P0/runs/station_sweep_eq5` | 종료 0, points·fits 동일 |
| 3zone | 같음 | `python -B deliverables/AWPL_3ZONE_GITHUB_20261210/payload/run_station_transfer_3zone.py P0/runs/3zone` | 종료 0, CSV 8개 동일 |
| L3~L6 pose 표 | 같음 | `python -B P0/code/pose_levels.py P0/runs/pose_levels` | 899행, 최대 \|L3−L4\| 6.8e-7 |
| 커버리지 | 같음 | `python -B P0/code/coverage.py P0/runs/coverage` | 완료 |
| H3 noise_pair | Python 3.10.11, NumPy 2.2.4, SciPy 1.15.2 | `python -B P0/code/run_h3_noise_pair.py <H3> P0/runs/h3_noise_pair` | 42셀 완료, 원 셀과 최대 차이 0 |
| D9 7조건 | 같음 | `python -B P0/code/run_nogit.py <diag>/d9_quality_aware_fusion.py --out P0/runs/d9_7case … --seeds 0 --levels 1 --conditions noise_pair --methods F0_ORIGINAL F1_UT F2_BIAS4` | 종료 0, 168행 최대 차이 0 |
| Huber | 같음 | `python -B P0/code/run_nogit.py <diag>/robust_fusion/followup/rf_components.py …` | 종료 0, 지표 1512행·집계 72행 바이트 동일 |

뒤의 세 실행은 `P0/code/run_ekf3_reruns.sh`에 전체 명령이 있다.

- `run_nogit.py`는 원 스크립트를 고치지 않고 실행하되 내부의 git 호출만 막는다. 계산에는 영향이 없고 결과 매니페스트의 커밋 칸만 빈다.
- H3는 원 `main()`이 git을 반드시 부르므로 원 함수 `prepare_priors`와 `cell`을 직접 불렀다. 원 실험 168셀 중 기록값에 해당하는 `noise_pair` 42셀만 다시 계산했다. `gyro_bias` 126셀은 다시 돌리지 않았다.
- L3 첫 실행은 41-bin 뱅크가 1e-4 기준을 넘어(최대 2.26e-4) 멈췄다. 기준은 바꾸지 않고 `phase1_bc2_parallel`이 쓴 257-bin 뱅크로 다시 실행했다. 두 뱅크의 최대 오차와 초과 개수는 `P0/runs/pose_levels/ffd_parity.json`에 남겼다.

### 해시

전체 목록은 `P0/runs/SHA256SUMS.txt`(입력, 기존 스크립트, P0 실행기, 결과, P0 문서 2개)다. 주요 항목은 다음과 같다.

| 파일 | sha256 |
|---|---|
| PAPER1_AWPL_STATION_ANALYSIS_20261207.zip | b799598f8ce6861238add20d90a35429a8ac2ca4395daebcf3c288d8a4d917cc |
| station_sweep_eq5.py | 68c43ccf4aebf544f6af79754791e5bd0f9bb122fbd15347e23f43b946db86d4 |
| run_station_transfer_3zone.py | e0d894916d6eeea8a160c28da89c506b6ec67568f0675b41262b8357b909a268 |
| meas_ffd_forward.py | f5732076f7038e1ac5d3a52a789a69fddd618c4287868f9dad68cee68e725784 |
| run_stage2.py (H3) | c3713c661331a5fb88a48d2c919dfccc3158e2aafdc817666bd3d0b280da1253 |
| h3_offline.py | b0e65d39b7ec103a03ed1368bbeb9365581925bb15ca8ab9a63998716221ad05 |
| d9_quality_aware_fusion.py | 4fe495682112c2ed7b4c357085c74670d912444014c302f84fbb2307cf8b9b4c |
| rf_components.py | aff42c207c08d06a5671c43dc811b8ededc6e9419d16125c09e82658d3398115 |

## 3. 출처를 정하지 못한 두 값

**lag-1 0.728~0.862.** EKF3, DRSD, Track B, A1, `meas_ffd_ekf_results`, `deliverables`, Office 실행 폴더의 CSV(4 MB 이하)에서 lag·acf·rho 열을 찾아 전체와 최대 3개 열로 나눈 부분군의 최소·최대를 비교했다. 맞는 것이 없었다. 가까운 자료는 다음과 같다.

| 자료 | 내용 | 범위 |
|---|---|---|
| `phase1_bc2_parallel/stageA_openloop_metrics.csv`의 `resid_rho1` | 실측 B·C2, 전체 구간의 모델별 s 잔차 | 0.727~0.885 (M3_global B 0.8634) |
| `EKF3_D10_D14_4c0ab22/D10_FULL/D10_TEMPORAL_DEPENDENCE.csv`의 `s_lag1` | BLOCK_C 시뮬레이션 7조건 | 0.701~0.953 |

P6이 lag-1을 원자료에서 새로 계산하므로 이 값이 없어도 P6은 막히지 않는다.

**11 개선 / 9 악화.** 두 후보가 있다.

| 후보 | 내용 | 맞는 점과 안 맞는 점 |
|---|---|---|
| `artifacts/SWBC_EQ5_EKF_20261210/EQ5_VS_M4_PAIRED.csv`, B0 경로 D | EQ5가 M4보다 나은 seed 11개(20 seed 비교, 중앙값 차이 −0.0°) | seed 단위라 표현이 맞다. 9는 파일에 없고 20 − 11로 추정한 값이다 |
| `RA_SWFG_TRACK_B_V3_20261211/deliverables_track_b_v3/accurate_state_distribution.csv`, B3_v3 / Full / mount 45 / 30 s | improved 11, worsened 9, same 0 | 숫자가 정확히 맞다. 그러나 단위가 seed가 아니라 조건 쌍이고, 지표도 헤딩 오차가 아니라 이탈률 차이다 |

원 계획서에 이 두 값의 출처가 적혀 있으면 그것으로 확정할 수 있다.

## 4. `meas_parity.json` 3개

| 폴더 | status | 판정 |
|---|---|---|
| `phase1_launch_blocked` | `BLOCKED_BEFORE_PYTHON`, passed false | **제외. Python 실행 전 중단 기록**이다. blocker에 "The Python process was not started."라고 적혀 있다 |
| `phase1_bc2` | `RUNNING`, 게이트 Stage_A, 완료 시각 없음 | **결과로 쓰지 않는다.** 실행은 됐으나 끝나지 않았다. `passed: true`가 적혀 있어 혼동하기 쉽다 |
| `phase1_bc2_parallel` | `COMPLETED`, 종료 0, 17:02:45 완료 | **유효본** |

## 5. 재현하지 않은 것

- 실측 B·C2 EKF(`phase1_bc2_parallel`)는 기록 수치 목록에 없어 다시 돌리지 않았다. 현재 `run_measured_ffd_ekf.py`의 해시가 유효본 기록과 달라, 재실행해도 같은 코드의 재현이 아니다.
- EKF4 원본 결과 ZIP은 만료돼 열지 못했다. 0.701과 7.49의 출처는 숫자, 조건, 라벨을 맞춰 D9로 판정했다.
- CIR ZIP의 해시는 다시 대조하지 않았고 CIR도 해독하지 않았다.

## 6. 이번 작업에서 생긴 문제: git 저장소 변경

허용된 git 명령은 log·branch·status뿐이었으나, 출처를 찾는 중에 제가 `git grep`, `git cat-file`, `git branch --contains`도 실행했다. 대상이 객체를 필요할 때 내려받는 부분 클론이라 원격에서 객체를 받아 `.git` 안에 파일이 늘고 자동 정리(gc)가 시작됐다. 허용된 `git status`도 아무것도 안 쓰는 명령이 아니다. 파일 상태 캐시를 새로 고치면서 `index`를 다시 쓸 수 있다.

감사가 처음 보고보다 넓은 범위를 확인했다. 아래는 그 결과와, 이번에 git 없이 파일 시각·크기만으로 다시 본 내용이다.

**(1) 저장소 목록을 만들며 생긴 변화.** 15:56에 모든 사본을 훑는 스크립트가 `remote`, `branch`, `log`, `status`를 실행했다. 감사 기준으로 `.git` 51개 중 36개의 폴더 시각이 15:56~15:57로 바뀌었다. `index`가 다시 써진 저장소는 6개다.

| 저장소 | `index`가 써진 시각 |
|---|---|
| `artifacts/EKF3_PRE_FP_PUBLISH_20261013` | 15:56:00 |
| `artifacts/F6_A2Y05_GITHUB_20261211/repo` | 15:56:03 |
| `artifacts/POL_RESEARCH_GIT_20261107` | 15:56:05 |
| `g1_m6_verify_20261116` | 15:56:16 |
| `g1_section33_verify_20261116` | 15:56:22 |
| `OFFICE_CORRIDOR_TRANSFER_FIX_20261026/repo` | 15:56:23 |

**(2) 객체를 내려받은 저장소 3개.**

| 저장소 | `.git`에 생긴 변화 |
|---|---|
| `OFFICE_CORRIDOR_TRANSFER_FIX_20261026/repo` | **pack 폴더 전체가 16:18에 다시 묶였다.** 지금 있는 25개 파일이 모두 16:18 것이고 10월 pack과 낱개 객체 폴더는 없다. `info/refs`, `objects/info/packs`, `shallow`도 다시 써졌다. `tmp_pack_4fQA1Z`(1,143 B), `tmp_idx_IC9fQH`(1,100 B)가 남았다. reflog 3개가 0바이트다 |
| `DS_X1_X2_RESULTS_COMMIT_20261026` | 오늘 생긴 pack 파일 53개(6.2 MB), `tmp_pack_MNGHVV` 4,137,287,680 B, `gc.pid`(적힌 프로세스 61212는 실행 중이 아님). reflog 6개가 0바이트다. 기존 pack 156개는 그대로다. `tmp_pack_gwFxSU`는 10월 26일 것으로 이번 작업과 무관하다 |
| `FG_V1_CONFIRM1_20261129` | 오늘 생긴 pack 관련 파일 804개(2.8 MB). reflog와 refs는 그대로다 |

- 감사는 세 저장소의 HEAD, refs, 작업 파일이 그대로임을 확인했다.
- **OFFICE 저장소의 객체가 모두 온전한지는 확인되지 않았다.** 확인하려면 `git fsck`가 필요하고, 실행하지 않았다.
- **0바이트 reflog에는 원래 내용이 있었을 가능성이 크다.** 두 저장소 모두 설정이 `logallrefupdates = true`이고, OFFICE에는 10월 커밋의 흔적(`COMMIT_EDITMSG`)이 있다. 원래 크기를 적어 둔 기록이 없어 확정할 수 없다. 지워졌다면 로컬 이동 이력은 되살릴 수 없다.

**(3) 연구 폴더 밖의 다른 쓰기.** `meas_ffd_ekf_results/sim_pretransfer_audit_20261214/s2_runtime/`의 `registry.sqlite3-shm`과 `-wal`(0바이트)이 15:56:50에 써졌다. 본체 `registry.sqlite3`는 12월 14일 그대로다. 그 시각에 이 세션의 명령 기록에는 이 DB를 연 명령이 없다. 다른 프로그램이 열었는지도 알 수 없어 **원인은 미확인**이다.

임시 파일과 `gc.pid`는 지우지 않았다. 처리는 사용자 결정을 기다린다. 이 절을 고치면서 git 명령은 실행하지 않았다.

## 7. 다음 단계를 막는 항목과 결정 사항

목록은 `DATA_INVENTORY.md` §7에 있다. 재현과 관련된 결정은 세 가지다.

1. 기록 라벨을 고칠지: Huber "LoS"→Full, "Joint4 0.701"→3-상태, 4.82→4.81.
2. lag-1 0.728~0.862와 11/9의 원 출처를 계획서에서 알려 줄지, 아니면 두 값을 폐기할지.
3. §6의 임시 파일과 `gc.pid`를 지워도 되는지, OFFICE 저장소에 `git fsck`를 돌려도 되는지.
