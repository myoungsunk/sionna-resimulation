---
title: "II. Power Contrast Under Common Rotation (restructured draft r2)"
section: II
date: 2026-12-30
status: draft
language: en
target_journal: IEEE Wireless Communications Letters
tags: [manuscript, wcl, polarization]
---

# Power-Only Heading Observation via Polarization for Single-Anchor UWB Localization

[[I-Introduction-EN|I. Introduction]] · [[II-Common-Rotation-EN|이전 II장 영문]] · [[II-Common-Rotation-KO|이전 II장 국문]] · [[04-WCL-II-Checks-KO|검산]]

> [!note] 이전 초안과 달라진 점
> - II-B 첫머리의 문헌 [6] 소개를 II-C의 비교 문단으로 옮기고 줄였다.
> - 유한 회전식(이전 식 (5), $M_\alpha$)을 뺐다. 두 정차점의 정의는 III-B에서 쓴다.
> - 축 오차식을 III장에서 II-D로 옮겨 새 식 (5)로 두었다.
> - 피셔 정보 문장을 표본 하나에 대한 한 문장으로 줄였다.
> - 가정한 결정: 축 기호는 $\chi$, Huygens 문장은 넣지 않음. 승인 전이다.
> - 식 (1)–(4)는 이전 초안과 같다. 식 (5)는 이번 문서에서 새로 검산하지 않았다.

## II. Power Contrast Under Common Rotation

### A. A Direction Left Unconstrained by Range

Let $\mathbf p=(u,v)^\mathsf T$ denote horizontal position relative to the anchor, with $u$ along the corridor. Bearing $\phi=\operatorname{atan2}(v,u)$ and heading $\psi$ share a fixed reference. For height difference $H$, a rotation $\mathbf R_\alpha$ applied at every sample $k$ gives

$$
\begin{aligned}
\mathbf p'_k&=\mathbf R_\alpha\mathbf p_k,\quad \psi'_k=\psi_k+\alpha,\\
\ell'_k&=\ell_k=\sqrt{\|\mathbf p_k\|^2+H^2}.
\end{aligned}\tag{1}
$$

The body-frame displacement $\mathbf R_{-\psi_k}(\mathbf p_{k+1}-\mathbf p_k)$ and heading increments also remain unchanged [1]. We call (1) a common rotation and examine the response along this one-parameter family of trajectories, illustrated in Fig. 1(a).

> [!quote]- 국문 대응
> 앵커를 기준으로 한 수평 위치를 $\mathbf p=(u,v)^\mathsf T$라 두고 복도 길이 방향을 $u$축으로 잡는다. 방위각 $\phi$와 헤딩 $\psi$는 같은 고정 좌표계에서 정의한다. 높이 차가 $H$일 때 모든 시점 $k$에 같은 회전 $\mathbf R_\alpha$를 적용하면 식 (1)이 성립한다. 차체 좌표계의 변위와 헤딩 증분도 보존된다 [1]. 식 (1)을 공통 회전이라 부르고, 그림 1(a)처럼 회전각 하나로 표현되는 궤적들 사이에서 관측값이 어떻게 달라지는지 분석한다.

### B. From Port Powers to a Contrast

The anchor transmits one linear polarization. A single receiver at the tag samples two orthogonal linearly polarized ports in succession. Assuming negligible pose and channel changes during switching, we form the contrast from the first-path powers of the two ports, in linear units after the gain correction of Section III,

$$
s=\frac{P_A-P_B}{P_A+P_B},\qquad P_A+P_B>0.\tag{2}
$$

A common power scale cancels. For ideal orthogonal projections of a linearly polarized field, the two powers are proportional to $\cos^2(\psi-\chi)$ and $\sin^2(\psi-\chi)$, so that $s=\cos 2(\psi-\chi)$. We approximate the measured response at each position by

$$
\begin{aligned}
h(\mathbf p,\psi)&=c+a\cos 2\psi+b\sin 2\psi\\
&=c+\eta\cos 2(\psi-\chi).
\end{aligned}\tag{3}
$$

The coefficients depend on $\mathbf p$. For $\eta=\sqrt{a^2+b^2}>0$, the effective axis $\chi=\tfrac12\operatorname{atan2}(b,a)\bmod\pi$ is the heading of maximum contrast and includes mounting, antenna, and propagation effects. Section III quantifies the fit. Because (3) has period $\pi$, the fit in Fig. 1(b) cannot uniquely initialize heading.

