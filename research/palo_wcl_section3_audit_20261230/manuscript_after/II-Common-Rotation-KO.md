---
title: "II. 공통 회전에 대한 편파 전력차의 응답"
section: II
date: 2026-12-30
revision: r4
status: draft
language: ko
target_journal: IEEE Wireless Communications Letters
tags: [manuscript, wcl, polarization]
---

# Power-Only Heading Observation via Polarization for Single-Anchor UWB Localization

[[I-Introduction-KO|I]] · [[II-Common-Rotation-KO|II]] · [[III-Stationary-Measurements-KO|III]] · [[II-Common-Rotation-EN|영문·국문 대조]] · [[07-WCL-III-Evidence-KO|검산 및 분량]] · [[WCL-I-III-Proof.pdf|IEEE 조판본]]

## II. 공통 회전에 대한 편파 전력차의 응답

### A. 거리로 구분할 수 없는 회전

앵커 기준 수평 위치를 $\mathbf p=(u,v)^\mathsf T$로 두고 복도 길이 방향을 $u$축으로 잡는다. 방위각 $\phi=\operatorname{atan2}(v,u)$와 헤딩 $\psi$는 같은 고정 좌표계에서 정의한다. 높이 차가 $H$일 때 모든 시점 $k$에 같은 회전 $\mathbf R_\alpha$를 적용하면 다음 관계가 성립한다.

$$
\begin{aligned}
\mathbf p'_k&=\mathbf R_\alpha\mathbf p_k,\quad \psi'_k=\psi_k+\alpha,\\
\ell'_k&=\ell_k=\sqrt{\|\mathbf p_k\|^2+H^2}.
\end{aligned}\tag{1}
$$

차체 좌표계의 변위 $\mathbf R_{-\psi_k}(\mathbf p_{k+1}-\mathbf p_k)$와 헤딩 증분도 보존되므로, 거리와 상대운동만으로는 두 궤적을 구별할 수 없다 [1]. 식 (1)을 공통 회전이라 부르고, 그림 1(a)와 같이 회전각에 따라 달라지는 궤적들에서 관측값의 변화를 분석한다.

### B. 포트 전력으로부터 전력차 구성

앵커는 하나의 선형 편파로 송신한다. 태그의 단일 수신기는 직교하는 두 선형 편파 포트를 차례로 측정한다. 포트 전환 중 자세와 채널의 변화는 무시할 수 있다고 가정한다. III장의 수신기 이득 보정을 거쳐 선형 단위로 변환한 첫 경로 전력을 $P_A$, $P_B$로 두고 정규화 전력차를 구한다.

$$
s=\frac{P_A-P_B}{P_A+P_B},\qquad P_A+P_B>0.\tag{2}
$$

두 전력에 공통으로 곱해지는 계수는 상쇄된다. 선형 편파 전기장을 이상적인 두 직교축에 투영하면 포트 전력은 각각 $\cos^2(\psi-\chi)$와 $\sin^2(\psi-\chi)$에 비례하므로 $s=\cos 2(\psi-\chi)$를 얻는다. 각 위치에서 측정한 응답은 다음과 같이 근사한다.

$$
\begin{aligned}
h(\mathbf p,\psi)&=c+a\cos 2\psi+b\sin 2\psi\\
&=c+\eta\cos 2(\psi-\chi).
\end{aligned}\tag{3}
$$

세 계수는 $\mathbf p$에 따라 달라진다. $\eta=\sqrt{a^2+b^2}>0$일 때 유효축 $\chi=\tfrac12\operatorname{atan2}(b,a)\bmod\pi$는 모델의 전력차가 최대가 되는 헤딩이다. 장착 방향, 안테나 응답과 전파 경로의 영향을 함께 담는다. III장에서 근사의 정확도를 평가한다. 그림 1(b)의 응답은 주기가 $\pi$이므로 헤딩 초기값을 유일하게 정할 수 없다.

![[03_Research/EKF/wcl/figures/Fig1-Rotation.png|560]]

**그림 1.** (a) 거리가 유지되는 공통 회전. (b) 앵커 직하부 36개 헤딩에서 측정한 전력차와 식 (3)의 적합 곡선.

### C. 전력차는 공통 회전에 반응하는가?

