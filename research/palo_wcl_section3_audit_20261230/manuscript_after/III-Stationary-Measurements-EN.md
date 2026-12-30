---
title: "III. Experimental Characterization and Spatial Calibration"
section: III
date: 2026-12-30
revision: r2
status: draft
language: en
target_journal: IEEE Wireless Communications Letters
tags: [manuscript, wcl, polarization]
---

# Power-Only Heading Observation via Polarization for Single-Anchor UWB Localization

[[I-Introduction-EN|I]] · [[II-Common-Rotation-EN|II]] · [[III-Stationary-Measurements-EN|III]] · [[III-Stationary-Measurements-KO|국문 전용]] · [[07-WCL-III-Evidence-KO|검산 및 분량]] · [[WCL-I-III-Proof.pdf|IEEE 조판본]]

## III. Experimental Characterization and Spatial Calibration

### A. Measurement Setup and Response Characterization

A ceiling antenna polarized at $+45^\circ$ illuminated a tag with $\pm45^\circ$ ports on a mobile robot, with $H=1.568$ m. One DWM1000 receiver sampled the ports on UWB channel 5 in alternating ABA and BAB sequences. We used the receiver's power estimate for the first detected path. To compensate for receiver gain compression, we added a calibrated correction indexed by total received power to each first-path reading in dBm. For each transaction, we averaged repeated readings of a port in dBm, converted each port mean $p_i$ to $P_i=10^{p_i/10}$ mW, and computed (2). We then averaged the contrasts at each pose.

> [!quote]- 국문 대응
> 천장 앵커의 송신 편파는 $+45^\circ$이고 이동 로봇 태그의 두 포트는 $\pm45^\circ$이며 높이 차는 $H=1.568$ m이다. 단일 DWM1000 수신기가 UWB 채널 5에서 ABA와 BAB 순서를 번갈아 두 포트를 측정했다. 첫 경로 전력은 수신기가 처음 검출한 경로에 대해 추정한 전력이다. 수신기의 이득 압축을 보상하기 위해 총 수신전력에 따라 미리 정한 보정량을 각 첫 경로 측정값에 dBm 단위로 더했다. 한 트랜잭션 안에서 같은 포트의 반복 측정값을 dBm 단위로 평균한 뒤, 각 포트 평균 $p_i$를 $P_i=10^{p_i/10}$ mW로 변환하여 식 (2)를 계산했다. 같은 자세에서 얻은 전력차를 평균해 관측값으로 사용했다.

At each stop we sampled 36 nominal headings at $10^\circ$ intervals. LiDAR wall fits established the corridor frame for the off-center sweeps. We calibrated (3) by least squares using 895 valid poses from 26 sweeps at 22 centerline stops (R5). The calibration and driving experiments were separated by approximately two to three weeks. The off-center set comprised 24 A1 and 11 A2 stops. Every A2 stop was paired with the A1 stop at the same corridor position (within 4.1 cm), giving 11 lateral pairs [Fig. 2(a)].

> [!quote]- 국문 대응
> 각 정차점에서 명목상 $10^\circ$ 간격으로 36개 헤딩을 측정했다. 중심선 밖의 회전 측정에서는 LiDAR로 복도 벽을 적합해 복도 기준 좌표계를 정했다. 중심선 R5의 22곳에서 26회 측정한 유효 자세 895개로 식 (3)의 계수를 최소제곱법으로 구했다. 보정과 주행 실험의 간격은 약 2~3주였다. 중심선 밖 정차점은 A1 24곳과 A2 11곳이다. A2의 11곳 모두를 복도 방향 위치가 같은(차이 4.1 cm 이내) A1 정차점과 짝지어 좌우 대응 11쌍을 구성했다[그림 2(a)].

To check the angular fit separately, we fitted (3) at each off-center stop to alternating nominal heading slots and predicted the other slots, then exchanged the two sets. Over 1,175 valid poses, the root-mean-square error (RMSE) was 0.614 for the training mean at each stop and 0.247 for (3). These local fits were excluded from the centerline calibration.

