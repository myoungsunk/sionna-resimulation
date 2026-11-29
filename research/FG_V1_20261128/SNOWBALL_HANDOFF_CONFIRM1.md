# Snowball 실행 인계서 — FG-V1 Confirm-1 잔여 작업 (Job A, Job B)

- 작성 2026-11-29 KST. 근거 계획: Claude Docs "FG-V1 계획서" §0.6 1단계, §0.7.
- branch: `research/fg-v1-test-20261128`. 이 인계서는 이 문서가 들어 있는 commit을 기준으로 한다(`git log -1 -- research/FG_V1_20261128/SNOWBALL_HANDOFF_CONFIRM1.md`).
- 상태: `READY_TO_RUN`. Job A와 Job B는 서로 독립이므로 동시에 실행해도 된다.

| Job | 무엇을 확인하나 | 계산량 | 반환할 것 |
|---|---|---|---|
| A | S-W를 FFD로 다시 돌린다(B4). R5 × 20 seeds × 4 arm. 이미 surrogate로 본 결론(FG 이득은 seed14 하나에만 있고, 원인은 gate가 아니라 relinearization)이 FFD에서도 유지되는지 확인한다 | FG arm 하나가 seed당 약 13 CPU-min. 총 약 9 CPU-h. 20 proc이면 약 30분 | `results/confirm_gate_snowball/`, 요약 JSON, manifest |
| B | dense RT(0.005 m)로 s 오차의 nugget을 확인한다(B2). 4 cm 표본에서 nugget이 0으로 보인 것이 실제 0인지, 아니면 4 cm보다 짧은 상관을 못 본 것인지 가린다 | 4,812 pose, N1–N6(6,389 pose, 32 shard, 약 19분)의 약 75% | `dense_rt/DENSE_RT_OBS.csv`, extract 보고서, `results/DENSE_RT_NUGGET.json`, manifest |

## 0. 공통 준비

```bash
git clone https://github.com/myoungsunk/sionna-resimulation.git   # 이미 있으면 fetch만
cd sionna-resimulation
git fetch origin research/fg-v1-test-20261128
git checkout research/fg-v1-test-20261128
git lfs pull --include "research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/**"   # 또는 아래 setup.sh가 받는다
bash research/FG_V1_20261128/code/setup.sh     # native FFD bundle + M7 inputs (LFS)
```

- Python 환경: 이 결과를 만든 환경은 Python 3.13, numpy 2.5.3, scipy 1.18.1, pandas 3.0.5, gtsam 4.3.0이다. gtsam은 Python binding의 `CustomFactor`와 ISAM2 `setFactorization("QR")`이 필요하다(4.2 이상).
- Job A에는 surrogate grid(`sur/`)가 필요 없다. FFD만 쓴다.
- 지켜야 할 규칙(AGENTS.md):
  - 기존 파일을 덮어쓰지 않는다. 스크립트는 출력 파일이 이미 있으면 건너뛰거나(`confirm_gate.py`) 실패한다(`open(..., "x")`).
  - 아무것도 지우지 않는다.
  - 실행마다 manifest를 남긴다.
  - LFS로 받은 입력 파일은 working tree에서 modified로 보이지만 commit하지 않는다.

## Job A — S-W FFD 재실행

### A-실행

```bash
cd research/FG_V1_20261128/code
nohup bash snowball_confirm_sw_ffd.sh 20 R5 > ../results/snowball_jobA.log 2>&1 &
```

- `20`은 병렬 process 수다. Snowball의 가용 core에 맞춘다. 스크립트가 thread를 1로 고정하므로 core 수만큼 줘도 된다.
- 중단되었으면 같은 명령을 다시 실행한다. 끝난 seed는 건너뛴다.

### A-자동 점검 (스크립트 안에 있음. 하나라도 실패하면 거기서 멈춘다)

| 점검 | 조건 | 실패하면 |
|---|---|---|
| A0 smoke | FFD EKF, R5 seed10의 gate 기각률이 0.01272084805653706과 1e-12 이내로 같다 | 환경 또는 FFD bundle 불일치. setup.sh와 LFS 입력을 확인한다. 본 실행은 하지 않는다 |
| A1 완료 | R5 seed 10–29의 JSON 20개가 모두 있다 | `results/confirm_gate_snowball/logs/R5_s*.log`에서 실패한 seed를 확인하고 재실행한다 |
| A2 재현 | seed14의 4개 arm ANEES가 commit된 `results/confirm_gate/ffd_B0_R5_s14.json`과 상대오차 1e-6 이내이고, recovery_k도 같다 | 환경 차이(gtsam/BLAS)가 결과에 영향을 준다는 뜻이다. 결과는 그대로 보존하고 `A2_FAIL`로 보고한다 |

### A-출력

