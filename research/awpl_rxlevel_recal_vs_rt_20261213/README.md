# RX-level FP 재보정 결과 vs Sionna RT (2026-12-13)

재보정 후보(CURRENT / PRIMARY / SENS)의 s를 RT와 비교했다. 이 폴더만 추가했고 다른 파일은 바꾸지 않았다.

브랜치 기반: 이 브랜치(`claude/project-thread-goeicc`)는 main `95ec6c0`에서 시작했고, 재보정 브랜치 `analysis/awpl-rxlevel-recal-mw-20261213`(`d74370a`)을 merge해서 재보정 입력(`research/awpl_rxlevel_recal_mw_20261213/`)이 같은 트리에 있다. `analysis/...` 이름의 새 브랜치는 이 작업 환경에서 push 권한이 없어 만들지 않았다.

## 입력

- 재보정: `analysis/awpl-rxlevel-recal-mw-20261213` (`d74370a`), `research/awpl_rxlevel_recal_mw_20261213/out/`
- station sweep RT: 같은 out의 `station_sweep_points_recal.csv` `s_sim` (EQ5 표, RT first path, 같은 pose)
- 주행 RT: `data/f6-meastraj-rt-20261212` (`94526b1`), `F6_RF_PACKAGE_MEASTRAJ_20261212/{B,C2}/` (`RF_MEASUREMENTS.csv`, `H_full.npy` Git LFS, SHA256 일치)
- first-path 정의: `analysis/awpl-rt-vs-meas-xpol-20261213` (`911d8c1`) `run_meastraj_filter.py`의 `fp_obs` (TX0, Hann window, 4x zero-pad IFFT, 0.3·max 첫 bin, s = (P_RX1 − P_RX0)/(P_RX0 + P_RX1))
- 포트 대응: 측정 port A ↔ RT RX1 (LP_minus45), port B ↔ RT RX0 (LP_plus45). txn 번호로 정렬. zone |x_map − 5.3586| < 0.8 / 0.8–2 / ≥ 2 m.

## 파일

| 스크립트 | 출력 | 내용 |
|---|---|---|
| `compare_recal_vs_rt.py` | `stats_vs_rt.csv`, `station_pose_vs_rt.csv`, `station_fit_vs_rt.csv`, `station_fit_vs_rt_summary.csv`, `drive_txn_vs_rt.csv` | station sweep (pose별, station별 2ψ fit) + 주행 RT wideband(TX0) 기준 |
| `b_vs_c2_diagnosis.py` | `b_vs_c2_diagnosis.csv` | B near 악화 진단, RT wideband 기준 |
| `compare_recal_vs_rt_firstpath.py` | `stats_vs_rt_firstpath.csv`, `b_vs_c2_diagnosis_firstpath.csv`, `drive_txn_vs_rt_firstpath.csv` | 주행 RT first-path 기준 비교 + 같은 진단 |
| `port_correction_per_reception.py` | `port_correction_per_reception.csv`, `port_level_per_txn_summary.csv` | raw `tag_raw.rfb5`(SHA256 고정)에서 수신 1건마다 포트별 보정량, per-txn 포트 레벨과 A − B |
| `compute_kappa_rule.py` | `kappa_rule.json` | κ_s 규칙. S2 잔차만 읽고 필터는 돌리지 않음 |
| `run_recal_ekf_kappa.py` | `ekf_recal_kappa_summary.csv`, `ekf_recal_kappa_judgement.txt`, `ekf_recal_kappa_s0_gate.csv` | κ를 `kappa_rule.json`에서 읽어 필터 재실행 |
| `band_m88_m95/` | 아래 "−88~−95 dBm 구간" 절 | bench만으로 만든 보정 곡선 변형, 주행 지표, V3 필터 재실행 |
| `b_degradation_trace/` | 아래 "B 악화 추적" 절 | B 필터 악화가 어느 s update에서 오는지 |

