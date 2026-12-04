# Snowball 작업 지시: LOS 추출 검증용 원시 채널 데이터 존재 확인 (데이터 사양서)

작성 2026-12-04, v1.1 같은 날 갱신. 대응 계획서: `VERIFY_LOS_PLAN.md` v1.1 (VERIFY-LOS-001). 이 작업은 **읽기 전용 확인**이다. RT를 다시 돌리거나 파일을 옮기지 않는다.

**v1.1 변경:** 로컬에서 이미 확인된 항목(D2, D3의 N, D8, D9, D10)을 0절에 적었다. Snowball에서 꼭 찾아야 하는 것은 **D1(복도 200-station sweep 원시 채널)**과 N의 D4–D7이다. E3·E4의 N 추출은 이 확인을 기다리지 않는다(`SNOWBALL_HANDOFF_LOS_E3E4.md`).

## 0. 로컬에서 이미 확인된 것 (2026-12-04)

| ID | 상태 | 근거 |
|---|---|---|
| D2 | 있음 (Snowball) | pulse v1·v2가 `cases/N*_aB_m0/H_full.npy`를 읽었다. `results/pulse_n1n6_v2/N_PULSE_MANIFEST.json`의 `h_sha256` 6개 |
| D3 (N) | 있음 (Snowball) | 같은 실행의 `FREQUENCIES_HZ.npy`, `SAMPLES.json` |
| D8 | 있음 (release) | Full: `R{2,4,5}_B0_Full_10__online.npz`의 `Hrf` (N, 257, 2), 979 / 742 / 1415행. **direct-only: `R{2,4,5}_B0_Full_10__evaluator.npz`의 `clean_H`**(PALO 라벨 s_N_L과 7e−16, tap 100% 일치). online의 `clean_Hrf`는 direct-only가 아니다 |
| D9 | 있음 (release) | `O0*_M0/CASES/O0*_O0_M0_FULL/{H_FULL, H_DIRECT_LOS}.npy` (192 / 207 / 412, 257, 2 RX, 2 TX), `LOS_EXISTS.npy`, `FIRST_PATH.csv`, `RADIO_POSE.csv`. sha256은 PALO zip 값과 같다 |
| D10 | 있음 (저장소 branch) | `research/office-data-all-20261118`의 `research/OFFICE_DATA_ALL_20261118/full360/`: `H_full.npy` (1260, 257, 2, 2) complex128, LFS sha256 `451135de…`, `SAMPLES.json`, `rf_poses.json`(H 행 → trace 파일), `traces/S??/{neg,nonneg}/*_sweep.npz`(경로별 `tau_cat`, `a_cat`, `interactions_cat`, `objects_cat`), `RUN_CONTRACT.json`. Snowball 원본: `/home/KMS/OFFICE_RT_360_20261118_100030/` |

스크립트는 로컬의 R·Office·Office sweep에서 돌려 분류와 shape 검사가 맞는지 확인했다(문제 0건).

## 1. 목적

`VERIFY_LOS_PLAN.md`의 E3(tap 규칙)·E4(2-경로 fit)는 특징표가 아니라 **pose별 복소 채널 응답**이 있어야 한다. 이 저장소에는 특징표(`SWEEP_FEATURES.csv.gz`, `OBSERVATION_FEATURES.csv.gz`)만 있고 원시 채널은 없다. Snowball에 무엇이 있는지 확인해 계획의 실행 범위를 정한다.

참고: LOS-only s의 기준값 자체는 이미 있다. RT에서는 `h_FFD(truth)`가 LOS-only s다(sweep `e_s = s_fp − h_FFD`가 8e-7로 일치, README §10). 따라서 direct-only 채널은 기준값용이 아니라 아래 표의 용도로 필요하다.

## 2. 필요한 데이터

