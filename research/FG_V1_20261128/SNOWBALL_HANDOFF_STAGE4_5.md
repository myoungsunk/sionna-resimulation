# Snowball 실행 인계서 — FG-V1 4단계(S-GM)·5단계(N1–N6 평가)

- 작성: 2026-11-29 KST. 근거 계획은 Claude Docs "FG-V1 계획서"의 §0.9–0.14다.
- branch: `research/fg-v1-test-20261128`. 이 문서가 들어 있는 commit을 기준으로 한다.
- 상태: `READY_TO_RUN`.
- 검증 구조(결정 A): 주 판정은 N1–N6 LORO로 한다. R2/R4/R5는 외부 검증용으로 봉인되어 있고, 이번 실행에서는 쓰지 않는다.
- 적용한 결정:
  - D1: s 평균은 μ_sweep다.
  - D2: transition은 경로 계열별로 정확한 것을 쓴다. N은 회전 후 이동(rtm)이다.
  - D3: range 평균 μ_r과 분산 R_rr은 sweep에서 만든 것을 쓴다.

| Phase | 내용 | run 수 (FG / EKF) | 예상 CPU-h | 비고 |
|---|---|---|---|---|
| P0 | 회귀 검사, N packet SHA 확인, surrogate grid, 로컬 smoke 2건 재현 | — | < 0.1 | 하나라도 실패하면 멈춘다 |
| P1 | 4단계 S-GM (h = surrogate). 6 route × 20 seed × 5 variant × arm {T1p, T1, T3}, B0 | 1,800 / 1,800 | 약 75 | T3F 한 건 약 6분 |
| P2 | 5단계 주 평가 (h = FFD). 6 route × 20 seed × {B0, L2} × arm {T0, T1p, T1, T3} | 960 / 960 | 약 180 | T3F 한 건 약 34분(N3 최대 54분), 나머지 FG 약 3분 |
| P3 | 5b 초기 heading 축 (FFD, B0). 6 route × seed 10–19 × offset {−15…+15}° × P0 {5°, 15°} × arm {T1p, T1} | 1,560 / 1,560 | 약 90 | offset 0 + P0 5°는 P2와 겹치므로 생략한다 |

- 합계는 약 345 CPU-h다. 96 process로 돌리면 약 4시간이 걸린다.
- 긴 job부터 실행한다(T3F 먼저). 가장 긴 단일 job은 약 54분이다.
- 다른 사용자의 부하를 고려해 NPROC는 64–96을 권장한다.

## 0. 공통 준비

```bash
cd sionna-resimulation
git fetch origin research/fg-v1-test-20261128 && git checkout research/fg-v1-test-20261128 && git pull --ff-only
bash research/FG_V1_20261128/code/setup.sh          # native FFD bundle + LFS inputs (이미 했으면 생략)
```

- **Python 환경:** Python 3.13, numpy 2.5.3, scipy 1.18.1, pandas 3.0.5, gtsam 4.3.0(QR iSAM2, CustomFactor)으로 만들었다. 실행 단계에는 numba가 필요 없다.
- **gitignore 대상:** `packets_n/`(N partial packet)와 `sur/`(surrogate grid)는 commit되어 있지 않다. P0가 만들고 확인한다.
  - packet: `stage2_prep_packets_check.py --regenerate`로 재생성하고, 246개 파일의 SHA-256을 `results/stage2/N_PACKETS_MANIFEST.json`과 대조한다.
  - surrogate grid: x chunk 4개를 병렬로 생성한다. 약 10분 걸린다. Job A 때 만든 `sur/ffd_grid.npz`가 있으면 그대로 써도 된다.
- **AGENTS.md 규칙:**
  - 출력은 덮어쓰지 않는다. 실행 결과는 `"x"` 모드로 쓰고, 이미 있으면 건너뛴다. 따라서 재실행하면 이어서 진행된다.
  - 아무것도 지우지 않는다.
  - 실행마다 manifest를 남긴다.
  - LFS로 받은 입력은 commit하지 않는다.

## 1. 실행