> [!quote]- 국문 대응
> 각도에 따른 응답 형태를 따로 확인하기 위해 중심선 밖 각 정차점에서 명목 헤딩의 짝수 번째 슬롯으로 식 (3)을 적합하고 홀수 번째 슬롯을 예측한 뒤 두 집합을 교환했다. 유효 자세 1,175개에 대한 평균제곱근오차(RMSE)는 정차점별 학습 표본 평균을 사용하면 0.614, 식 (3)을 사용하면 0.247이었다. 이 국소 적합값은 중심선 보정에 사용하지 않았다.

![[03_Research/EKF/wcl/figures/Fig2-Axis.png|1100]]

**Fig. 2.** (a) Calibration stops (R5) and off-center stops (A1, A2). Lines join the 11 pairs. (b) Bearing and fitted axis changes from A2 to A1. (c) Centerline axis profile and independently fitted off-center axes. The dashed line denotes the shared axis and the dotted extension holds the endpoint value.

> [!quote]- 국문 대응
> **그림 2.** (a) 중심선 보정점(R5)과 중심선 밖 정차점(A1, A2). 선은 대응점 11쌍을 연결한다. (b) A2에서 A1으로 옮길 때의 방위각과 적합 유효축의 변화. (c) 중심선 축 분포와 각 중심선 밖 정차점에서 별도로 적합한 축. 파선은 공통축이고 점선은 보정 구간 끝값을 유지한 부분이다.

### B. Axis Rotation With Bearing

For a lateral pair, let $\alpha=\Delta\phi$ denote the bearing change from A2 to A1 and wrap the fitted axis change $\Delta\chi$ modulo $\pi$ to $[-90^\circ,90^\circ)$. Pattern-based ray tracing at equal radii gave first-path ratios $\Delta\chi/\Delta\phi$ from $-0.14$ to $0.17$. The measured ratios ranged from $-0.37$ to $0.28$. The rms axis discrepancies were $4.60^\circ$ relative to zero change and $34.95^\circ$ relative to co-rotation [Fig. 2(b)].

> [!quote]- 국문 대응
> 각 좌우 쌍에서 A2에서 A1으로의 방위각 변화를 $\alpha=\Delta\phi$라 두고, 적합한 유효축 차이 $\Delta\chi$를 $\pi$ 주기로 $[-90^\circ,90^\circ)$에 접었다. 안테나 패턴을 반영한 동일 반경 광선 추적에서 첫 경로의 $\Delta\chi/\Delta\phi$는 $-0.14$부터 $0.17$까지였으며 실측에서는 $-0.37$부터 $0.28$까지였다. 축 변화가 0이라는 예측과 방위각만큼 회전한다는 예측에 대한 축 잔차의 RMS는 각각 $4.60^\circ$와 $34.95^\circ$였다[그림 2(b)].

We also tested the signed contrast change $s_{\rm A1}(\psi+\alpha)-s_{\rm A2}(\psi)$. We aligned the two sweeps by periodic linear interpolation in both directions, limiting interpolation gaps to $25^\circ$. We used the same sampling for the shared centerline response $h_D$ defined in Section III-D. Over 726 matched comparisons weighted equally by pair, the RMSE was 0.603 for a prediction of zero change and 0.240 for $h_D(\psi+\alpha)-h_D(\psi)$.

> [!quote]- 국문 대응
> 공통 회전 전후 전력차의 부호를 포함한 변화량 $s_{\rm A1}(\psi+\alpha)-s_{\rm A2}(\psi)$도 평가했다. 각 차선을 번갈아 기준으로 삼아 상대 차선의 회전 곡선을 주기적으로 선형 보간하되 보간 간격을 $25^\circ$ 이내로 제한했다. III-D에서 정의하는 중심선 공통 응답 $h_D$에도 동일한 표본과 보간을 적용했다. 총 726개의 대응값에서 11쌍 각각에 같은 가중치를 주었을 때, 변화량을 0으로 예측한 RMSE는 0.603이고 $h_D(\psi+\alpha)-h_D(\psi)$로 예측한 RMSE는 0.240이었다.