| ID | 항목 | 대상 | 형식 (기대) | 등급 | 용도 |
|---|---|---|---|---|---|
| D1 | Full 채널 주파수 응답 | sweep 200 station × 36 yaw (7,200행: center 1,440 / mid4 3,744 / far4 2,016) | complex, (N, 257, 2 RX, ≥1 TX) | **필수** | E3·E4를 sweep에서 실행. station yaw sweep의 tap별 편파 곡선 |
| D2 | Full 채널 주파수 응답 | N1–N6 (953 / 941 / 1341 / 1274 / 918 / 962) | `cases/N*_aB_m0/H_full.npy`, (N, 257, 2, 2) complex128 | **필수** | E3·E4의 held-out 판정. pulse 추출 때 쓴 것과 같은 파일인지 sha256 확인 |
| D3 | 주파수 격자, pose 목록 | D1·D2 각각 | `FREQUENCIES_HZ.npy`, `SAMPLES.json` | **필수** | CIR 변환, 특징표와 행 대응 |
| D4 | Direct-only 채널 주파수 응답 | sweep, N1–N6 | D1·D2와 같은 shape (Office의 `H_DIRECT_LOS.npy`에 해당) | 권장 | direct tap(late first-path 판정), 단일 경로 pulse 형상, `h_FFD ≡ direct-only s` 검산 |
| D5 | pose별 direct path 존재 flag | sweep, N1–N6 | bool (N,) (Office의 `LOS_EXISTS.npy`에 해당) | 권장 | LOS/NLOS 정답 |
| D6 | 경로 목록 | sweep, N1–N6 | pose별 path의 지연, 포트별 복소 진폭, 상호작용 종류·차수 | 권장 | 어느 반사(바닥·천장·벽)가 FP에 섞이는지 거리대별로 확인. E4 모델의 지연 가정 검증 |
| D7 | RT 설정 | sweep, N1–N6 | scene 파일, anchor·tag 높이, 최대 반사 차수, 회절·산란 설정 | 권장 | D4·D6가 없을 때 재생성 가능 여부 판단 |
| D8 | Full + direct-only | R2/R4/R5 | online npz `Hrf`, evaluator npz `clean_H` | 선택 | **로컬 확인됨(0절)**. Snowball 쪽은 보고 불필요 |
| D9 | Full + direct-only + flag | Office O01–O03 | `O0*_M0/CASES/O0*_O0_M0_FULL/{H_FULL, H_DIRECT_LOS, LOS_EXISTS}.npy` | 선택 | **로컬 확인됨(0절)** |
| D10 | Office station yaw sweep | Office | (1260, 257, 2, 2) | 선택 | **로컬 확인됨(0절)** |

기대 행 수는 `code/snowball_los_data_check.py`의 `EXPECT`에 들어 있다.

## 3. 실행

```bash
cd research/FG_V1_20261128/code
python3 snowball_los_data_check.py \
  --set N=<N1–N6 RT 결과 폴더 (extract_n1_n6_cir.py / snowball_pulse_n1n6.py가 읽은 RESULTS_DIR)> \
  --set SWEEP=<200-station sweep RT 결과 폴더> \
  [--set R=<…>] [--set OFFICE=<…>]   # 선택: 로컬에서 확인됨. 같은 파일인지 볼 때만
  --output ../results/los_data_check
```

- 의존성: Python 3, NumPy. 배열은 header만 읽는다(로드하지 않음). sha256 때문에 수 분 걸릴 수 있다. 급하면 `--no-sha`.
- 폴더를 모르는 set은 빼고 실행한 뒤, 보고에 "위치 미상"으로 적는다. sweep이 여러 폴더(center / mid4 / far4)로 나뉘어 있으면 `--set SWEEP_CENTER=… --set SWEEP_MID4=… --set SWEEP_FAR4=…`처럼 나눠 준다.
- 출력: `results/los_data_check/LOS_DATA_CHECK.json` (이미 있으면 덮어쓰지 않고 멈춤)와 화면의 FOUND / MISSING 표.
- 분류는 **파일 이름** 기준의 후보다(v1.1: 폴더 이름은 쓰지 않는다). npz는 안의 배열 이름별로도 분류한다(`member_items`). 예: `clean_H` → DIRECT, `clean_Hrf` → FULL_ALIAS(direct-only 아님), `tau_cat` → PATHS. `H_ANALYTIC_DIRECT`, `H_DIRECT_FROM_FULL`처럼 이름에 direct가 있으면 DIRECT로 잡히지만, 해석 계산인지 경로 분해인지는 이름으로 알 수 없으니 보고에 적는다.
- shape 검사는 채널 배열(이름이 채널이거나 257 축이 있는 것)만 한다. 필터 상태 배열(`R`, `trace_H` 등)은 검사하지 않는다.
- JSON에 모든 파일이 나열되므로, 이름이 달라 MISSING으로 나온 항목은 4절 보고에서 손으로 바로잡는다.

## 4. 보고 (이 파일 아래에 "결과" 절을 추가하고 JSON과 함께 커밋)

1. D1, D4–D7 각각: 있음 / 없음 / 위치 미상. 있으면 경로, shape, dtype, sha256. (D2·D3(N)·D8–D10은 0절로 갈음)
2. D2의 `H_full.npy` sha256이 `results/pulse_n1n6_v2/N_PULSE_MANIFEST.json`의 `h_sha256`과 같은지.
3. D1의 행 순서가 `SWEEP_FEATURES.csv.gz`(x_eval, y_eval, yaw_deg)와 어떻게 대응하는지. 대응표(SAMPLES 또는 pose 목록)가 있는지.
4. D4–D6가 없을 때: 같은 pose로 RT를 다시 돌려 direct-only와 경로 목록을 함께 내보낼 수 있는지, 예상 시간, 필요한 scene·설정 파일이 남아 있는지(D7).
5. 스크립트가 낸 `problems` 목록(shape 불일치, 행 수 불일치)에 대한 설명.

## 5. 판정 (계획서 E0)

