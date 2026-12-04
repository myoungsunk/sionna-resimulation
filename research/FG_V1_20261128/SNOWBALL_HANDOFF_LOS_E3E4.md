# Snowball 작업 지시: VERIFY-LOS-001 E3·E4 추출 (N1–N6)

작성 2026-12-04. 대응 계획서 `VERIFY_LOS_PLAN.md` v1.1 §5(E3, E4), §9(확정 항목). 스크립트 `code/snowball_los_e3e4.py`.

## 1. 목적

E3(s를 읽는 tap 규칙)와 E4(LOS + 바닥 반사 2-경로 fit)의 **N1–N6 판정에 쓸 열**을 Full 채널에서 추출한다. 이 저장소에는 N1–N6의 H_full이 없어서 Snowball에서만 실행할 수 있다.

판정(h_FFD(truth)와의 오차, 거리 bin, 사전 규칙)은 이 출력으로 **로컬에서** 한다. 그래서 Snowball에는 truth나 h_FFD가 필요 없다.

## 2. 입력

pulse v2(`results/pulse_n1n6_v2`, 커밋 `a893f2f0`)와 같은 입력을 쓴다. 그 manifest의 argv는 `/data`, `/ref/OBSERVATION_FEATURES.csv.gz`였다.

- `RESULTS_DIR`:
  - `FREQUENCIES_HZ.npy`
  - `cases/N{1..6}_aB_m0/{SAMPLES.json, H_full.npy}`, H는 (N, 257, 2 RX, 2 TX) complex128
- `OBSERVATION_FEATURES.csv.gz`: V1 특징표. 대조용이며, `range_m`을 ρ̂ 계산에 쓴다.
- `results/pulse_n1n6_v2/`: 저장소에 있다. H sha256과 native20·joint30 s를 대조한다.

## 3. 실행

```bash
cd research/FG_V1_20261128/code
python3 snowball_los_e3e4.py --selftest          # 합성 채널 검사, 데이터 불필요. 'ok' 8줄과 'noise run finite: True'
python3 snowball_los_e3e4.py <RESULTS_DIR> \
  --features <OBSERVATION_FEATURES.csv.gz> \
  --pulse-v2 ../results/pulse_n1n6_v2 \
  --output ../results/los_e3e4
```

- 의존성: Python 3, NumPy, pandas.
- 소요 시간: 6,389 packet × 3 조건에 약 1.5–2분이다. 로컬 측정은 332 packet × 3 조건에 4.8 s였다.
- 잡음 조건은 기본값 `--pnr 35,25`, seed 기본값 `--seed 20261204`이다. **바꾸지 않는다**(계획서 §9-3).
- 출력은 `results/los_e3e4/N_LOS_E3E4.csv.gz`(19,167행 = 6,389 × 3)와 `N_LOS_E3E4_MANIFEST.json`이다. 이미 있으면 덮어쓰지 않고 멈춘다.
- 같은 입력이면 출력 바이트가 같다. gzip mtime을 0으로 쓰고, 잡음 seed는 [seed, route 번호, PNR, packet index]다.

## 4. 정의 (변경 금지, 상세는 스크립트 docstring)

