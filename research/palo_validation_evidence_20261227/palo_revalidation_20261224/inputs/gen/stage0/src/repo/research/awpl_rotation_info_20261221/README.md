# 전역 회전 방향에 대한 편파 정보량 (2026-12-21)

질문: 앵커를 중심으로 궤적 전체가 δ만큼 도는 방향 g에 대해, dual-LP 관측 s가 주는 정보량 I_rotation = (H_s g)²/σ_s²는 어디서 크고 어디서 부족한가. 다중경로가 잘못된 회전 정보를 주는가. 독립 heading 민감도 ∂s/∂ψ와는 어떻게 다른가.

g = ∂(x, y, ψ)/∂δ = [−(y − y_a), x − x_a, 1]. 거리 관측은 앵커까지의 거리만 보므로 **H_r g = 0이 정확히 성립**하고, 회전 정보는 전부 s에서 옵니다. σ_s²는 C6 필터가 쓰는 R_ss = κ_s V_s(수평 거리 보간, κ_s 8.76)를 그대로 썼습니다.

각 결과에 출처를 붙였습니다: **[측정]** 실측 s와 M4 station 모델, **[SIM-FFD]** HFSS FFD로 계산한 LoS 전용 모델, **[SIM-RT]** Sionna RT(다중경로 포함), **[측정 pose]** 실측 참값 pose 위에서 계산한 시뮬레이션.

## 결과 요약

**회전 정보량은 위치보다 heading에 더 크게 좌우됩니다. 로봇이 복도 축(0°/90°/180°/270°)과 7.5° 이내로 달릴 때 s 하나의 회전 정보는 대각선(45°)일 때의 약 1/10이고, Loop 주행은 시간의 86%를 그 방향으로 달렸습니다.**

1. **어디서 회전 모호성이 풀리는가**
   - [SIM-FFD] heading 평균 기준으로 update 하나의 σ_δ는 앵커 1.5 m 안에서 22–28°, 2.4 m 밖에서 37–40°입니다(|dy| ≤ 0.6 m에서 22.4–39.3°). 가장 좋은 곳은 앵커에서 −x 쪽 0.5–1.5 m이고, 앵커 바로 아래보다 약 1° 좋은 정도입니다([지도](figures/sim_rotation_info_maps.png) 위).
   - [측정] M4 station 모델로는 앵커 ±1.8 m 안에서 25–33°/update, 2.1 m 밖에서는 contrast η가 0.44–0.80으로 떨어져 40–82°/update입니다([station_axis_info.csv](results/station_axis_info.csv)).
   - [측정] 주행 전체를 모으면 s만으로 회전의 CRLB는 Loop 0.97°, Zigzag 0.67°, B 1.30°까지 내려갑니다. Zigzag는 368 s로 Loop(1446 s)보다 짧은데도 더 작습니다. update당 평균 I_rot이 Zigzag 5.95, Loop 0.74, B 0.77(1/rad²)로 8배 차이가 나기 때문입니다([meas_drive_summary.csv](results/meas_drive_summary.csv)).
   - **180° 회전(앵커 반대편으로 옮기고 heading +180°)은 range로는 전혀 구별되지 않고, s로도 앵커 근처에서는 거의 구별되지 않습니다.** [SIM-FFD] 이 회전에 대한 s 차이의 rms가 앵커 0.5 m에서 0.12, 1 m에서 0.21, 2 m에서 0.30입니다. 이 차이는 안테나 패턴의 비대칭(ψ0가 −d 쪽 −4°, +d 쪽 +9°) 때문에만 생깁니다. [측정] 주행 전체의 ambiguity function에서 δ = 180°의 ΔJ는 Loop 244, Zigzag 191, B 135로 기각되지만, ±90°(ΔJ 1390–27000)보다 훨씬 약합니다([그림](figures/drive_ambiguity_function.png)).

