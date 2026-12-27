# 희소 보정 ablation: 결과를 보기 전에 정한 규칙 (2026-12-24)

이 파일은 22-station Table I 재현만 확인한 뒤, 축소 결과를 하나도 보기 전에 썼습니다.

## 고정
- C6 PRIMARY, M4, DYF off, ZUPT off, box 시작, seed 10-29, gate 10.83, Loop(b_loop3)와 Zigzag(C2). CURRENT는 쓰지 않음.

## Station 선택
- 22개를 dx 순서로 놓고 nadir(dx=0)를 항상 유지.
- 대표 subset(표와 곡선의 기준): nadir에서 k칸마다 하나. 22(k=1), 11(k=2), 7(k=3), 5(k=4), 3(k=7, 보정 구간을 3등분한 칸의 중심에 가장 가까움: dx -2.11, 0, +2.11), 1(nadir).
- 변동: nadir 유지 + 양쪽에서 같은 수를 무작위로 고름. n=11, 7, 5는 200개(rng 20261224), n=3은 110개 전수, n=1은 22개 station 각각을 단독으로 쓴 전수.

## 보정량은 남긴 station에서만
- s 계수(c0, a, b), b0, b1, V_r, V_s, kappa_r, kappa_s, sigma_packet 전부 다시 계산.
- V_r, V_s의 held-out 단위는 station(C6는 방문 26회 단위). 같은 자리 재방문이 fold에 남으면 희소 조건의 오차가 작게 나오기 때문. n=22에서 두 규칙의 차이를 따로 보고.
- 빈 거리 구간의 V는 남은 구간의 최댓값(12/14 R9 규칙과 같음).
- n=1은 held-out이 불가능: V_r, V_s, kappa는 그 station의 in-sample 잔차, 모든 거리에 같은 값. b1 = 0(추정 불가). 따로 표시.

## 보조 arm (진단, 22개 정보가 섞이므로 따로 표시)
- S+R22: s 계수만 subset, 나머지(거리 모델, V, kappa)는 22개 값.
- S+range22: s 계수, V_s, kappa_s는 subset, 거리 쪽은 22개 값.

## 물리 모델 (n = 1, 3, 7)
- LoS-FFD: HFSS FFD의 LoS s를 cos2psi 형태로 맞춘 z_L(dx) = a_L + i b_L, c0_L(dx). 남긴 station에서 복소비 q = z/z_L과 오프셋 d = c0 - c0_L을 구해 보간(끝은 유지)하고 q*z_L, c0_L + d를 사용. n=1이면 q, d가 상수.
- LoS-FFD 2D: 같은 것을 (dx, dy) 격자로, y 미분 포함.
- Dipole projection: 안테나 패턴 없이 이상 dipole의 편파 투영만 쓴 것.

## 판정
- "도움이 됨": H2 heading과 position RMSE(seed median)가 두 주행 모두 H0와 H1(22)보다 작음.
- "줄여도 됨": 대표 subset의 heading 증가 <= 1.0 deg이고, 무작위 subset의 95 percentile이 두 주행 모두 H0와 H1(22)보다 작고, mirror(|e_psi|>30 deg가 시간의 10% 초과) seed 0.
- seed는 초기값만 바꾼 것. 주행은 경로마다 하나.

# 추가 (MSK 요청 "3변수 말고 변수 더 많이 넣는 거 고려", 2026-12-24 10:03Z). 축소 결과와 새 모델의 주행 결과를 보기 전에 씀

두 번째 축: 모델 변수. station마다 따로 맞추는 항과, 모든 station이 공유하는 항을 구분.

| 이름 | h_s | station당 변수 | 공유 변수 |
|---|---|---|---|
| K3 (기준) | c0 + 2psi | 3 | 0 |
| K5a | K3 + 1psi | 5 | 0 |
| K5b | K3 + 4psi | 5 | 0 |
| K7 | K3 + 1psi + 4psi | 7 | 0 |
| K9 | 1, 2, 3, 4psi 모두 | 9 | 0 |
| K3+S | K3 + sin(theta)*(1psi) + (4psi), 뒤의 두 항은 전 구간 공유. 1psi는 태그 고정 방위각 효과라 nadir에서 0이고 앵커 양쪽에서 부호가 반대 | 3 | 4 |
| Q3 | c0, a, b를 sin(theta)의 2차식으로 | 0 | 9 (n=2: 1차식 6, n=1: 3) |
| L-const | LoS-FFD x 복소 상수 q + 오프셋 d | 0 | 3 |
| L-interp | LoS-FFD, q와 d를 station별로 | 3 | 0 |
| L-2D | L-const의 (x, y, psi) 형태 | 0 | 3 |
| Dipole | 이상 dipole 투영 x q + d | 0 | 3 |

