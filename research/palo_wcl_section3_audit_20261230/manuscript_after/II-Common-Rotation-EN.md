---
title: "II. Power Contrast Under Common Rotation"
section: II
date: 2026-12-30
revision: r4
status: draft
language: en
target_journal: IEEE Wireless Communications Letters
tags: [manuscript, wcl, polarization]
---

# Power-Only Heading Observation via Polarization for Single-Anchor UWB Localization

[[I-Introduction-EN|I]] · [[II-Common-Rotation-EN|II]] · [[III-Stationary-Measurements-EN|III]] · [[II-Common-Rotation-KO|국문 전용]] · [[07-WCL-III-Evidence-KO|검산 및 분량]] · [[WCL-I-III-Proof.pdf|IEEE 조판본]]

## II. Power Contrast Under Common Rotation

### A. A Direction Left Unconstrained by Range

Let $\mathbf p=(u,v)^\mathsf T$ denote horizontal position relative to the anchor, with $u$ along the corridor. Bearing $\phi=\operatorname{atan2}(v,u)$ and heading $\psi$ share a fixed reference. For height difference $H$, applying the same rotation $\mathbf R_\alpha$ at every sample $k$ gives

> [!quote]- 국문 대응
> 앵커 기준 수평 위치를 $\mathbf p=(u,v)^\mathsf T$로 두고 복도 길이 방향을 $u$축으로 잡는다. 방위각 $\phi=\operatorname{atan2}(v,u)$와 헤딩 $\psi$는 같은 고정 좌표계에서 정의한다. 높이 차가 $H$일 때 모든 시점 $k$에 같은 회전 $\mathbf R_\alpha$를 적용하면 다음 관계가 성립한다.

$$
\begin{aligned}
\mathbf p'_k&=\mathbf R_\alpha\mathbf p_k,\quad \psi'_k=\psi_k+\alpha,\\
\ell'_k&=\ell_k=\sqrt{\|\mathbf p_k\|^2+H^2}.
\end{aligned}\tag{1}
$$

The body-frame displacement $\mathbf R_{-\psi_k}(\mathbf p_{k+1}-\mathbf p_k)$ and heading increments also remain unchanged, so the two trajectories are indistinguishable from ranges and relative motion [1]. We call (1) a common rotation and examine the response along this family of trajectories in Fig. 1(a).

> [!quote]- 국문 대응
> 차체 좌표계의 변위 $\mathbf R_{-\psi_k}(\mathbf p_{k+1}-\mathbf p_k)$와 헤딩 증분도 보존되므로, 거리와 상대운동만으로는 두 궤적을 구별할 수 없다 [1]. 식 (1)을 공통 회전이라 부르고, 그림 1(a)와 같이 회전각에 따라 달라지는 궤적들에서 관측값의 변화를 분석한다.

### B. From Port Powers to a Contrast

The anchor transmits one linear polarization. A single receiver at the tag samples two orthogonal linearly polarized ports in succession. We assume negligible pose and channel changes during switching. Let $P_A$ and $P_B$ denote first-path powers in linear units after the receiver gain correction in Section III. We form the normalized contrast

> [!quote]- 국문 대응
> 앵커는 하나의 선형 편파로 송신한다. 태그의 단일 수신기는 직교하는 두 선형 편파 포트를 차례로 측정한다. 포트 전환 중 자세와 채널의 변화는 무시할 수 있다고 가정한다. III장의 수신기 이득 보정을 거쳐 선형 단위로 변환한 첫 경로 전력을 $P_A$, $P_B$로 두고 정규화 전력차를 구한다.

$$
s=\frac{P_A-P_B}{P_A+P_B},\qquad P_A+P_B>0.\tag{2}
$$

A common power scale cancels. For ideal orthogonal projections of a linearly polarized field, the two powers are proportional to $\cos^2(\psi-\chi)$ and $\sin^2(\psi-\chi)$, giving $s=\cos 2(\psi-\chi)$. We approximate the measured response at each position by

> [!quote]- 국문 대응
> 두 전력에 공통으로 곱해지는 계수는 상쇄된다. 선형 편파 전기장을 이상적인 두 직교축에 투영하면 포트 전력은 각각 $\cos^2(\psi-\chi)$와 $\sin^2(\psi-\chi)$에 비례하므로 $s=\cos 2(\psi-\chi)$를 얻는다. 각 위치에서 측정한 응답은 다음과 같이 근사한다.