2. **어느 방향에서 정보가 부족한가**
   - [SIM-FFD] ∂s/∂ψ와 H_s g가 0이 되는 heading은 ψ0 + {0, 90, 180, 270}°이고, 이 복도에서 ψ0는 −4°…+9°라 거의 복도 축 방향입니다. heading이 축에서 0–7.5° 떨어진 구간의 평균 I_rot은 0.55(σ 77°/update), 37.5–45°는 7.1(σ 21°/update)입니다([그림](figures/info_vs_heading_offset.png)).
   - [측정] Loop는 epoch의 86%, B는 82%가 축 7.5° 이내였고, Zigzag는 78%가 37.5–45°였습니다. Loop와 B에서 회전 정보의 절반(47%, 46%)이 그 축 방향 epoch에서, 나머지는 주로 사각형 끝의 회전 구간(|dx| ≈ 2 m)에서 나왔습니다([heading_bins.csv](results/heading_bins.csv)). 60 s window CRLB도 앵커 근처 직진 window는 7–17°, 끝단 회전 window는 3–5°입니다([그림](figures/drive_crlb_and_pull.png) 위).
   - 측정 M4의 ψ0는 −25°…+16°로 LoS보다 넓게 흩어져서, 먼 station에서는 null 방향이 축에서 최대 25° 벗어납니다.

3. **다중경로가 잘못된 회전 정보를 주는가**
   - [SIM-RT] **분해된 첫 경로에서는 거의 아닙니다.** B와 Zigzag의 실측 pose 3755개에서 첫 경로 s(모든 경로)와 LoS 전용 s의 차이는 rms 0.021, 0.026이고, 이것을 회전 방향으로 투영하면 −0.2°, −0.06°(구간별 최대 −0.37°)입니다. Total power를 쓰면 영향이 커집니다(on-axis η가 −3 m에서 0.63까지 떨어짐, [그림](figures/multipath_and_place_pull.png) 왼쪽).
   - [SIM-RT] **더 큰 오류원은 station 모델에 y 의존성이 없다는 점입니다.** RT 중앙선 sweep으로 만든 station 모델을 실측 주행 pose(y ±0.4 m)에 쓰면 잔차 rms가 0.10–0.12이고, 회전 방향 투영이 B 전체 −4.5°, B far −6.8°입니다([rt_drive_summary.csv](results/rt_drive_summary.csv)).
   - [측정] 실측 잔차 s − h_M4의 회전 방향 투영(rotation pull, 30 s block bootstrap 95% 구간)은 Loop mid +7.6° [3.5, 10.8], Loop far −4.4° [−6.1, −2.1], Zigzag near +1.9° [0.3, 2.6]로 0이 아니고, 나머지 구간은 0을 포함합니다. 0.5 m × lane bin(J ≥ 50)으로 나누면 Loop 9개 중 6개, Zigzag 10개 중 6개, B 6개 중 4개가 유의하게 0이 아니고 범위는 −10°…+18°입니다([place_pull_bins.csv](results/place_pull_bins.csv)).
   - [측정 vs SIM-RT] 같은 bin에서 실측 pull과 RT station 모델 pull의 상관은 0.18(16개 bin)이고, 주행 전체 잔차 rms가 실측 0.21(B), 0.23(Zigzag)으로 RT station 모델 잔차 0.10, 0.12의 약 2배입니다. **실측의 잘못된 회전 정보는 RT 장면에 없는 요인(로봇 본체, 하드웨어, 장면에 없는 산란체)에서 주로 오는 것으로 보입니다.** 이 결론은 RT 장면 정확도에 기댄 추정입니다.
   - [측정] 실측 s와 M4 모델의 ambiguity function 최소점이 Loop δ = +5°, B +3°, Zigzag 0°입니다. 별도 분석(awpl_heading_rmse_vs_axes)의 H2 signed e_ψ median은 Loop +4.6°(e_α +5.5°), Zigzag +1.2°, B −2.3°입니다. **Loop는 H2의 잔류 회전 오차가 측정 모델이 선호하는 회전과 같은 부호·크기이고, B는 부호가 다릅니다.**