| 결과 | 계획에 미치는 영향 |
|---|---|
| D1·D2·D3 있음 | E3·E4 전부 실행 |
| D2만 있음 (sweep 원시 채널 없음) | E3·E4는 N에서만 판정. 복도 sweep은 특징표의 `ds_±k`(±1, ±2, ±4, ±8 tap)까지만 사용. native20·joint30의 E3 후보 선택은 Office sweep(D10)과 복도 R로 한다 |
| D1·D2 모두 없음 | E4 보류. E3는 특징표 범위로 축소. RT 재생성 여부를 사용자와 결정 |
| D4–D6 없음 | E3·E4 판정에는 영향 없음(기준은 h_FFD). 기전 확인(어느 반사인가)과 late first-path 정답은 재생성 전까지 보류 |

## 6. 하지 말 것

- 파일 이동·이름 변경·삭제, RT 재실행(4번의 가능 여부 보고까지만).
- 원시 채널 파일을 저장소에 커밋하지 않는다(JSON과 이 문서만).

## 7. Snowball 결과 (2026-12-04)

기준 커밋 `b0a0de466`의 v1.1로 E0를 확인했다. D1–D3가 모두 있어서 복도 sweep과 N1–N6의 원시 채널을 E3·E4에 사용할 수 있다. 이번 실행의 E3·E4 추출 대상은 N1–N6이다. 후보의 오차 판정은 계획서 §5를 따른다.

| 데이터 | Snowball 작업 폴더 (`/home/KMS/` 아래) | Full·direct 배열 shape |
|---|---|---|
| Center | `BLOCK_C_CENTERLINE_M7_20261118_dhdj70s5` | (1440, 257, 2, 2) |
| Far4 | `BLOCK_C_M7_FAR_P1_20261118_927et1yb` | (2016, 257, 2, 2) |
| Mid4 | `BLOCK_C_M7_MID_20261118_x5z74dk2` | (3744, 257, 2, 2) |
| N1–N6 | `BLOCK_C_M7_N1_N6_20261124_U37mIR8l` | (953 / 941 / 1341 / 1274 / 918 / 962, 257, 2, 2), case별 |

- **D1·D2:** sweep은 각 작업 폴더의 `results/H/BLOCKC_B/H_full.npy`에 있고, N은 `results/cases/N{1..6}_aB_m0/H_full.npy`에 있다. 모두 `complex128`이다. sweep의 Full·LoS·경로·pose 파일 SHA-256은 원래 완료 기록과 일치했다. N의 Full SHA-256은 pulse v2와 6/6 일치했다.
- **D3:** sweep은 `results/poses/BLOCKC_B/rf_poses.json`의 `pose_id`가 H의 0-based 행 번호다. `SAMPLES.json`은 station마다 +180° 관측이 −180°의 pose를 다시 가리킨다(총 200행). `SWEEP_FEATURES.csv.gz`의 `(x_eval, y_eval, yaw_deg)`를 해당 pose에 대응한 결과 7,200/7,200행이 일대일로 일치했다. 특징표 행 순서(0-based)는 center 0–1439, far4 1440–3455, mid4 3456–7199이며, 각 구간은 해당 H와 같은 순서다. 각 sweep의 `results/paths/BLOCKC_B/PATHS_LoS.npz:freqs_hz`는 N의 `results/FREQUENCIES_HZ.npy`와 동일하다(6.2504–6.7496 GHz, 1.95 MHz 간격, 257 bin).
- **D4:** 위 Full과 같은 폴더의 `H_LoS.npy`에 동일 trace에서 추출한 직접파 응답이 있다. Full과 shape 및 dtype이 같다.
- **D5:** 별도 `LOS_EXISTS.npy`는 없다. `PATHS_LoS.npz`의 `counts`와 `interactions`를 검사한 결과, sweep 7,200행과 N 6,389행 모두 257 bin 전체에 상호작용 없는 직접파가 정확히 하나 있다.
- **D6:** sweep은 `results/paths/BLOCKC_B/PATHS_NEAR.npz`에 pose별 지연·포트 계수·반사 순서가 있고, `results/traces/BLOCKC_B/`에 200개 위치의 원본 trace가 있다. N은 `results/PATHS_INDEX.json`이 고유 pose 6,158개에서 `attempts/production/shard*/mount0/PATHS_NEAR.npz`와 원본 trace로 연결한다. 32개 경로 파일 모두 원래 인덱스의 SHA-256과 일치했다(경로 행 14,939개). 인덱스가 가리키는 위치별 원본 trace 5,690개의 존재도 확인했다.
- **D7:** 네 작업의 `inputs/{RUN_CONTRACT,M7_RT_CONFIG,SCENE_ENTRY}.json`과 장면 PLY가 남아 있다. BLOCK_C 앵커 B=(10, 0, 2.65) m, 수신기 높이 0.45 m, mount 0°, 반사·굴절 켬, 회절·산란 끔, 최대 차수 3, 광선 100,000개, 17개 기본 노드와 적응형 추가 노드의 M7 Method B 설정이다. 기존 직접파·경로 export를 활용할 수 있어 재추적이 필요 없다.

자동 검사 `problems`는 네 데이터 집합 모두 0건이었다. 개별 파일의 shape·dtype·SHA-256과 위 대응 검산은 [LOS_DATA_CHECK.json](results/los_data_check/LOS_DATA_CHECK.json)에 있다.