> [!quote]- 국문 대응
> 앵커는 하나의 선형 편파로 송신한다. 태그의 단일 수신기는 직교하는 두 선형 편파 포트를 차례로 측정한다. 포트 전환 중 자세와 채널의 변화를 무시할 수 있다고 가정하고, III장의 이득 보정을 거친 선형 단위의 첫 경로 전력으로 식 (2)의 전력차를 구성한다. 두 전력에 공통으로 곱해지는 계수는 상쇄된다. 선형 편파 전기장을 이상적인 두 직교축에 투영하면 두 전력은 $\cos^2(\psi-\chi)$와 $\sin^2(\psi-\chi)$에 비례하므로 $s=\cos 2(\psi-\chi)$이다. 각 위치에서 측정한 응답을 식 (3)으로 근사한다. 세 계수는 $\mathbf p$에 따라 달라진다. $\eta>0$일 때 유효축 $\chi$는 전력차가 최대가 되는 헤딩이며 장착 방향, 안테나 응답, 전파 경로의 영향을 함께 담는다. 근사의 정확도는 III장에서 평가한다. 식 (3)의 주기가 $\pi$이므로 그림 1(b)의 적합으로는 헤딩 초기값을 유일하게 정할 수 없다.

![[03_Research/EKF/wcl/figures/Fig1-Rotation.png|560]]

**Fig. 1.** (a) A common rotation preserves range. (b) First-path power contrast at 36 headings directly beneath the anchor and the fit of (3).

### C. Does the Contrast Respond to a Common Rotation?

For state $(u,v,\psi)$, the tangent to (1) is $\mathbf t=(-v,u,1)^\mathsf T$, and the range Jacobian annihilates $\mathbf t$. For $r=\|\mathbf p\|>0$, let $\partial_\phi$ hold $r$ and $\psi$ fixed and set $\delta=\psi-\chi$. Where the coefficients are differentiable and $\eta>0$, differentiating (3) in radians gives

$$
\begin{aligned}
g&=\left.\frac{d}{d\alpha}h(\mathbf R_\alpha\mathbf p,\psi+\alpha)\right|_{\alpha=0}\\
&=-v h_u+u h_v+h_\psi\\
&=c_\phi+\eta_\phi\cos 2\delta
-2\eta(1-\chi_\phi)\sin 2\delta .
\end{aligned}\tag{4}
$$

For a single sample with additive Gaussian noise of variance $\sigma_s^2$, the Fisher information on $\alpha$ along (1) is $g^2/\sigma_s^2$.

> [!quote]- 국문 대응
> 상태를 $(u,v,\psi)$로 두면 식 (1)의 접벡터는 $\mathbf t=(-v,u,1)^\mathsf T$이고, 거리 관측의 야코비안에 $\mathbf t$를 곱하면 0이다. $r>0$에서 $\partial_\phi$는 $r$과 $\psi$를 고정한 방위각 미분이며 $\delta=\psi-\chi$로 둔다. 계수가 미분 가능하고 $\eta>0$인 곳에서 식 (3)을 라디안으로 미분하면 식 (4)를 얻는다. 분산이 $\sigma_s^2$인 가산 가우스 잡음을 가정하면 표본 하나가 식 (1)의 회전각 $\alpha$에 대해 주는 피셔 정보는 $g^2/\sigma_s^2$이다.

The last term in (4) equals $(1-\chi_\phi)h_\psi$. Since $1$, $\cos 2\delta$, and $\sin 2\delta$ are linearly independent, $g$ vanishes for every heading at a position if and only if $c_\phi=\eta_\phi=0$ and $\chi_\phi=1$. A response to turning in place therefore does not imply a response to common rotation.

> [!quote]- 국문 대응
> 식 (4)의 마지막 항은 $(1-\chi_\phi)h_\psi$이다. $1$, $\cos 2\delta$, $\sin 2\delta$가 선형 독립이므로, 한 위치의 모든 헤딩에서 $g$가 0이 될 필요충분조건은 $c_\phi=\eta_\phi=0$이고 $\chi_\phi=1$인 것이다. 따라서 제자리 회전에 반응한다는 사실이 공통 회전에 반응한다는 것을 뜻하지는 않는다.