4. **독립 heading 민감도와 전역 회전 민감도의 차이**
   - H_s g = ∂s/∂ψ + ∂s/∂φ|_ψ 입니다(φ: 앵커에서 본 방위각). 둘째 항은 heading을 고정하고 앵커 둘레로 위치만 옮길 때의 변화이고, 앵커 편파축이 세계에 고정되어 있어서 생깁니다. LoS 모델에서 H_s g = −∂s/∂γ(앵커 편파 방위각)가 수치 오차 2×10⁻¹³로 성립함을 확인했습니다.
   - [SIM-FFD] 이 항의 rms는 앵커 바로 아래 0.02, 1 m 0.15, 3.4 m 0.33이고, ∂s/∂ψ rms(약 1.3–1.4)와 위상이 달라 더해지거나 빠집니다. sweep 직선 위에서 heading 평균 I_rot/I_ψ는 앵커 −x 쪽 0.97–1.19, +x 쪽 0.79–0.97입니다(|dx| ≤ 2.5 m, |dy| ≤ 0.6 m에서 0.73–1.20). null heading 이동은 median 0.6°, |dx| ≤ 2.5 m에서 최대 6.7°입니다([그림](figures/sim_sensitivity_vs_heading.png)).
   - **C6 필터는 이 항을 모릅니다.** M4는 x만의 함수라 필터의 H_s g = ∂s/∂ψ − (y − y_a) ∂s/∂x이고 (x − x_a) ∂s/∂y 항이 없습니다. [측정 pose] 실측 주행 pose에서 빠진 항의 크기는 ∂s/∂ψ rms의 Loop 23%, B 24%, Zigzag 12%입니다.
   - [측정 pose] 앵커 근처(|dx| < 0.8 m)에서 Loop·B의 필터 H_s g와 LoS H_s g의 부호가 52–54%만 일치합니다. heading이 null 근처라 ∂s/∂ψ 자체가 작고(|∂s/∂ψ| < 0.3인 epoch 62–63%) ψ0 몇 도 차이로 부호가 바뀌기 때문입니다. **이 구간의 s update는 회전을 어느 쪽으로든 밀 수 있습니다.** Zigzag는 97%가 일치합니다.

## 그림

| 파일 | 내용 | 출처 |
|---|---|---|
| [sim_rotation_info_maps.png](figures/sim_rotation_info_maps.png) | (x, y) 지도: heading 평균 σ_δ/update, I_rot/I_ψ, 180° 회전 Δs. Loop·Zigzag 참값 경로 겹침 | SIM-FFD |
| [sim_sensitivity_vs_heading.png](figures/sim_sensitivity_vs_heading.png) | 6개 위치에서 ∂s/∂ψ, H_s g, 접선 항 vs heading | SIM-FFD |
| [info_vs_heading_offset.png](figures/info_vs_heading_offset.png) | 복도 축에서 떨어진 각도별 평균 I_rot, 주행별 시간 비율 | SIM-FFD, 측정 |
| [drive_crlb_and_pull.png](figures/drive_crlb_and_pull.png) | 주행 중 누적 회전 CRLB, 60 s window rotation pull | 측정(실선), SIM-FFD(점선) |
| [drive_ambiguity_function.png](figures/drive_ambiguity_function.png) | δ ∈ [−180°, 180°] ambiguity function | 측정 M4, SIM-FFD |
| [multipath_and_place_pull.png](figures/multipath_and_place_pull.png) | on-axis η·ψ0(RT LoS, FFD LoS, RT 첫 경로, RT total, 측정), 위치 bin별 rotation pull | SIM-RT, SIM-FFD, 측정 |

모든 그림에 PDF가 같이 있습니다.

## 방법

### 측정 모델 (C6 그대로)

- M4 station 모델(22 station, PRIMARY), R_ss = κ_s V_s, 앵커 (3.311, 0.010) m, 높이차 1.568 m. 파일은 [awpl_heading_rmse_vs_axes_20261221/c6_snapshot](../awpl_heading_rmse_vs_axes_20261221/c6_snapshot)의 것을 읽기만 했고 새로 맞춘 모델은 없습니다.
- 주행: Loop, Zigzag(Paper 1, C6 입력), B(보조, 같은 폴더의 supplementary_inputs). C6 window 안에서 s가 있는 epoch 전부(4724, 1215, 2535개). 참값은 map ICP.

### SIM-FFD: LoS 전용 모델 ([code/ffd_los.py](code/ffd_los.py))