```bash
cd research/FG_V1_20261128/code
bash snowball_stage45.sh 4 P0                                  # 먼저 P0만 (약 1분)
nohup bash snowball_stage45.sh 96 "P1 P2 P3" > ../results/snowball_stage45.log 2>&1 &
```

- phase는 독립적이다. 우선순위는 P2(주 판정) > P1(S-GM) > P3(heading 축)다. 시간이 부족하면 `"P2 P1"`만 먼저 돌린다.
- 중단되면 같은 명령으로 다시 실행한다. 끝난 run은 건너뛴다.
- 실패한 run은 `results/stage45/logs/FAILED.txt`에 기록된다. 해당 log를 확인한 뒤 같은 명령으로 재실행한다.

### P0 자동 점검

| 점검 | 통과 조건 | 실패하면 |
|---|---|---|
| fgx 회귀 | `FGX_REGRESSION_SNOWBALL.json`의 `"pass": true` (아래 R1–R5 항목) | 중단하고 `P0_REGRESSION_FAIL`로 보고 |
| N packet | 246개 파일 SHA 일치 | 중단하고 `P0_PACKET_MISMATCH`로 보고 |
| surrogate grid | `surrogate._load()` 성공 | 중단 |
| smoke 재현 | N3 seed10 `T1E ffd`(ANEES 5.99842991629769)와 `T3E sur sgm`(2.107086754189858)이 상대오차 1e-9 이내 | 중단하고 `P0_REPRO_FAIL`로 보고(환경 차이) |

fgx 회귀 항목:
- R1: arc transition이 ekf3와 같다.
- R2: rtm/legacy Jacobian이 수치미분과 맞고, 각 truth를 1e-13 이내로 적분한다.
- R3: EKF가 ekf3와 같다(1e-7, 정규화 1e-14·I 차이).
- R4: FG가 fg3와 같다.
- R5: A arm에서 b를 분리하면 white arm과 같다.

## 2. 동결 사항 (사전등록, 결과를 본 뒤 바꾸지 않는다)

| 항목 | 값 / 출처 |
|---|---|
| s 분산 | M1: log σ²를 ρ에 대해 piecewise linear(knot 0, 1.5, 3, 6, 10 m)로 둔다. **평가 route를 뺀 LORO fold 파라미터**를 쓴다(`STAGE2_CORR.json` C0s) |
| s 상관 | GM, φ = min(exp(−\|Δs\|/L − \|Δψ\|/L_ψ), 0.99). L은 fold 값(약 0.12–0.13 m), L_ψ = 19.3°(sweep). Δs, Δψ는 odometry 증분을 쓴다 |
| white 성분 | f = max(nugget, 0.05). nugget은 거리 bin별 0 / 0.072 / 0. floor 0.05는 기존 계약의 white_floor_fraction이다 |
| arm | T0 = M0 분산(R packet R_ss bin 평균) + white. T1p = R_fit + white. T1 = R_fit + E(κ = (1+φ)/(1−φ), slow 부분에만). T3 = R_fit + A(b 상태 증강) |
| range | μ_r = sweep e_r kriging. R_rr = sweep LOSO 분산(σ 0.038 / 0.087 / 0.187). 모든 arm에 공통이다 |
| μ_s, μ_r, R | 예측 pose(EKF prior, FG odometry 예측)에서 계산하고 factor 안에서 고정한다 |
| 추정기 | EKF와 FG(iSAM2 lag=∞, QR, relinearizeThreshold 1e-3(b 포함), skip 1). lateral 1e-4, gate 없음, motion rtm |
| 지표 | 3-state NEES → ANEES, log ANEES, coverage95(NEES ≤ 7.815), RMSE, recovery_k(2°를 50 packet 유지), 최근접 전후 ANEES, 거리 bin별 ANEES |

## 3. 판정 규칙 (사전등록, Claude가 결과를 받은 뒤 적용한다)