$$
\begin{aligned}
h(\mathbf p,\psi)&=c+a\cos 2\psi+b\sin 2\psi\\
&=c+\eta\cos 2(\psi-\chi).
\end{aligned}\tag{3}
$$

The coefficients depend on $\mathbf p$. For $\eta=\sqrt{a^2+b^2}>0$, the effective axis $\chi=\tfrac12\operatorname{atan2}(b,a)\bmod\pi$ is the heading of maximum modeled contrast and includes mounting, antenna, and propagation effects. Section III quantifies the fit. The $\pi$-periodic response in Fig. 1(b) cannot uniquely initialize heading.

> [!quote]- 국문 대응
> 세 계수는 $\mathbf p$에 따라 달라진다. $\eta=\sqrt{a^2+b^2}>0$일 때 유효축 $\chi=\tfrac12\operatorname{atan2}(b,a)\bmod\pi$는 모델의 전력차가 최대가 되는 헤딩이다. 장착 방향, 안테나 응답과 전파 경로의 영향을 함께 담는다. III장에서 근사의 정확도를 평가한다. 그림 1(b)의 응답은 주기가 $\pi$이므로 헤딩 초기값을 유일하게 정할 수 없다.

![[03_Research/EKF/wcl/figures/Fig1-Rotation.png|560]]

**Fig. 1.** (a) A common rotation preserves range. (b) Measured contrast at 36 headings beneath the anchor and the fit of (3).

> [!quote]- 국문 대응
> **그림 1.** (a) 거리가 유지되는 공통 회전. (b) 앵커 직하부 36개 헤딩에서 측정한 전력차와 식 (3)의 적합 곡선.

### C. Does the Contrast Respond to a Common Rotation?

For state $(u,v,\psi)$, the tangent to (1) is $\mathbf t=(-v,u,1)^\mathsf T$, and the range Jacobian annihilates $\mathbf t$. For $r=\|\mathbf p\|>0$, let $\partial_\phi$ hold $r$ and $\psi$ fixed and set $\delta=\psi-\chi$. Where the coefficients are differentiable and $\eta>0$, differentiating (3) in radians gives

> [!quote]- 국문 대응
> 상태를 $(u,v,\psi)$로 두면 식 (1)의 접벡터는 $\mathbf t=(-v,u,1)^\mathsf T$이고 거리 관측의 야코비안에 $\mathbf t$를 곱하면 0이다. $r=\|\mathbf p\|>0$에서 $\partial_\phi$는 $r$과 $\psi$를 고정한 방위각 미분이며 $\delta=\psi-\chi$로 둔다. 계수가 미분 가능하고 $\eta>0$인 곳에서 식 (3)을 라디안으로 미분한다.

$$
\begin{aligned}
g&=\left.\frac{d}{d\alpha}h(\mathbf R_\alpha\mathbf p,\psi+\alpha)\right|_{\alpha=0}\\
&=-v h_u+u h_v+h_\psi\\
&=c_\phi+\eta_\phi\cos 2\delta
-2\eta(1-\chi_\phi)\sin 2\delta .
\end{aligned}\tag{4}
$$

For a known response map, $g\ne0$ at any sample distinguishes nearby common rotations of that trajectory to first order. For a single sample with additive Gaussian noise of fixed variance $\sigma_s^2$, the Fisher information on $\alpha$ along (1) is $g^2/\sigma_s^2$.

> [!quote]- 국문 대응
> 응답 지도를 알고 있을 때 한 시점에서라도 $g\ne0$이면 해당 궤적의 근방에서 공통 회전을 1차로 구분할 수 있다. 고정 분산 $\sigma_s^2$의 가산 가우스 잡음을 가정하면 표본 하나가 식 (1)의 회전각 $\alpha$에 대해 주는 피셔 정보는 $g^2/\sigma_s^2$이다.

The last term in (4) equals $(1-\chi_\phi)h_\psi$. Since $1$, $\cos 2\delta$, and $\sin 2\delta$ are linearly independent, $g$ vanishes for every heading at a position if and only if $c_\phi=\eta_\phi=0$ and $\chi_\phi=1$. A response to turning in place therefore does not imply a response to common rotation.

> [!quote]- 국문 대응
> 식 (4)의 마지막 항은 $(1-\chi_\phi)h_\psi$이다. $1$, $\cos 2\delta$, $\sin 2\delta$가 선형 독립이므로 한 위치의 모든 헤딩에서 $g$가 0일 필요충분조건은 $c_\phi=\eta_\phi=0$이고 $\chi_\phi=1$인 것이다. 따라서 제자리 회전에 반응하더라도 공통 회전에 대한 응답은 사라질 수 있다.