- 태그: HFSS LP_±45 FFD(저장소 root의 Git LFS bank, 257 bin 중 8번째마다 33 bin, 6.25–6.75 GHz), 위를 향함, 로컬 x = 로봇 전방, heading ψ만큼 z축 회전.
- 앵커: 같은 안테나의 LP_+45 포트, 아래를 향함(로컬 x축 180° 회전). 포트 전압 V = E_anchor(k)·E_tag(−k)(세계 좌표, 상호성), Q = 대역 평균 |V|², s = (Q₋ − Q₊)/(Q₋ + Q₊)(측정 포트 A = HFSS LP_−45).
- **좌표·부호 확인**: 이 설정이 26개 station에서 Sionna RT LoS fit을 η rms 0.009, ψ0 rms 0.18°로 재현합니다. 나머지 세 조합(뒤집는 축, 부호)은 ψ0가 10–90° 틀립니다([sim_frame_check_vs_rt_los.csv](results/sim_frame_check_vs_rt_los.csv)). 실측 주행 pose(off-axis)에서도 RT LoS 첫 경로 s와 rms 0.034(B), 0.046(Zigzag), 상관 0.999, 0.991입니다.
- 이 모델은 RT와 같은 앵커 편파 방향(ψ0 ≈ 0)을 씁니다. 실측 nadir ψ0는 +4°입니다. 민감도 크기에는 영향이 없고 null 방향이 몇 도 옮겨집니다.
- 격자: dx −3.6…3.8 m, dy −0.9…0.9 m(0.1 m), ψ 5° 간격. 미분은 ±0.5° 회전, ±1 cm 이동의 중앙 차분.

### SIM-RT: 실측 pose 위의 RT ([code/rt_drive.py](code/rt_drive.py))

- 입력: `data/f6-meastraj-rt-20261212` 브랜치의 F6_RF_PACKAGE_MEASTRAJ_20261212(B, C2의 모든 참값 pose에서 H_full, H_LoS). sha256이 패키지 SHA256SUMS와 같은 것을 확인했습니다.
- 첫 경로 처리: `run_meastraj_filter.py`(analysis/awpl-rt-vs-meas-xpol-20261213)의 `fp_obs` 그대로(TX0, Hann, 4배 zero-padding IFFT, 30 % leading edge).
- RT station 모델: [inputs/station_pose_vs_rt.csv](inputs/station_pose_vs_rt.csv)의 RT 중앙선 sweep(첫 경로, 모든 경로)에 station마다 c0 + a cos2ψ + b sin2ψ를 맞추고 M4와 같은 방식으로 x만으로 보간. RT 안에서 "중앙선에서 교정하고 off-axis로 달리는" 상황을 흉내 낸 것입니다.

### 지표

- **I_rot = (H_s g)²/R_ss, I_ψ = (∂s/∂ψ)²/R_ss** (update 하나, 1/rad²). σ_δ/update = 1/√I_rot.
- **누적 CRLB**: σ_δ(t) = 1/√Σ I_rot. R_ss에 κ_s가 이미 들어 있어 연속 packet 상관을 반영합니다. heading·위치 상태와의 상관, DR prior는 넣지 않았으므로 "s만으로 회전 하나를 추정할 때"의 하한입니다.
- **Rotation pull**: b = Σ(H_s g · e/R)/Σ((H_s g)²/R), e = 관측 − 모델(참값 pose). 참값 궤적을 앵커 둘레로 돌릴 때 잔차가 선호하는 회전각입니다. 모델이 맞으면 0 ± CRLB. 구간은 30 s block bootstrap(2000회).
- **Ambiguity function**: ΔJ(δ) = Σ (s − h(R(δ)p, ψ + δ))²/R − (δ = 0 값). 측정은 M4(필터가 회전된 pose에서 계산하는 값, y 무시), SIM-FFD는 잡음 없는 자기 일관 값(epoch 2개에 하나 계산 후 2배).

## 한계

- 참값 heading 자체의 오차(ICP, 0.5–2° 수준)가 rotation pull에 섞여 있습니다. pull 몇 도 이하는 참값 오차와 구별하지 않았습니다.
- Rotation pull과 CRLB는 선형화한 값입니다. 필터의 실제 회전 오차에는 DR, b_g, gate, range가 함께 작용합니다. "Loop H2 오차와 부호·크기가 같다"는 일치를 보인 것이지 원인을 증명한 것은 아닙니다.
- SIM-RT는 B와 Zigzag만 있습니다(Loop RT 패키지 없음). RT 장면은 기존 F6 장면 그대로이며 로봇 본체는 들어 있지 않습니다.
- SIM-FFD는 LoS 하나만 봅니다. 앵커가 태그와 같은 안테나라는 가정은 RT 장면 설정과 같고, RT LoS 재현으로 확인했지만 실제 앵커 패턴을 따로 측정한 것은 아닙니다.
- 측정 station sweep은 중앙선(φ = 0, 180°)에만 있어서 ∂s/∂y, 즉 접선 항을 측정에서 직접 얻을 수 없습니다. 접선 항의 크기는 SIM-FFD 값입니다.
- 180° 회전 구별은 안테나·환경 비대칭에만 기대므로 설치가 바뀌면 달라질 수 있습니다.
- 이 폴더는 측정 주행을 새로 하지 않았고 EKF를 다시 돌리지 않았습니다.