In all 11 pairs, confined to $u<0$ with radial mismatches up to 6.5 cm, the axis change was closer to zero than to the bearing change. These finite differences do not directly measure the local derivative in (4).

> [!quote]- 국문 대응
> 반경 차가 최대 6.5 cm이고 모두 $u<0$에 위치한 11쌍에서 유효축의 변화는 방위각의 변화보다 0에 더 가까웠다. 이 유한 차분으로 식 (4)의 국소 미분값을 직접 측정할 수는 없다.

### C. Spatial Variation of the Effective Axis

Small lateral shifts leave open whether one axis suffices along the corridor. The 22 centerline axes ranged from $-24.98^\circ$ to $15.56^\circ$ [Fig. 2(c)]. By (5), the shared axis $\bar\chi=-0.75^\circ$ would yield signed heading errors from $-16.32^\circ$ to $24.22^\circ$ for matched offset and amplitude on the same branch.

> [!quote]- 국문 대응
> 좌우 축 차이가 작아도 복도 전체에 하나의 축을 적용할 수 있는지는 따로 확인해야 한다. 중심선 22곳의 축은 $-24.98^\circ$부터 $15.56^\circ$까지 분포했다[그림 2(c)]. 식 (5)에 따르면 오프셋과 진폭이 일치하고 같은 분기에 있을 때 공통축 $\bar\chi=-0.75^\circ$를 사용하면 $-16.32^\circ$부터 $24.22^\circ$까지의 헤딩 오차가 발생할 수 있다.

At each off-center stop $i$, we fitted a single shift $\epsilon_i$ by minimizing $\sum_j[s_{ij}-h_D(\psi_{ij}+\epsilon_i)]^2$ over one period with offset and amplitude fixed. Interpolating unwrapped $2\chi$ along $u$ and halving it gave $\chi_{\rm R5}(u)$. Predicting $\epsilon_i$ by $\bar\chi-\chi_{\rm R5}(u_i)$ reduced the rms shift error from $11.82^\circ$ for zero shift to $5.27^\circ$ across 35 stops. This sweep-level test and the contrast test below share the same observations and are not independent.

> [!quote]- 국문 대응
> 중심선 밖 각 정차점 $i$에서 오프셋과 진폭을 고정하고 한 주기 안의 $\sum_j[s_{ij}-h_D(\psi_{ij}+\epsilon_i)]^2$를 최소화하는 이동각 $\epsilon_i$ 하나를 전체 회전 곡선에 맞췄다. 중심선의 $2\chi$를 연속으로 펼쳐 $u$ 방향으로 보간한 뒤 절반을 취해 $\chi_{\rm R5}(u)$를 구했다. 이동각을 0으로 예측했을 때 35곳의 이동각 오차 RMS는 $11.82^\circ$였으며 $\bar\chi-\chi_{\rm R5}(u_i)$로 예측하면 $5.27^\circ$였다. 이 곡선 단위 검증과 다음 절의 전력차 평가는 같은 관측 자료를 사용하므로 서로 독립적인 실험으로 세지 않는다.

### D. Spatial Calibration and Prediction

At each centerline stop we averaged the fitted coefficient vectors over visits. Model D uses their mean over 22 stops in (3), defining $h_D$. Model D′ retains its offset and amplitude and substitutes $\chi_{\rm R5}(u)$ for $\bar\chi$. Model E interpolates all three coefficients between adjacent stops $u_i$ and $u_{i+1}$,

> [!quote]- 국문 대응
> 중심선의 각 정차점에서 방문별로 적합한 계수 벡터를 평균했다. 모델 D는 22곳의 계수 벡터 평균을 식 (3)에 적용해 공통 응답 $h_D$를 정의한다. 모델 D′는 D의 오프셋과 진폭을 유지하고 $\bar\chi$를 $\chi_{\rm R5}(u)$로 바꾼다. 모델 E는 인접한 중심선 정차점 $u_i$, $u_{i+1}$ 사이에서 세 계수를 모두 보간한다.