A vertically polarized transmit field shows the cancellation. Its horizontal projection is radial wherever it is nonzero, so ideal horizontal receive axes give $h=\cos 2(\psi-\phi)$ up to a mounting offset: $h_\psi\neq0$ while $g=0$. The dual-polarized channel $\rho\mathbf A\mathbf P$ of [6] shows the same split. In our notation, with zenith angle $\theta$ and yaw as the only rotation, its column for vertical transmit polarization is $\rho[-\sin\theta,\ \cos\theta\sin(\phi-\psi)]^\mathsf T$, which is unchanged by (1) for fixed $\rho$, whereas the other column is not.

> [!quote]- 국문 대응
> 수직 편파 송신 전기장이 이 상쇄의 예다. 수평면에 투영한 성분은 0이 아닌 곳에서 방사 방향을 따르므로, 이상적인 수평 수신축에서는 장착각을 제외하면 $h=\cos 2(\psi-\phi)$이다. 즉 $h_\psi\neq0$이지만 $g=0$이다. 문헌 [6]의 이중 편파 채널 $\rho\mathbf A\mathbf P$에서도 같은 구분이 나타난다. 본 논문의 표기로 천정각을 $\theta$, 회전을 요(yaw)만으로 두면 수직 편파 송신에 대응하는 열은 $\rho[-\sin\theta,\ \cos\theta\sin(\phi-\psi)]^\mathsf T$이고, $\rho$가 고정일 때 식 (1)에 불변이다. 다른 열은 그렇지 않다.

Conversely, if the offset, amplitude, and axis do not vary along a circle about the anchor, then $g=h_\psi$: the contrast responds to a common rotation as it does to a turn in place. Directly below the anchor, $\mathbf p=\mathbf 0$ and (1) gives $g=h_\psi$ in any case. Where a given antenna pair and channel lie between these two cases depends on $\chi_\phi$ and must be measured.

> [!quote]- 국문 대응
> 반대로 오프셋, 진폭, 축이 앵커를 중심으로 한 원을 따라 변하지 않으면 $g=h_\psi$이다. 이때 전력차는 제자리 회전에 반응하는 만큼 공통 회전에도 반응한다. 앵커 직하부에서는 $\mathbf p=\mathbf 0$이므로 식 (1)에서 항상 $g=h_\psi$이다. 주어진 안테나 조합과 채널이 두 경우 사이의 어디에 있는지는 $\chi_\phi$에 달려 있으며 측정으로 확인해야 한다.

### D. From Axis Error to Heading Error

Suppose the response is modeled with one axis $\bar\chi$ for all positions while the true axis is $\chi(\mathbf p)$. With matched offset and amplitude, equating $c+\eta\cos 2(\psi-\chi(\mathbf p))$ and $c+\eta\cos 2(\widehat\psi-\bar\chi)$ on the same branch of the $\pi$-periodic response gives

$$
\widehat\psi-\psi=\bar\chi-\chi(\mathbf p).\tag{5}
$$

An unmodeled shift of the axis is read as a heading change of equal size. Near $\sin 2\delta=0$ the two branches meet and the assignment is ambiguous. Unlike (4), which involves only the variation of $\chi$ with bearing, (5) involves its variation with position in any direction.

> [!quote]- 국문 대응
> 실제 축이 $\chi(\mathbf p)$인데 모든 위치에 하나의 축 $\bar\chi$를 쓰는 모델을 생각하자. 오프셋과 진폭이 같고 주기 $\pi$인 응답의 같은 가지에 있다고 하면, $c+\eta\cos 2(\psi-\chi(\mathbf p))$와 $c+\eta\cos 2(\widehat\psi-\bar\chi)$를 같게 두어 식 (5)를 얻는다. 모델에 반영하지 않은 축의 이동은 같은 크기의 헤딩 변화로 읽힌다. $\sin 2\delta=0$ 근처에서는 두 가지가 만나므로 대응이 모호하다. 식 (4)는 방위각에 따른 $\chi$의 변화만 포함하지만, 식 (5)는 임의 방향의 위치 변화에 따른 $\chi$의 변화를 포함한다.

Equations (4) and (5) leave two quantities to measure: how closely the effective axis follows the bearing, and how much it shifts over the operating area. Section III measures both at stationary stops.

> [!quote]- 국문 대응
> 식 (4)와 (5)는 측정할 두 가지를 남긴다. 유효축이 방위각을 얼마나 따라 도는가, 그리고 운용 영역 안에서 얼마나 이동하는가이다. III장에서는 정지 상태의 측정으로 두 가지를 확인한다.