## 재현

```sh
# 저장소 root에서, 큰 입력(FFD bank 2개, RT H 4개)을 /home/user/work 아래로 받기 (git-lfs 필요)
sh research/awpl_rotation_info_20261221/code/prep_inputs.sh
cd research/awpl_rotation_info_20261221
python -B code/sim_map.py      # SIM-FFD 격자, 약 20 s
python -B code/meas_drive.py   # 측정 주행, 약 25 s
python -B code/rt_drive.py     # SIM-RT 주행
python -B code/bins.py         # heading·station·위치 표
python -B code/plots.py        # figures/
```

Linux, Python 3.13, NumPy 2.5.3, pandas 3.0.5, matplotlib 3.11.2에서 실행했습니다. 큰 입력의 경로는 [code/common.py](code/common.py)의 `WORK`입니다. 이 폴더는 같은 브랜치의 `research/awpl_heading_rmse_vs_axes_20261221/`(C6 snapshot, B 입력)을 읽습니다.

## 파일

| 파일 | 내용 | 출처 |
|---|---|---|
| [results/sim_frame_check_vs_rt_los.csv](results/sim_frame_check_vs_rt_los.csv) | 26 station: FFD LoS fit vs RT LoS·첫 경로·total·측정 fit | SIM-FFD, SIM-RT, 측정 |
| results/sim_grid_los.csv.gz | 격자 pose마다 s, ∂s/∂ψ, H_s g, 접선 항, ∂s/∂ρ, 180° 회전 s, R_ss, I_rot, I_ψ | SIM-FFD |
| [results/sim_map_summary.csv](results/sim_map_summary.csv) | 위치마다 heading 평균 정보량, σ_δ/update, 비율, 180° 차이 | SIM-FFD |
| [results/sim_null_headings.csv](results/sim_null_headings.csv) | H_s g와 ∂s/∂ψ가 0이 되는 heading(dy 0, ±0.3, ±0.6 m) | SIM-FFD |
| [results/station_axis_info.csv](results/station_axis_info.csv) | C6 station별 M4 η·ψ0·null heading·σ/update와 LoS 값 | 측정, SIM-FFD |
| results/meas_drive_epochs.csv.gz | epoch별 참값 pose, s, h_M4, 잔차, 필터·LoS 민감도, R | 측정 pose |
| [results/meas_drive_summary.csv](results/meas_drive_summary.csv) | 주행 × 구간: 정보량, CRLB, rotation pull과 95% 구간, 부호 일치율 | 측정 |
| [results/meas_drive_windows_60s.csv](results/meas_drive_windows_60s.csv) | 60 s window: 위치, 축 방향 비율, 정보량, CRLB, pull | 측정 |
| [results/meas_drive_ambiguity.csv](results/meas_drive_ambiguity.csv) | δ별 ambiguity function | 측정, SIM-FFD |
| [results/heading_bins.csv](results/heading_bins.csv) | 축에서 떨어진 각도 bin별 정보량과 시간 비율 | SIM-FFD, 측정 |
| [results/place_pull_bins.csv](results/place_pull_bins.csv) | 0.5 m × lane bin: 정보량, CRLB, 측정 pull(95% 구간), RT pull 두 가지 | 측정, SIM-RT |
| results/rt_drive_epochs.csv.gz, [results/rt_drive_summary.csv](results/rt_drive_summary.csv) | RT 첫 경로 s(full, LoS), LoS 모델, RT station 모델, 잔차와 pull | SIM-RT |
| [results/rt_station_model_fp_full.csv](results/rt_station_model_fp_full.csv) | RT 중앙선 sweep에 맞춘 station 계수 | SIM-RT |
| inputs/ | 다른 브랜치·작업에서 가져온 작은 CSV 2개(원본 이름 유지) | SIM-RT, 측정 |
| [SHA256SUMS](SHA256SUMS) | 이 폴더 파일의 SHA-256 | |