- 모든 모델의 V_s, kappa_s는 그 모델의 station held-out 잔차로 다시 계산(n=1은 in-sample).
- 정적 검증: 남기지 않은 station의 s 예측 RMSE(평가에만 사용).
- 거짓 heading 해: 같은 s를 주는 heading이 360도 안에 5개 이상인 (dx, psi) 비율, K3와 기울기 부호가 반대인 비율.
- 판정: 변수를 늘린 모델은 (1) 정적 held-out RMSE가 K3보다 작고 (2) 주행 heading RMSE가 두 주행 모두 K3보다 작을 때만 낫다고 함. 한 주행에서만 좋으면 낫다고 하지 않음.

# 추가 2 (배치와 온라인 추정, 2026-12-24 10:05Z). 주행 결과를 보기 전에 씀
- 주의: 배치는 정적 자료의 사전 점검(양 끝이 안쪽보다 나음)이 이미 있었으므로 탐색적 결과로 표시.
- 배치 (n=3 전수 110개): 두 바깥 station의 |dx|가 모두 1.2 m 미만 = 안쪽, 모두 1.2~2.4 m = 중간, 모두 2.4 m 초과 = 끝, 나머지 = 섞임.
- 온라인 추정: h_s = c0 + d0 + (1+g)(a cos2psi + b sin2psi). d0, g를 EKF 상태로 추가, psi0는 고정. OU 과정, sigma_d0 = 0.1, sigma_g = 0.3, 상관 거리 1 m(주행 거리 기준). 이 값은 가정이며 22개 자료로 맞추지 않음. 민감도: 상관 거리 0.3 m와 5 m, sigma 1/2배와 2배. R_ss는 그대로.

# 추가 3 (물리 모델에 고조파 포함, 2026-12-24, 주행 결과를 보기 전)
- FFD LoS 자체가 거리에 따라 1psi, 3psi 항을 약 0.1까지 예측하므로(정적 자료와 대조하며 확인), 보정 변수를 늘리지 않고 물리에서 온 1~4psi를 넣은 형태도 후보에 추가: LF-const = d + g*s_LoS(dx, psi - delta), LF-2D = 같은 것의 (x, y, psi) 형태. 공유 변수는 3개(d, g, delta) 그대로.

# 추가 4 (나머지 6개 주행 확인, 2026-12-24 16:15Z, MSK 답 "6개 주행으로 확인"). 6개 주행의 희소 결과를 하나도 보기 전에 씀

이미 본 것: 이 주행들의 H0/H1/H2(26 station, 다른 설정) 요약값과, PALO 세션의 8개 주행 평균(22/11/7/5개). 직하방+양 끝 3개의 결과는 본 적 없음.

## 규칙 (고정)
- 직하방(dx=0) + 왼쪽 끝(dx < -2.4 m) 1개 + 오른쪽 끝(dx > 2.4 m) 1개, station당 heading 전부. 가능한 조합 12개 전부를 사용. 특정 조합을 고르지 않음.
- 필터, 모델(3계수), 보정 계산, seed는 앞과 같음. 튜닝 없음.
- 시작점: 6개 주행에는 논문 box 시작점이 정의돼 있지 않으므로 기존 8개 주행 비교와 같은 데이터 시작점(t0 = max(첫 RF, 첫 기준 자세) - 0.5 s)을 주 결과로 함. B는 Loop와 같은 box 규칙(x > 1.25 m)도 보조로 냄. Loop, Zigzag도 데이터 시작점으로 함께 계산해 비교.

## 주행별 판정
- 맞음: 12개 조합 모두 heading과 position RMSE(seed median)가 H0와 H1(22)보다 작음 (Loop, Zigzag에서 성립한 문장 그대로).
- 부분: 12개의 median은 heading, position 모두 H0, H1보다 작지만 일부 조합이 실패.
- 틀림: median이 heading 또는 position에서 H0나 H1보다 작지 않음.
- 22개 대비: heading median 증가가 1.0 deg 이하면 "유지"(앞의 기준).
- 규칙이 배치 때문인지의 대조: 직하방 + 양쪽 1개씩이지만 양 끝이 아닌 98개 조합.

## 독립성
- 경로 겹침을 기준 궤적으로 계산해, Loop 또는 Zigzag와 같은 경로를 반복한 주행과 새 경로를 구분. 새 경로 수를 독립 증거 수의 상한으로 봄. 모두 같은 복도, 같은 앵커, 같은 sweep.

## RA-L 결론 기준
- 새 경로 주행이 모두 "맞음"이면 희소 보정을 중심축 후보로 권함(두 번째 장소 확인을 조건으로). 새 경로 중 하나라도 "틀림"이면 중심축으로 권하지 않음. 그 사이면 보조 기여.