공통 정의:
- δ = ln 1.15.
- Δ(route) = seed 평균 log ANEES 차이(paired, cond 포함).
- "개선": 6개 route Δ의 중앙값 ≤ −δ, 6개 모두 음수, 어떤 route도 +δ 초과 없음.
- 절대 기준: ANEES ≤ 3.9, coverage ≥ 0.90. 각각 run 중앙값으로 본다.

**P1 (S-GM, 모형이 맞는 합성 데이터)**
- base variant에서 T1과 T3는 E·F 모두 절대 기준을 통과해야 한다. 통과하지 못하면 구현 또는 절차 오류로 보고, P2 결과 해석을 보류한다.
  - 참고: lateral 1e-4 정규화(truth에는 없는 성분) 때문에 ANEES ≈ 2가 정상이다. smoke 결과는 T3E 2.11, T1E 2.18이었다.
- T1p는 base에서 과신이 예상된다(smoke ANEES 5.0). 상관을 무시하면 일관성이 깨진다는 대조군이다.
- T3 − T1: 3단계 공분산 분석은 정보량 차이를 4–7%로 예측했다. 그래서 |중앙값| ≤ δ를 예상한다. 이 예측과 다르면 보고한다.
- 불일치 variant(L 0.5×/2×, 분산 0.5×/2×): 각 arm의 절대 기준 통과 여부와 T3 − T1을 보고한다.

**P2 (N1–N6 RT 데이터)**
- 주 비교:
  - T1 − T1p: E 방식(주 방법)의 효과
  - T3 − T1: A가 E보다 나은지
  - T1p − T0: 분산 모형의 효과
  - 같은 arm의 F − E
- far bin(ρ ≥ 6 m) ANEES는 따로 보고한다. 2단계에서 경로 간 차이가 확인된 구간이다.
- smoke 1건(N3, seed10, B0, FFD) 참고값: T1E 6.00, T1F 6.63. 합성 데이터보다 높다. 실제 RT 잔차와 모형 사이에 불일치가 남아 있다는 뜻이고, 실행 오류가 아니다.

**P3 (초기 heading 축)**
- offset과 P0별로 recovery_k, 미회복 수, T1 − T1p, F − E를 보고한다.
- 핵심은 ±10°와 ±15°에서 FG가 EKF보다 회복을 개선하는지다. S-W의 seed14 결과(FG가 거울해에서 탈출)를 RT 데이터에서 다시 확인하는 것이다.

## 4. 출력과 반환

같은 branch에 commit하고 push한다. 포함할 것은 `research/FG_V1_20261128/` 아래 다음 파일뿐이다.
- `results/stage45/{sgm,neval}/*.json`: run별 결과. 약 8,640개, 합계 약 10 MB
- `results/stage45/logs/*.log`, `results/stage45/logs/jobs_P*.txt`, `FAILED.txt`(있으면)
- `results/STAGE45_*.json`: phase별 요약
- `results/STAGE45_SNOWBALL_MANIFEST_*.json`, `results/FGX_REGRESSION_SNOWBALL.json`

commit하지 않을 것:
- `traces/`(run별 x, P, NEES 궤적). Snowball에 보관한다.
- `packets_n/`, `sur/`, LFS 입력

commit 메시지 예: `FG-V1 stage 4-5 Snowball: P1 S-GM / P2 N eval / P3 heading axis`

## 5. 결과를 받은 뒤 Claude가 할 일

1. §3 판정을 적용하고 README와 계획서를 갱신한다.
2. 외부 검증(R2/R4/R5)을 준비한다.
   - R 경로는 legacy transition과 μ_sweep(D1)로 돌린다.
   - 파라미터는 N 6개 route 전체로 동결한 `STAGE2_FROZEN_PARAMS.json`을 쓴다.
   - T0는 muMB reference로 돌린다.
3. 필요하면 gate를 넣은 2차 실행(EKF gate 공유, 기각률 보고)을 준비한다.

## 상태 코드

`READY_TO_RUN` → `P0_PASS` / `P0_REGRESSION_FAIL` / `P0_PACKET_MISMATCH` / `P0_REPRO_FAIL` → `P1_DONE` / `P2_DONE` / `P3_DONE`(실패 run 수 함께 보고)