`port_correction_per_reception.py`로 다시 만든 per-txn s는 `drive_txn_vs_rt_firstpath.csv`와 같다(최대 차이 0).

검증: first-path 기준 CURRENT(= 측정 s) corr가 `meastraj_pose_matched_s.csv`와 같다 (B all 0.9216, near −0.2287, C2 all 0.5967).

## 결과 (CURRENT → PRIMARY)

station sweep (`stats_vs_rt.csv`, `station_fit_vs_rt_summary.csv`)
- 전체 RMSE 0.351 → 0.325, corr 0.854 → 0.877. near RMSE 0.269 → 0.208.
- near 2ψ amplitude 0.78 → 0.86 (RT 0.97). far amplitude 0.59 → 0.66 (RT 0.92).

주행, RT first-path 기준 (`stats_vs_rt_firstpath.csv`)
- B all: RMSE 0.282 → 0.255, corr 0.921 → 0.936
- B near: RMSE 0.154 → 0.165, offset −0.055 → −0.073 (SENS RMSE 0.187)
- B mid / far: RMSE 0.229 → 0.195 / 0.361 → 0.326
- C2 near: RMSE 0.267 → 0.230, corr 0.596 → 0.678
- C2 far: RMSE 0.447 → 0.453, offset −0.35 그대로

wideband 기준(`stats_vs_rt.csv`)과 방향은 같다. first-path 기준에서 B all 개선과 B near 악화가 둘 다 더 크다.

## B near 악화 진단 (`b_vs_c2_diagnosis_firstpath.csv`)

- RT first-path s 평균 0.915, std 0.026 (wideband 0.899). near는 RT s 변화가 작아 corr는 의미가 없다.
- 측정 s 평균 CURRENT 0.860 → PRIMARY 0.842. RT에서 멀어진다.
- A − B: RT first-path 13.8 dB, 측정 CURRENT 13.4 → PRIMARY 12.7 dB (txn 평균에 식을 적용한 근사).
- 원인(수신 1건마다 보정량을 직접 계산, `port_correction_per_reception.py`): B near는 port A ≫ port B (raw FP −84.5 / −90.5 dBm).
  - port A: 890건 모두 −88 dBm 위. 보정량 CURRENT +8.18 dB → PRIMARY +11.14 dB (SENS +10.24). 새 곡선이 A를 덜 올리는 것이 아니라 더 올린다.
  - port B: 889건 중 67%(595건)가 −88 dBm 이하. CURRENT는 이 구간에서 0 dB, PRIMARY는 +3.81 dB. port B 전체 평균 +0.82 → +4.50 dB (SENS +4.22).
  - 그래서 per-txn mW 평균 레벨로 A는 +2.93 dB(−76.26 → −73.33), B는 +3.65 dB(−89.64 → −85.99) 오르고, A − B는 13.38 → 12.66 dB (SENS 12.03, 보정 전 6.01, RT 13.83).
  - B near 악화는 port B가 −88 dBm 아래로 많이 내려가는 주행에서 새 곡선이 그 구간을 올리기 때문이다. C2 near는 port B 96%가 −88 dBm 위라 CURRENT도 이미 +6.34 dB를 준다(PRIMARY +8.76). A − B 2.39 → 2.47 dB, RT 3.42.
  - 다시 볼 곳: port B −88 ~ −95 dBm 구간의 곡선.
- port B FP 레벨 vs RT first-path corr: B 0.43, C2 0.84 (wideband 레벨 기준 0.50 / 0.89).

## κ_s 재설정 후 필터 재실행 (`run_recal_ekf_kappa.py`)

S3(`run_recal_ekf.py`, `d74370a`)를 바꾸지 않고 감싸서 κ_s만 보정별로 바꿨다. 나머지 설정은 S3와 같다(run_ekf5f variant A, ZUPT, NIS 10.83, DYF (1, 1.68, 1.27), R_rr, seed 10–29, R2·box 시작, M4/M5, H0/H1/H2/H2s).