- `results/confirm_gate_snowball/ffd_B0_R5_s{10..29}.json`: seed별 4개 arm의 ANEES, coverage, RMSE, recovery_k, 최근접 전후 ANEES, 기각률.
- `results/CONFIRM_GATE_ffd_R5_confirm_gate_snowball.json`: paired Δ log ANEES(seed bootstrap 95% CI, 전체 / seed14 제외), recovery_k 표.
- `results/CONFIRM_SW_FFD_SNOWBALL_MANIFEST.json`: host, git HEAD, Python 환경, 코드 SHA-256, 출력 SHA-256.
- `traces/confirm_gate_snowball_*.npz`: yaw 오차 궤적. commit하지 않고 Snowball에 보관한다.

### A-판정 (사전등록. 결과를 받은 뒤 Claude가 적용한다)

- 주 비교는 gate를 끈 FG − gate를 끈 EKF의 Δ log ANEES다. δ = ln 1.15.
- FFD 결과가 surrogate 결과(`results/CONFIRM_GATE_sur_R5.json`)와 같은 결론이면 B4를 통과한다. 같은 결론이란 다음 세 가지가 모두 성립하는 것이다.
  - seed14를 빼면 |Δ| ≤ δ다.
  - seed14에서 gate를 끈 EKF의 recovery_k가 최근접 지점(k = 706) 이후다.
  - seed14에서 FG의 recovery_k가 300 이하다.
- 결론이 다르면 surrogate는 S-GM sweep에도 쓰지 않는다. 계획서 §0.2 B4의 조건이다.

## Job B — dense RT nugget 확인

### B-입력 (이미 commit되어 있음)

- `dense_rt/DENSE_RT_POSES.csv`, `dense_rt/DENSE_RT_SEGMENTS.json`: N1–N6 truth에서 뽑은 2 m 구간 12개.
  - near(ρ < 2.5 m), mid(2.5–6 m), far(≥ 6 m)에 4개씩이다. 서로 다른 route에서 뽑았고, 정지 구간은 없다.
  - 0.005 m 간격으로 401 pose씩, 총 4,812 pose다. z = 0.45 m, anchor = (10, 0, 2.65)다.
- `dense_rt/rt_inputs/cases/D00_aB_m0 … D11_aB_m0/SAMPLES.json`: N1–N6 CIR extractor가 검사하는 필드(case, route, pose_id, sequence_index, global_pose_id, t, x, y, z, yaw[rad])와 같은 형식이다. `ALL_SAMPLES.json`은 같은 pose의 평탄 목록이다.

### B-1 RT 실행 (N1–N6과 같은 RT 조건)

- 기준 run은 Snowball의 `/home/KMS/BLOCK_C_M7_N1_N6_20261124_U37mIR8l`이다. 상세는 `…/n1n6_snowball/reports/RT_SHARDS_PASS.json`에 있다.
- 다음 항목은 기준 run과 똑같이 유지한다.

| 항목 | 값 |
|---|---|
| docker image | `sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f`, `--network none`, `--cpus 1`, `--memory 12g` |
| runner | `/run/code/run_blockc_m7_sweep.py`, `--code-commit 1a0f3c1b15be8e07c1884dbd1e42a1bb6c9b74f4 --source-commit 047cce2acb244ec2d7badc563345ccdd1f48613f` |
| mounts | `/ref` = `/home/KMS/DRIVE_SIM_ROUTES_20261007_01a11669/source`, `/runtime_packages` = `/home/KMS/COOL_DIJKSTRA_20261007_01a11582/runtime_packages`, `/model` = `/home/KMS/RUN2_20261113T072631Z/inputs/results/DRIVE_SIM_20261007/CAUSE_CHECK_A23_EXECUTION_20261010/retrieved/source` |
| 장면, anchor, mount, 주파수 | 기준 run과 같다: anchor B(`aB`), mount 0, Full channel, 같은 `FREQUENCIES_HZ.npy` |

- 새 run 폴더를 만든다. 예: `/home/KMS/FGV1_DENSE_RT_20261129_<rand>`. 기준 run 폴더는 건드리지 않는다.
- 해야 할 조정은 하나다. runner의 `--inputs` 형식은 이 저장소에 없다. 기준 run의 `inputs/`와 같은 구조로 만들되, 경로(case) 목록만 위 12개 `D*_aB_m0` case로 바꾼다. 원본 pose는 `rt_inputs/cases/*/SAMPLES.json`이다.
  - runner가 임의 pose 목록을 받지 못하면, 예를 들어 route ID가 고정되어 있으면, 거기서 멈추고 `B1_INPUT_INCOMPATIBLE`로 보고한다.
- RT가 끝나면 기준 run의 post-RT 단계와 같은 방식으로 결과를 모은다. 결과 폴더 `RESULTS/`에는 다음이 있어야 한다.
  - `FREQUENCIES_HZ.npy`
  - `cases/D<kk>_aB_m0/SAMPLES.json`: 입력과 같은 파일
  - `cases/D<kk>_aB_m0/H_full.npy`: complex128, shape (401, n_freq, 2, 2). N1–N6의 `H_full.npy`와 같은 TX 0, 2 RX 배치다.

### B-2 CIR feature 추출 (동결 extractor)

```bash
cd research/FG_V1_20261128/code
python3 dense_rt_extract.py RESULTS \
  --feature-source <N1–N6 CIR 단계와 같은 feature .py> \
  --reference-frequencies <N1–N6 CIR 단계와 같은 frequency .npy>
```

