# Office Track 3B 정확도 평가

**No-Go.** 복도에서 보정한 `Cor_M3_global_0shot`과 `C_GM5_default`의 조합은 명목 `DR_Legacy`에서 거리 기준선보다 오차가 컸고, 명목 `DR_PostZUPT`에서는 35 cm·6° 기준을 초과했다. 두 `HW_SEVERE` 조건에서는 동일 정책의 M0와 LUT5보다 두 RMSE가 낮았으나 gross 0건 기준을 충족하지 못했다. 판정에 사용한 기준은 사전에 고정했다.

| 조건 | XY RMSE (cm) | 헤딩 RMSE (°) | Gross |
|---|---:|---:|---:|
| `HW_NOMINAL / DR_Legacy` | 45.96 | 5.86 | 18 |
| `HW_NOMINAL / DR_PostZUPT` | 49.22 | 6.37 | 16 |
| `HW_SEVERE / DR_Legacy` | 60.45 | 6.64 | 20 |
| `HW_SEVERE / DR_PostZUPT` | 61.96 | 7.10 | 19 |

명목 `DR_Legacy`의 `Range_only`는 22.17 cm / 2.62° / gross 0건이다. 기본 GM5와의 차이는 **+23.79 cm / +3.24°**이며 시드 짝지은 95% 신뢰구간은 각각 **[+18.43, +29.14] cm**, **[+2.82, +3.66]°**다. 표의 기본 GM5 gross는 전부 O02에서 발생했다. Gross는 시드·궤적 단위 실패 합계다. [요약](../results/track3b_summary.csv) · [시드·궤적 원자료](../results/track3b_by_route.csv.gz) · [부트스트랩](../results/track3b_bootstrap.csv)

## 5-state 잔차와 민감도

명목의 두 DR 조건에서 기본 GM5의 정규화 혁신 lag-1은 **0.845–0.849**였다. 추정 $b_s$와 기준 자세의 모델 잔차 간 상관은 **0.54–0.56**이었다. 기준 잔차는 관측 편파값에서 기준 자세의 동결 모델 예측을 뺀 값이다. $L_c=0.5$ m에서는 명목 두 조건의 gross가 각각 9건·8건으로 감소했다. 기본 정책은 $L_c=1.0$ m, 백색 표준편차 0.03으로 평가했다. 편파 NIS 게이트는 선택 사항이므로 이 실행에서 비활성화했다. [잔차·혁신 진단](../results/track3b_bs_diagnostics.csv.gz)

## 분산 보정 비교

명목 `DR_Legacy`에서 Zero-shot + `A_Bartlett`은 **17.82 cm / 2.60° / gross 0건**이었다. 동일 정책의 LUT5 대비 차이는 **−14.47 cm / −1.91°**였으며 95% 신뢰구간은 **[−17.97, −10.96] cm**, **[−2.13, −1.65]°**였다. Range_only 대비 차이의 두 신뢰구간은 0을 포함했다. 명목 `DR_PostZUPT`에서는 A가 **36.53 cm / 4.48° / gross 5건**, B가 **31.20 cm / 4.01° / gross 1건**이었다. 같은 B 정책의 M0는 **22.71 cm / 3.71° / gross 0건**이었다. 신뢰구간은 세 궤적을 고정하고 시드를 짝지어 재표본화했다. [정책별 집계](../results/track3b_summary.csv) · [짝지은 비교](../results/track3b_bootstrap.csv)

## 사전 검증과 재현성

5→4 퇴화 조건의 최대 RMSE 차이는 **2.84 × 10⁻¹⁴**였고 시드 10의 상태·공분산 추적 차이는 0이었다. 위치·헤딩 차분은 각각 10⁻⁶ m·10⁻⁶ rad이며, 원래 M0 채널 조인, 야코비안, 레거시 회귀 및 Track 3의 동결 파일 9종 해시를 확인했다. 무결성은 보조 지표로 집계했다. [검증 기록](../results/track3b_parity.json)