κ_s 규칙(`fd350ad` run_v3.py·rs/common_rs.py와 같은 식):
- run별 ρ = 시간순 M5 잔차(s − h_s(truth x, yaw))의 lag-1 autocorr, κ_run = (1+ρ)/(1−ρ), κ_s = mean(κ_B, κ_C2).
- 각 보정의 s와 그 보정의 M5 계수 사용 = S2 `drive_residuals_recal.csv` (M5, zone all).
- PRIMARY 9.135, SENS 9.174. CURRENT는 게시값 7.309 유지(같은 식 S2 값 7.300).
- DYF는 다시 계산하지 않았다.

κ 규칙이 필터 결과와 독립인지 확인하는 방법:
- "필터 결과를 보기 전에 규칙을 정했다"는 순서는 처음 결과가 한 커밋에 같이 들어가서(`ff49247`) 지금 증명할 수 없다.
- 확인할 수 있는 것은 규칙의 입력이다. `compute_kappa_rule.py`는 S2 입력(`rf_txn_B/C2_recal.csv`, `station_model_recal.csv`, `zone_table_recal.csv`)만 임시 폴더에 복사해 바꾸지 않은 `run_recal_ekf.py` S2를 다시 돌린다. 필터 함수는 부르지 않고, 필터 출력 파일은 읽지 않는다. 다시 계산한 잔차는 게시된 `drive_residuals_recal.csv`와 같다(48행, 최대 차이 9.6e-14).
- 결과 `kappa_rule.json`에 κ 값과 입력 SHA256을 적었고, 이 두 파일만 따로 커밋했다(`a07e1e4`). 그다음 커밋에서 `run_recal_ekf_kappa.py`가 κ를 이 JSON에서 읽는다.
- 다시 해보기: `python -I compute_kappa_rule.py <research/awpl_rxlevel_recal_mw_20261213> <stage> <out>`.
- κ를 JSON에서 읽도록 바꾼 뒤 필터를 다시 돌린 결과: 판정 파일과 S0 gate는 이전과 같고, summary 288행은 부동소수점 차이(최대 1.3e-12)만 있다.

입력 stage: 필터 코드 `fd350ad`, 주행 데이터 `b2438d9` (`data/b_c2_r13_20261211`, Git LFS), EQ5 `a5b3b7e`. 고정 해시(`recal_manifest.json`) 모두 일치. `sweep_txn.pkl`, `mapicp_*.pkl`은 `sweep.py`, `mapicp.py`로 다시 만들었다.

검증(`ekf_recal_kappa_s0_gate.csv`): 게시 R2 H0/H1/H2 6개 조건 차이 0. κ 고정(`config = fixed`)은 게시 S3 144행과 차이 0.

결과, R2 H2 M5 heading RMSE (seed 중앙값), NEW − CURRENT (`ekf_recal_kappa_judgement.txt`):

| 주행 | κ 고정 PRIMARY / SENS | κ 규칙 PRIMARY / SENS | run별 κ (민감도) PRIMARY |
|---|---|---|---|
| B | +2.18° / +2.20° | +1.38° / +1.40° | +1.26° |
| C2 | −1.29° / −1.14° | −1.26° / −1.12° | −1.31° |

- 판정은 그대로 "채택 안 함"(B > +0.5°).
- κ_s는 B 악화 2.18° 중 약 0.8°를 설명한다.
- box 시작에서는 B M5 PRIMARY가 −0.10°(κ 고정) / +0.41°(규칙)이다. lap1 +1.31° / +1.52°, lap2 −1.36° / −2.14°. 남은 악화는 B 초반 구간과 시작 조건에 몰려 있다(`ekf_recal_kappa_summary.csv`).

## 채택 판단을 나눠서 보면