$$
\begin{aligned}
\mathbf q(u)&=(1-\lambda)\mathbf q_i+\lambda\mathbf q_{i+1},\\
\lambda&=\frac{u-u_i}{u_{i+1}-u_i},\quad
\mathbf q_i=(c_i,a_i,b_i)^\mathsf{T}.
\end{aligned}\tag{6}
$$

Both profiles hold the nearest endpoint value outside the calibration interval. With no off-center refitting, the contrast RMSE fell from 0.329 for D to 0.277 for D′ and 0.266 for E (Table I). Axis calibration improved 12 of the 13 stops whose predicted axis offset $|\bar\chi-\chi_{\rm R5}(u_i)|$ exceeded $10^\circ$, about twice the residual shift error in Section III-C, and 12 of the other 22. For $u<0$, the RMSE fell from 0.333 to 0.257 and the rms shift error from $13.51^\circ$ to $4.31^\circ$. For $u\geq0$, where only A1 was measured, the centerline axis did not predict the off-center shift (rms error $6.74^\circ$ against $7.61^\circ$ for zero shift), and the calibration gave no gain there (0.319 to 0.313).

> [!quote]- 국문 대응
> 두 보간 모델 모두 보정 구간 밖에서 가장 가까운 끝값을 유지한다. 중심선 밖 자료로 모델을 다시 적합하지 않고 전력차를 예측했을 때 RMSE는 D에서 0.329, D′에서 0.277, E에서 0.266이었다(표 I). 예측한 축 차이 $|\bar\chi-\chi_{\rm R5}(u_i)|$가 III-C의 남은 이동각 오차의 약 두 배인 $10^\circ$를 넘는 13곳 중 12곳에서, 나머지 22곳 중 12곳에서 축 보정으로 오차가 줄었다. $u<0$에서는 RMSE가 0.333에서 0.257로, 이동각 오차 RMS가 $13.51^\circ$에서 $4.31^\circ$로 줄었다. A1 한 차선만 측정한 $u\geq0$에서는 중심선 축이 중심선 밖의 이동각을 예측하지 못했고(이동각을 0으로 둔 오차 RMS $7.61^\circ$에 대해 $6.74^\circ$), 보정의 효과도 없었다(0.319에서 0.313).

**TABLE I**  Prediction and tracking errors

| Response | Contrast RMSE | Heading RMSE |
|:--|--:|--:|
| B · Range and relative motion | — | 8.02° |
| D · Shared response | 0.329 | 4.82° |
| D′ · Axis only | 0.277 | 3.14° |
| E · Three coefficients | 0.266 | 2.94° |

Contrast RMSE pools 1,175 off-center poses. Heading RMSE averages eight recording medians after initial alignment (Section IV).

> [!quote]- 국문 대응
> **표 I.** 전력차 예측 및 헤딩 추적 오차
>
> | 관측 모델 | 전력차 RMSE | 헤딩 RMSE |
> |:--|--:|--:|
> | B · 거리와 상대운동 | — | 8.02° |
> | D · 공통 응답 | 0.329 | 4.82° |
> | D′ · 축만 보정 | 0.277 | 3.14° |
> | E · 세 계수 보정 | 0.266 | 2.94° |
>
> 전력차 RMSE는 중심선 밖 1,175자세를 동일 가중했다. 헤딩 RMSE는 초기 정렬 후 주행 8건에서 각 기록의 중앙값을 구해 평균했다(IV장).

The residual RMSE of 0.266 for pose-averaged contrast exceeded the median within-pose standard deviation of individual transactions (0.070). Across eight drives, successive model E residuals at the LiDAR reference poses had lag-one correlations of 0.77 to 0.87. Section IV accounts for model error and temporal correlation in setting the observation variance.

> [!quote]- 국문 대응
> 모델 E의 자세별 평균 전력차 예측 잔차 RMSE 0.266은 같은 자세에서 개별 트랜잭션 전력차의 표준편차를 구한 뒤 취한 중앙값 0.070보다 컸다. 주행 8건에서 LiDAR 기준 자세로 계산한 모델 E 잔차의 1시차 상관계수는 0.77~0.87이었다. IV장에서는 모델 오차와 시간 상관을 고려해 관측 분산을 설정한다.
