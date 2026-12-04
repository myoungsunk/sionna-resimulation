# PALO 첫 경로 펄스에서의 편파 왜곡과 헤딩 일관성

## 결과 읽기

복도 R2/R4/R5의 고유 RF 패킷 3,136개와 Office O01/O02/O03의 811개를 사용한 Sionna RT 분석이다. FP 검출은 native O30(가장 강한 RX 포트의 30% 상승 에지)을 사용했다. 두 포트 전력을 같은 탭에서 읽어 s=(P_A−P_B)/(P_A+P_B)를 계산했다. 모든 수신 특징은 Full 응답만 사용한다. Office의 직접경로가 실제로 존재하는 575개 패킷에서 왜곡을 채점했다. 직접경로가 없는 O03 236개는 원래 파일에 남겨 두고 이 채점에서 제외했다. 복도의 세 경로는 같은 실내 환경이고, 20개 센서 시드는 같은 RF를 재사용한다.

| 질문 | 결과 파일 | 해석 |
|---|---|---|
| FP 안에서 XPR과 지연이 요동치는가 | pulse/metrics/univariate.csv, pulse/metrics/external_gates.csv | Full과 독립 LoS 검출기 차이, 같은 탭 부분집합 포함 |
| 다른 공간에서 큰 오차를 찾는가 | pulse/metrics/external_models.csv, pulse/metrics/external_scale.csv | 출발 공간에서만 학습하고 다른 공간에서 순위·크기·포함률 평가 |
| 직접파와 시간상 겹친 경로 자체가 s를 얼마나 바꾸는가 | physical/office_path_ablation.csv, physical/office_physical_qs_metrics.csv | 고정된 Full FP에서 지연이 가까운 경로를 제거한 후 s를 비교 |
| 지난 헤딩과 현재 s가 얼마나 어긋나는가 | innovation/metrics/scores.csv, innovation/metrics/joint_loro.csv | 현재 range와 s를 넣기 전의 FFD 예측과 실제 s의 불일치 |
| 왜곡이 큰 패킷을 거르면 헤딩이 개선되는가 | innovation/metrics/heading_one_step.csv | 매 스텝의 기존 사전상태를 고정한 즉시 업데이트 비교. 궤적 전체를 다시 최적화한 결과는 별도 검증 대상 |

## 지연이 가까운 경로의 제거

Office 42개 배치 전부에서 257개 주파수별 개별 복소 경로 계수와 지연을 사용했다. 원래 시뮬레이터의 TX0, 두 RX 포트를 사용해 Σ a·exp(−j2πfτ)를 재구성했다. 배치 최대 진폭으로 정규화한 절대 최대 오차는 Full ≤3.05×10⁻¹⁶, Direct ≤1.33×10⁻¹⁶이었다. 직경로가 있는 각 주파수에서 상호작용을 가진 비직접 경로 중 0 ≤ τ−τ_LOS ≤ 1/(f_max−f_min) ≃ 2.0032 ns인 것을 제거했다. 이 시간 한계는 실험을 위해 정한 대역폭 기반 분해능 기준이다. 중심 주파수에서 자격을 갖춘 각 패킷에 이런 경로가 1–4개 있었다.

주 레이블은 Δs_near=s_Full(k_F)−s_Full−near(k_F)이다. 탭을 옮기지 않고 나머지 경로와의 복소 간섭을 포함한 제거 효과를 측정한다. 보조 레이블은 s_direct+near(k_F)−s_direct(k_F)이다. 다른 열에 저장한 원래 Full−LoS 오차는 각 채널의 검출기를 각각 실행한 결과다. 경로 효과는 전력비에서 일반적으로 가산되지 않는다. 입사각 차이나 반사체가 일으킨 전자기적 편파 회전량을 직접 측정한 값으로 해석할 수 없다.

최소 위험 점수의 입력은 |s_FP|와 첫 펄스의 합산 전력 RMS 시간 폭(단위 ns)이다. 복도의 |s_Full−s_LoS|>0.05를 표적으로 표준화와 로지스틱 회귀를 학습했다. 정확한 계수, 낮음·중간·높음의 출발 공간 경계와 Office에서 각 구간의 경험적 오차는 physical/score_parameters.json과 physical/fixed_risk_tiers.csv에 있다. 로지스틱 출력은 다른 환경에서 순위를 매기는 점수로 사용했다. 다른 환경의 보정 후 잔차 확률이나 FG 공분산으로의 변환은 별도 보정이 필요하다.

## 재현

pulse/README_REPRODUCE.md와 innovation/README.md에 두 실험의 상세 재현 절차를 수록했다. physical/에는 원래 원시 H를 내려받지 않고도 경로 제거 결과와 특징 점수 사이의 관계를 다시 계산할 수 있는 패킷별 표가 있다. 아래 명령은 이 ZIP의 최상위 폴더에서 실행한다.

```bash
python physical/compare.py pulse/metrics/packets.csv.gz physical/office_path_ablation.csv physical
python physical/export_score.py pulse/metrics/packets.csv.gz physical/office_los_qs_per_packet.csv.gz physical
```

개별 경로에서 다시 시작하려면 pulse/README_REPRODUCE.md의 방법으로 pulse/inputs에 O01_M0, O02_M0, O03_M0 원본을 준비한다. 같은 Office 릴리스의 OFFICE_M0_RAW_VALIDATION.tar.gz를 내려받아 raw/BATCHES 아래에 해제한다. 원시 경로 묶음의 SHA-256은 c792df0a6ac68457c1c75e8d1cf012ce5894527520aa69bf7f569de6fb70232d이다. [Office 원본 릴리스](https://github.com/myoungsunk/sionna-resimulation/releases/tag/office-m0-rf-20261026-complete)

```bash
python physical/recompose.py raw pulse/inputs physical/derived
python physical/score_ablation.py physical/derived pulse/inputs physical/office_path_ablation.csv
python physical/compare.py pulse/metrics/packets.csv.gz physical/office_path_ablation.csv physical
python physical/export_score.py pulse/metrics/packets.csv.gz physical/office_los_qs_per_packet.csv.gz physical
python physical/plot_pulses.py physical/office_los_qs_per_packet.csv.gz physical/derived pulse/inputs physical/pulse_examples.png
```

예시 그림의 두 패킷은 XPR 가설의 양방향 반례를 보이기 위해 선택했다. 모든 판별 지표는 지정된 전체 표본으로 계산했다. 0.05는 무차원 s 단위로 정한 연구용 사건 문턱이다.

[기존 FG 검증 패키지](https://github.com/myoungsunk/sionna-resimulation/blob/98c7b1b7527d9a57e96065001f8f025f06c15afe/research/FG_V1_20261128/package_20261201/REPORT_VERIFICATION_20261201.md) · [기존 FP 왜곡 원보고서](https://github.com/myoungsunk/sionna-resimulation/blob/ac4b85fadd8c285d29432bbe6c5cb261f12845f3/research/FP_DISTORTION_RESULTS_20261109/REPORT_KO.md)