- 측정 보정으로서: RT와의 차이가 station sweep 모든 zone(near RMSE 0.269 → 0.208)과 두 주행 전체(B 0.282 → 0.255, C2 near 0.267 → 0.230)에서 줄었다. 예외는 B near(0.154 → 0.165)이고, 원인은 위 port B −88 dBm 아래 구간이다. 줄어든 양은 남은 RT 차이(RMSE 0.26–0.33)에 비해 작다.
- 필터 성능으로서: 미리 정한 규칙(R2, H2, M5, NEW − CURRENT > +0.5°면 채택 안 함)으로 B가 +1.38°(κ 규칙)라 "채택 안 함" 그대로다.
- 그래서 기록은 "측정 보정으로 채택 가능, 필터 성능 개선의 근거는 아님"으로 나누고, port B −88 ~ −95 dBm 구간 곡선을 다시 확인한 뒤 필터 판정을 다시 보는 것이 맞다.

## −88~−95 dBm 구간 다시 보기 (`band_m88_m95/`)

B near port B 수신의 67%가 −88 dBm 이하라서 이 구간의 보정 곡선을 bench 근거만으로 다시 봤다. 변형은 주행·RT·필터 숫자를 보기 전에 정했다.

- **V1** PRIMARY. **V2** 발표된 20개 top-slope fit (bench RMS 0.40–0.42 dB, bench로는 구분 안 됨).
- **V3** 3개 set이 모두 있는 P0–P6만으로 다시 fit. **V4** set별 fit (in3/in4/in5).
- **V5** FP-indexed (bench는 rx−fp 차이가 고정이라 rx/FP indexing을 고를 수 없음). **V6** TX step 1.8 / 2.2 dB.

PRIMARY의 넓은 knee(w_f 5.93)는 `bench_medians.csv`의 P7, P8이 in3 한 set뿐이고 in3 port B가 다른 set보다 약 1 dB 높아서 생긴다. P0–P6만 쓰거나 set별로 fit하면 w_f ≈ 4.5이다.

주행 지표 (`drive_metrics_variants.csv`, RT first path 기준):

| 변형 | B near A−B (dB) | B near s RMSE |
|---|---|---|
| CURRENT | 13.38 | 0.154 |
| V1 PRIMARY | 12.66 | 0.165 |
| V2 (20개) | 12.03–12.72 | 0.163–0.187 |
| V3 | 14.34 | 0.125 |
| V4 in3 / in4 / in5 | 14.07 / 14.40 / 14.12 | 0.125–0.130 |
| V5 FP-indexed | 16.81 | 0.109 |
| V6 step 1.8 / 2.2 | 12.09 / 13.40 | 0.172 / 0.155 |
| RT | 13.83 | |

V3 필터 재실행 (PRIMARY = V3, SENS = V4 in3, `build_variant.py` → `compute_kappa_rule.py` → `run_recal_ekf_kappa.py`, 출력 `v3_filter/`):

- station M5 LOSO 개선: near 7.0%, mid 10.3% (`v3_station/zone_table_recal.csv`). near가 미리 정한 기준(near·mid 각 10% 이상)에 못 미친다.
- κ 규칙: V3 9.1077, V4 in3 9.0847.
- R2 H2 M5, NEW − CURRENT (rule κ): B +1.62 / +1.61°, C2 −1.34 / −1.35°. box 시작 B +1.72°(PRIMARY는 +0.41°).
- 판정: 채택 안 함. B near A−B는 RT에 가까워지지만 B 필터는 나아지지 않는다. 그래서 B 필터 악화는 B near A−B로 설명되지 않는다.
- CURRENT 행은 발표된 S3와 같다(96행, 차이 0). judgement 파일의 "max |delta| 2.71"은 PRIMARY/SENS 행까지 넣은 비교라서 커진 값이다.

재현성 한계 (`make_variants.py`, `make_variants_check.csv`):