- adapter가 N1–N6의 `extract_n1_n6_cir.py`를 불러 SHA-256을 확인한다. feature는 `c2913abc…`, 주파수는 `fe0bcfeb…`여야 하고, 다르면 바로 중단한다. 주파수 grid와 H shape/dtype이 다를 때도 중단한다.
- 출력은 `dense_rt/DENSE_RT_OBS.csv`(pose 열 + s_fp, range_m, fp_tap, valid)와 `dense_rt/DENSE_RT_EXTRACT_REPORT.json`이다. 둘 다 이미 있으면 덮어쓰지 않고 실패한다.
- numpy 버전은 N1–N6 추출 때와 같은 2.4.6을 권장한다. 다르면 report의 `numpy` 필드로 기록된다.

### B-3 분석

```bash
python3 dense_rt_analyze.py      # 출력: results/DENSE_RT_NUGGET.json
```

- segment별로 0.005 m lag variogram(1–200, 즉 1 m까지)에 nugget + exponential 모형을 적합한다. 같은 segment를 4 cm로 thinning해 다시 적합한다.
- 같은 거리 구간(bin)의 segment들을 합쳐서도 적합한다(pooled per bin).

### B-판정 (사전등록. `verdict` 필드)

- 재현 조건: 모든 bin에서 |nugget_4cm − nugget_dense| ≤ max(0.2·nugget_dense, 0.02)다. 성립하면 4 cm route variogram(`results/CONFIRM_VARIOGRAM.json`)의 nugget 추정을 그대로 쓴다.
- nugget 처리: 모든 bin에서 nugget_dense < 0.05이면 A의 white nugget을 0으로 두고 floor만 남긴다. 계획서 §0.3 규칙이다.
- dense ℓ이 4 cm ℓ보다 뚜렷하게 짧으면(< 0.04 m) 4 cm 표본으로는 상관 구조를 볼 수 없다는 뜻이다. 이때는 nugget을 white로 다룬다. 이 가정은 packet 간격 ≥ 4 cm이고 정지가 없을 때만 유효하다.
- 분석 코드는 합성 데이터로 smoke test를 했다(참값 ℓ 0.2 m, nugget 0.14 → 추정 ℓ 0.18–0.24 m, nugget 0.12–0.18). 실제 RT 결과는 아직 없다.

### B-manifest

- `results/DENSE_RT_SNOWBALL_MANIFEST.json`을 새로 쓴다. 내용:
  - RT run 폴더 경로, docker 명령, shard 수, wall time
  - `RESULTS/` 안 파일들의 SHA-256(`H_full.npy`는 경로와 SHA만 기록)
  - extract report의 SHA, analyze 출력의 SHA
  - git HEAD, 실행 시각(UTC)
- 기준 run의 `RT_SHARDS_PASS.json`과 같은 형식으로 shard 영수증을 남겨도 된다.

## 반환 방법

같은 branch에 commit하고 push한다. commit에는 `research/FG_V1_20261128/` 아래 다음 파일만 넣는다.

- Job A
  - `results/confirm_gate_snowball/*.json`
  - `results/confirm_gate_snowball/logs/*.log`
  - `results/CONFIRM_GATE_ffd_R5_confirm_gate_snowball.json`
  - `results/CONFIRM_SW_FFD_SNOWBALL_MANIFEST.json`
- Job B
  - `dense_rt/DENSE_RT_OBS.csv`(약 1 MB)
  - `dense_rt/DENSE_RT_EXTRACT_REPORT.json`
  - `results/DENSE_RT_NUGGET.json`
  - `results/DENSE_RT_SNOWBALL_MANIFEST.json`
- commit하지 않을 것: `H_full.npy`, `PATHS_*.npz`, `traces/`, LFS 입력 파일. 이 파일들은 Snowball에 보관하고 manifest에 경로와 SHA만 남긴다.

commit 메시지 예: `FG-V1 confirm-1 Snowball: Job A (S-W FFD R5x20) / Job B (dense RT nugget)`.

## 결과를 받은 뒤 Claude가 할 일

1. A-판정과 B-판정을 적용하고 README §8과 계획서 §0.7을 갱신한다.
2. 2단계(학습)로 넘어간다: R_fit 후보 R(d)와 R(d, |∂h_s/∂ψ| bin), nugget, L, L_ψ를 LORO NLL로 고르고, held-out Var/R_fit ∈ [0.5, 2]를 점검한다.
   - 2단계는 Job A·B 결과를 기다리지 않고 미리 시작할 수 있다. 단, Job B의 판정에 따라 A의 marginal 분할(σ_slow² + σ_nug² = R_fit)이 바뀐다.

## 상태 코드

`READY_TO_RUN` → `A_PASS` / `A0_FAIL` / `A2_FAIL`, `B_PASS` / `B1_INPUT_INCOMPATIBLE` / `B2_SHA_MISMATCH` / `B3_DONE`(판정은 verdict에 기록)