| 항목 | 정의 |
|---|---|
| CIR | 257 bin Hann 창, 1028점 IFFT, TX0, 두 RX. tap 0.499 ns. pulse v2와 같다 |
| native30 | 전체 peak가 큰 포트에서, 그 peak의 30 %에 처음 닿는 tap (= `fp_tap`) |
| joint30 | 두 포트 합산 전력에서, 합산 peak 진폭의 30 %에 처음 닿는 tap |
| E3 열 | `s_n−2 … s_n+2`(native30 + k), `s_j−2 … s_j+2`(joint30 + k), `s_native20`, `s_joint30` |
| ρ̂ | √(r² − 2.2²). r = `range_m`이고, 잡음 조건에서는 native30 tap의 이동만큼 r을 옮긴다 |
| Δτ_g | 바닥 반사 초과 지연 (√(ρ̂² + 3.1²) − √(ρ̂² + 2.2²)) / c. anchor 2.65 m, tag 0.45 m |
| E4 fit2 | 창(기준 tap −4 … +6 + ⌈Δτ_g/dt⌉) 안의 CIR을 a₀·g(n − τ0) + a₁·g(n − τ0 − Δτ_g)로 두 포트에 맞춘다. g는 같은 창·IFFT의 단일 경로 CIR이다. τ0는 기준 tap −1 … +9 tap, 0.01 tap 격자에서 고르고, 진폭은 최소제곱으로 구한다. s_LOS는 LOS 진폭의 포트 전력으로 계산한다 |
| fit1 | LOS 한 경로만 맞춘 비교용 fit (보고만) |
| 기준 tap | `_j` = joint30 (판정), `_n` = native30 (보고) |
| 잡음 | H의 bin·포트마다 복소 백색 잡음을 넣는다. 크기는 tap당 CIR 잡음 전력 = 무잡음 CIR peak 전력 × 10^(−PNR/10)이다. 검출기와 fit을 잡음 채널에서 다시 돌린다. `fp_snr_db`는 결과로 기록한다 |

## 5. 합격 조건 (스크립트가 자동 확인, 하나라도 어긋나면 종료 코드 ≠ 0이고 manifest `failures`에 기록)

1. selftest 통과. 합성 2-경로 채널에서 fit2가 s_LOS를 |e| < 2e−3으로 복원해야 한다.
2. route별 행 수: N1 953, N2 941, N3 1341, N4 1274, N5 918, N6 962.
3. 무잡음 native30 tap과 s가 `OBSERVATION_FEATURES`의 `fp_tap`, `s_fp`와 일치한다(tap 정확히, |Δs| < 1e−9).
4. H sha256이 pulse v2 manifest와 같다. 무잡음 `s_native20`, `s_joint30`이 pulse v2와 |Δs| < 1e−9로 일치한다.

로컬 점검: 복도 G1 채널(332 packet)로 만든 모의 폴더에서 1–4를 통과했다. 같은 입력을 두 번 돌리면 출력 sha256이 같았다. `s_fp`를 1e−6 바꾸면 실패로 멈췄다.

## 6. 결과 반환

- `results/los_e3e4/` 두 파일을 `research/fg-v1-test-20261128`에 커밋한다(원시 채널은 커밋하지 않는다).
- 아래를 보고한다.
  - manifest `failures`(빈 목록이어야 함)
  - route별 `mismatch_vs_observation_features`, `mismatch_vs_pulse_v2`, `h_sha256_matches_pulse_v2`
  - `fp_snr_db_median`

## 7. 하지 말 것

- 정의·잡음 수준·seed 변경, RT 재실행, 파일 이동·삭제.
- 출력이 있는 폴더에 다시 쓰기. 재실행이 필요하면 새 폴더(`los_e3e4_r2` 등)에 쓰고 이유를 적는다.

## 8. 참고: 판정은 로컬에서 (계획서 §5)

- E3: N1–N6에서 [3, 6)·[6, ∞) bin의 e_s rms가 둘 다 15 % 이상 줄고, 가까운 두 bin이 5 % 넘게 늘지 않아야 한다. 무잡음 조건으로 판정한다. 후보는 FP, "ρ̂ ≥ 3 m이면 FP − 1", native20, joint30이다.
- E4: `fit2_j_s_los`의 [6, ∞) bin e_s rms가 E3에서 고른 규칙보다 25 % 이상 줄고, 어느 bin도 5 % 넘게 늘지 않아야 한다. 판정은 PNR 25 dB 조건이고, E3 규칙도 같은 조건의 열로 계산해 비교한다.
- 개발 자료(복도 R4, Office)에서는 fit2가 FP − 1보다 낫지 않았다(계획서 §10). 판정은 N에서 한다.