- V1, V2, V4는 저장소 입력에서 정확히 다시 만들어진다(차이 0).
- V3, V6은 세션 안에서 반올림 전 bench median으로 fit했고 그 입력을 남기지 않았다. 반올림된 `bench_medians.csv`로 다시 fit하면 계수가 최대 0.38 dB(V3), 0.71 dB(V6 2.2) 다르다. 위 결과는 `variants.json`에 적힌, 실제로 쓴 계수 기준이다.
- 다시 만든 V3는 B near A−B 15.78 dB, s RMSE 0.106이다(`drive_metrics_variants.csv`의 "(rebuilt)" 행). V3의 B near 숫자는 fit 입력에 1.4 dB 정도 흔들린다. 다시 만든 V3로는 필터를 돌리지 않았다.

다시 해보기 (`<recal>` = `research/awpl_rxlevel_recal_mw_20261213`을 실행해 `out/`이 채워진 폴더, `<stage>`는 위와 같은 stage):

1. `python -I make_variants.py`
2. `python -I load_rec.py <recal> <data/b_c2_r13_20261211> .. <work>` → `drive_receptions.pkl`
3. `python -I drive_metrics.py <recal> <work>/drive_receptions.pkl`
4. `python -I station_repro.py <recal> <.../station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv> <work>/probes.pkl` (CURRENT, PRIMARY station s가 발표값과 같은지 확인, 최대 차이 4e-16)
5. `python -I build_variant.py <recal> <stage> <work>/probes.pkl <work>/drive_receptions.pkl <station_sweep_eq5.py> <v3 dir> "V3 P0-P6 only" "V4 set in3"` (`station_sweep_eq5.py`는 `analysis/awpl-station-sweep-eq5-20261209`, blob `a091b25`, 스크립트가 hash 확인)
6. `python -I ../compute_kappa_rule.py <v3 dir> <stage> <out>`, `python -I ../run_recal_ekf_kappa.py <v3 dir> <stage> <out> <out>/kappa_rule.json`

`inputs/bench_fp_recompute.csv`는 `analysis/awpl-rxlevel-recal-20261213` `75b7f65`의 `reference/earlier_checks/`에서 그대로 복사했다.

## B 악화 추적 (`b_degradation_trace/`)

B R2 H2 M5에서 PRIMARY가 CURRENT보다 나쁜 이유(3.667 → 5.048°)를 s update 단위로 따라갔다. 필터 코드는 바꾸지 않고, 로그 한 줄(`trace_b.py`)이나 s update 세 곳(관측, 모델 호출, R_ss; `swap.py`)만 바꿔 끼웠다.

**결론: B 악화는 |dx| ≥ 2 m(far)에서 PRIMARY M5 station 계수가 원인이다.** 관측 s 보정이나 R·κ가 원인이 아니다.

시간·구역 (`summarize_trace.py` → `trace_windows60.csv`, `trace_zone.csv`):

- 재현: CURRENT 3.667, PRIMARY(rule κ) 5.048, PRIMARY(κ 7.309) 5.851, V3 5.283. NIS_s 평균 0.06–0.07, gate 거부 0. innovation이 커서 생긴 일이 아니다.
- R2 714 s 중 near 26%, mid 41%, far 34%.
- 120–300 s에 벌어진다. dx ≈ 2.0 m 제자리 회전(160–230 s) 뒤 240–300 s의 부호 있는 heading 오차는 PRIMARY +5.7 / +6.1°, CURRENT −0.2 / −1.3°이다.

구역 바꿔 끼우기 (`run_swaps.py` → `swap_results.csv`, B, CURRENT κ 7.309, PRIMARY κ 9.1353):

| 기준 | 바꾼 구역 (\|dx\|, m) | B heading RMSE (°) |
|---|---|---|
| CURRENT | 없음 | 3.667 |
| CURRENT | PRIMARY [0, 0.8) | 3.49 |
| CURRENT | PRIMARY [0.8, 1.6) | 3.75 |
| CURRENT | PRIMARY [1.6, 2.0) | 3.55 |
| CURRENT | PRIMARY [2.0, ∞) | **5.95** |
| CURRENT | PRIMARY 전체 | 5.048 (발표값과 같음) |
| PRIMARY | CURRENT [0, 0.8) | 5.90 |
| PRIMARY | CURRENT [0.8, 1.6) | 4.96 |
| PRIMARY | CURRENT [1.6, 2.0) | 5.43 |
| PRIMARY | CURRENT [2.0, ∞) | **2.83** |