Consider a vertically polarized direct path. Its horizontal field projection is radial wherever nonzero, so ideal horizontal receive axes give $h=\cos 2(\psi-\phi)$ up to a mounting offset. Thus $h_\psi$ can be nonzero while $g=0$ for every heading.

> [!quote]- 국문 대응
> 수직 편파 직접 경로를 생각하자. 수평면에 투영한 전기장은 크기가 0이 아닌 곳에서 방사 방향을 따른다. 따라서 수평면의 이상적인 수신축에서는 장착각을 제외하면 $h=\cos 2(\psi-\phi)$이다. 일부 헤딩에서 $h_\psi$가 0이 아니어도 모든 헤딩에서 $g=0$이다.

Ibrahim et al. [6] analyze the dual-polarized channel $\rho\mathbf A\mathbf P$. In our notation, with zenith angle $\theta$ and heading $\psi$ as the only attitude variable, the vertical transmit column $\rho[-\sin\theta,\ \cos\theta\sin(\phi-\psi)]^\mathsf T$ is invariant under (1) for fixed complex gain $\rho$. The other column can change under the same rotation.

> [!quote]- 국문 대응
> Ibrahim 등 [6]은 이중 편파 채널 $\rho\mathbf A\mathbf P$를 분석했다. 본 논문의 표기로 천정각을 $\theta$로 두고 자세 변수로 헤딩 $\psi$만 고려하면, 수직 송신 편파에 해당하는 열 $\rho[-\sin\theta,\ \cos\theta\sin(\phi-\psi)]^\mathsf T$는 복소 이득 $\rho$가 고정일 때 식 (1)에 불변이다. 다른 열은 같은 회전에서 달라질 수 있다.

If offset, amplitude, and axis are constant along a circle about the anchor, then $g=h_\psi$. Directly beneath the anchor, (1) also gives $g=h_\psi$. Away from the anchor, the factor $1-\chi_\phi$ determines how axis rotation scales the heading contribution for the antenna pair and channel.

> [!quote]- 국문 대응
> 앵커를 중심으로 한 원을 따라 오프셋, 진폭, 축이 일정하면 $g=h_\psi$이다. 앵커 직하부에서도 식 (1)에 의해 $g=h_\psi$이다. 직하부를 벗어나면 해당 안테나 조합과 채널에서 축 회전이 헤딩 성분에 미치는 영향은 계수 $1-\chi_\phi$로 정해진다.

### D. From Axis Error to Heading Error

Suppose the model uses one axis $\bar\chi$ while the local axis is $\chi(\mathbf p)$. For matched offset and amplitude, equating $\cos 2(\widehat\psi-\bar\chi)$ and $\cos 2(\psi-\chi(\mathbf p))$ on the same local inverse branch with consistently unwrapped angles gives

> [!quote]- 국문 대응
> 모델이 모든 위치에 공통축 $\bar\chi$를 사용하고 실제 유효축은 $\chi(\mathbf p)$라 하자. 오프셋과 양의 진폭이 일치할 때 같은 국소 역함수 분기에서 각도를 일관되게 펼친 뒤 $\cos 2(\widehat\psi-\bar\chi)$와 $\cos 2(\psi-\chi(\mathbf p))$를 같게 두면 다음 관계를 얻는다.

$$
\widehat\psi-\psi=\bar\chi-\chi(\mathbf p).\tag{5}
$$

An axis error produces a heading error of equal magnitude on that branch. Inversion is ill-conditioned near the turning points $\sin 2\delta=0$. The heading term in (4) depends on the angular derivative of the axis at fixed radius. Equation (5) depends on the local deviation from the assumed axis in any direction of displacement.

> [!quote]- 국문 대응
> 같은 분기에서 축 오차는 크기가 같은 헤딩 오차로 전달된다. $\sin 2\delta=0$인 극점 부근에서는 역산이 불안정하다. 식 (4)의 헤딩 항은 반경을 고정한 축의 방위각 미분에 의해 달라진다. 식 (5)는 이동 방향에 관계없이 해당 위치의 축과 모델이 가정한 축 사이의 차이에 의해 정해진다.

Section III uses stationary sweeps to examine how closely the effective axis follows the bearing and how far it shifts across the operating area.

> [!quote]- 국문 대응
> III장에서는 정지 회전 측정으로 유효축이 방위각을 얼마나 따라 회전하는지, 운용 영역에서 축이 얼마나 이동하는지 조사한다.