상태를 $(u,v,\psi)$로 두면 식 (1)의 접벡터는 $\mathbf t=(-v,u,1)^\mathsf T$이고 거리 관측의 야코비안에 $\mathbf t$를 곱하면 0이다. $r=\|\mathbf p\|>0$에서 $\partial_\phi$는 $r$과 $\psi$를 고정한 방위각 미분이며 $\delta=\psi-\chi$로 둔다. 계수가 미분 가능하고 $\eta>0$인 곳에서 식 (3)을 라디안으로 미분한다.

$$
\begin{aligned}
g&=\left.\frac{d}{d\alpha}h(\mathbf R_\alpha\mathbf p,\psi+\alpha)\right|_{\alpha=0}\\
&=-v h_u+u h_v+h_\psi\\
&=c_\phi+\eta_\phi\cos 2\delta
-2\eta(1-\chi_\phi)\sin 2\delta .
\end{aligned}\tag{4}
$$

응답 지도를 알고 있을 때 한 시점에서라도 $g\ne0$이면 해당 궤적의 근방에서 공통 회전을 1차로 구분할 수 있다. 고정 분산 $\sigma_s^2$의 가산 가우스 잡음을 가정하면 표본 하나가 식 (1)의 회전각 $\alpha$에 대해 주는 피셔 정보는 $g^2/\sigma_s^2$이다.

식 (4)의 마지막 항은 $(1-\chi_\phi)h_\psi$이다. $1$, $\cos 2\delta$, $\sin 2\delta$가 선형 독립이므로 한 위치의 모든 헤딩에서 $g$가 0일 필요충분조건은 $c_\phi=\eta_\phi=0$이고 $\chi_\phi=1$인 것이다. 따라서 제자리 회전에 반응하더라도 공통 회전에 대한 응답은 사라질 수 있다.

수직 편파 직접 경로를 생각하자. 수평면에 투영한 전기장은 크기가 0이 아닌 곳에서 방사 방향을 따른다. 따라서 수평면의 이상적인 수신축에서는 장착각을 제외하면 $h=\cos 2(\psi-\phi)$이다. 일부 헤딩에서 $h_\psi$가 0이 아니어도 모든 헤딩에서 $g=0$이다.

Ibrahim 등 [6]은 이중 편파 채널 $\rho\mathbf A\mathbf P$를 분석했다. 본 논문의 표기로 천정각을 $\theta$로 두고 자세 변수로 헤딩 $\psi$만 고려하면, 수직 송신 편파에 해당하는 열 $\rho[-\sin\theta,\ \cos\theta\sin(\phi-\psi)]^\mathsf T$는 복소 이득 $\rho$가 고정일 때 식 (1)에 불변이다. 다른 열은 같은 회전에서 달라질 수 있다.

앵커를 중심으로 한 원을 따라 오프셋, 진폭, 축이 일정하면 $g=h_\psi$이다. 앵커 직하부에서도 식 (1)에 의해 $g=h_\psi$이다. 직하부를 벗어나면 해당 안테나 조합과 채널에서 축 회전이 헤딩 성분에 미치는 영향은 계수 $1-\chi_\phi$로 정해진다.

### D. 축 오차가 헤딩 오차로 전달되는 관계

모델이 모든 위치에 공통축 $\bar\chi$를 사용하고 실제 유효축은 $\chi(\mathbf p)$라 하자. 오프셋과 양의 진폭이 일치할 때 같은 국소 역함수 분기에서 각도를 일관되게 펼친 뒤 $\cos 2(\widehat\psi-\bar\chi)$와 $\cos 2(\psi-\chi(\mathbf p))$를 같게 두면 다음 관계를 얻는다.

$$
\widehat\psi-\psi=\bar\chi-\chi(\mathbf p).\tag{5}
$$

같은 분기에서 축 오차는 크기가 같은 헤딩 오차로 전달된다. $\sin 2\delta=0$인 극점 부근에서는 역산이 불안정하다. 식 (4)의 헤딩 항은 반경을 고정한 축의 방위각 미분에 의해 달라진다. 식 (5)는 이동 방향에 관계없이 해당 위치의 축과 모델이 가정한 축 사이의 차이에 의해 정해진다.

III장에서는 정지 회전 측정으로 유효축이 방위각을 얼마나 따라 회전하는지, 운용 영역에서 축이 얼마나 이동하는지 조사한다.