- far 안에서 하나씩 (CURRENT 기준): 관측만 3.70, R·κ만 3.81, M5 계수만 **6.28**, 계수+R 6.46.
- V3도 같다: CURRENT + V3 far 5.63, V3 + CURRENT far 3.22.
- C2: PRIMARY far만 3.45 (CURRENT 3.452와 같음), PRIMARY + CURRENT far 2.22 (PRIMARY 2.19). C2 개선은 far 밖에서 나온다.
- 전체 구역 swap은 발표된 rule 값(B·C2, PRIMARY·V3)과 정확히 같다. swap 코드 확인용이다.
- far s update를 끄면(upstream `s_far_off`) B CURRENT 4.62, PRIMARY 6.23; C2 3.53 / 2.28. far update 자체는 필요하다.
- κ만 9.1353으로 바꾼 CURRENT는 3.46이다.

far 계수가 하는 일 (`curves.py` → `far_station_models.csv`, `far_model_curves.csv`; `pull.py` → `pull_summary.csv`):

- PRIMARY는 far station의 η를 키운다. 예: P019/P001 0.701 → 0.786, P013/P007 0.638 → 0.731, P013/P009 0.569 → 0.661.
- dx 2.0 m에서 dh/dψ가 10–15% 커지고, ψ = −45° / −135°에서 |dh/dx|가 1.40 → 2.41, 0.98 → 1.87로 거의 두 배가 된다.
- B 주행의 far(2.0–2.4 m) 잔차 s − h(truth)는 평균 +0.162 → +0.187, RMS 0.282 → 0.296로 오히려 커진다. 모델이 키운 만큼 B 관측이 커지지 않는다.
- truth pose에서의 정적 pull은 비슷하다(2.0–2.4 m 3.95 vs 3.46°). 그래서 해는 회전 중 위치-heading coupling을 통해 동적으로 생긴다.
- 1.6–2.4 m가 B s 정보량의 약 80%(CURRENT), 85%(PRIMARY)를 차지한다.
- far는 재보정의 목표 구역이 아니었고 station far LOSO도 나빠졌다(PRIMARY −2.5%, V3 −1.1%).

**사후 조합 주의:** "far는 CURRENT 계수, 나머지는 PRIMARY" 조합은 B 2.83°(−0.84), C2 2.22°(−1.23)로 좋아 보인다. 이 조합은 B 결과를 보고 고른 것이라 사전에 정한 규칙에 의한 판정이 아니다. 채택하려면 규칙을 먼저 고정하고 새 주행 데이터로 확인해야 한다. 이 폴더의 결과로는 판정을 바꾸지 않는다(최종 판정: 채택 안 함).

다시 해보기 (`<pub>` = `research/awpl_rxlevel_recal_mw_20261213`(out/ 포함), `<v3>` = `band_m88_m95/build_variant.py` 출력):

1. `python -I trace_b.py <pub> <stage> <work>/cur.pkl B CURRENT 7.309` (`pri.pkl` PRIMARY 9.135331488660945, `pri_fix.pkl` PRIMARY 7.309, `v3.pkl`은 `<v3>` PRIMARY 9.107716020165526)
2. `python -I summarize_trace.py <work>`
3. `python -I run_swaps.py <pub> <v3> <stage> 4` (42개 실행, 4코어 약 1분)
4. `python -I pull.py <pub> <v3> <stage>`, `python -I curves.py <pub> <v3> <stage>`

`trace_windows60.csv`의 정의: seed마다 창 안의 RMS / 부호 있는 오차 median / s update heading 보정 합을 구한 뒤 20개 seed의 median.
