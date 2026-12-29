# RT 시뮬레이션 요청서: dual-LP와 2-소자 baseline의 heading 관측 비교

- 작성일: 2026-12-29
- 대상 논문: Paper 1 (dual-LP heading observation, AWPL reject 후 재투고 준비)
- 요청 대상: Sionna RT 파이프라인 (F6 복도 장면)
- 상태: 요청 (실행 전)

## 1. 배경

Paper 1은 "anchor 바로 아래에서는 2-안테나 baseline 방식이 heading 감도를 잃고, dual-LP 편파 관측은 감도를 유지한다"고 주장한다. 지금까지 이 주장은 닫힌 식으로만 뒷받침했다.

분리되지 않은 multipath가 LoS 대비 1/K의 power로 섞인다고 두면 heading 오차는 다음과 같다 (heading 평균 기준).

```
Dual-LP:   σ_ψ = 1 / ( 2·sqrt( K·(1 − sqrt(1 − η²)) ) )
Baseline:  σ_ψ = sqrt(2) / ( sqrt(2·K·g) · (2πL/λ) · sin θ )
```

- η: 편파 contrast, θ: nadir 기준 입사각, L: baseline 길이
- g: 소자 하나가 받는 LoS power 비율 (편파 정합 LP 1, 원편파 0.5)

실측 station sweep에서 역산한 K와 η를 넣으면 dual-LP가 유리한 범위는 수평 거리 약 1.3~1.4 m 이내로 나온다. 이 결론은 아래 전제에 의존하며, 전제들은 RT로만 확인할 수 있다.

| 전제 | 확인할 내용 |
|---|---|
| 두 방식이 같은 K를 본다 | 소자(포트)별 LoS power와 multipath power |
| Multipath가 두 포트에 같은 평균 power로 들어온다 | 포트별 multipath power, 포트 간 상관 |
| 원편파 소자는 3 dB만 잃는다 | 홀수 번 반사의 억제로 K가 달라지는지 |
| 위상 중심이 고정이다 | 소자 패턴의 위상 응답이 만드는 PDoA bias |

## 2. 목적

1. 같은 장면, 같은 처리에서 dual-LP와 2-소자 baseline의 heading 오차를 직접 비교한다.
2. 닫힌 식의 전제 네 가지를 검증한다.
3. 30 cm 이내 공간 상관의 모양을 확인한다. Station sweep은 간격이 0.3 m라 이 구간을 측정하지 못했고, 현재는 지수 감쇠로 가정하고 있다 (w = 0.801, Lx = 0.2276 m).
4. K-factor 식이 다른 환경과 다른 대역폭에서도 성립하는지 확인한다.

## 3. 공통 조건

원고 Fig. 3을 만든 설정을 그대로 쓴다. 바뀌는 것은 tag 구성과 위치뿐이다.

| 항목 | 값 |
|---|---|
| 장면 | F6 복도 Sionna RT 모델 (원고 Fig. 3과 동일한 장면·재질) |
| Anchor | 원고와 같은 위치, 단일 LP 포트, 같은 편파 방향 |
| 높이차 h_a − h_t | 1.568 m |
| 주파수 | 6.5 GHz 중심, 500 MHz 대역, 257점 |
| CIR 변환 | Hann 창 IFFT |
| First-path 검출 | Leading edge, peak의 30% |
| 좌표 | dx = x − x_a (복도 방향), dy = y − y_a, ψ = 로봇 heading (x축 기준, 왼쪽 회전 +) |

## 4. Tag 구성

| 구성 | 내용 | 용도 |
|---|---|---|
| A | 현재의 dual-LP stacked patch (포트 +, −). 원고와 동일 | 기준. 재현 확인 |
| B | LP patch 2개. 편파는 구성 A의 포트 +와 같음 (ψ = 0에서 anchor와 co-pol) | 편파 정합이 heading에 따라 변하는 LP baseline |
| C | 원편파 patch 2개 (RHCP) | 편파 손실이 일정한 baseline |

구성 B와 C의 배치:

- 소자 간격 L = λ/2 = 23.1 mm (6.5 GHz 기준)
- Baseline 축은 로봇 전방(body x)
- 두 소자의 중점은 구성 A의 안테나 위치와 같음
- 두 소자의 방사 패턴은 동일. 소자 간 결합은 넣지 않음

확인이 필요한 것:

- 구성 B의 LP 소자 패턴: 구성 A의 포트 + 패턴을 그대로 쓸 수 있는지
- 구성 C의 원편파 패턴: 저장소의 기존 pattern bank(`RHCP_bank.npz`)를 쓸 수 있는지, 아니면 새 전자기 해석이 필요한지

## 5. 위치와 heading

Heading은 모든 집합에서 0~350°, 10° 간격(36개)이다.

| 집합 | 위치 | 위치 수 | Pose 수 | 용도 |
|---|---|---|---|---|
| P1 | 중심선 dy = 0, dx = −3.0~+3.0 m, 0.30 m 간격 | 21 | 756 | 원고 Fig. 3과 같은 위치. 주 비교 |
| P2a | 중심선, dx = −0.30~+0.30 m, 0.02 m 간격 | 31 | 1,116 | Nadir 부근의 공간 상관 |
| P2b | 중심선, dx = +1.20~+1.80 m, 0.02 m 간격 | 31 | 1,116 | 중거리의 공간 상관 |
| P3 | dy = ±0.30 m 두 줄, dx는 P1과 같음 | 42 | 1,512 | 중심선 밖에서의 위치 의존성 |

구성 하나당 4,500 pose, 세 구성 합계 13,500 pose이다.

## 6. 요청 출력

### 6.1 Pose와 소자(포트)별 원자료

| 항목 | 내용 |
|---|---|
| `H_full` | 전체 경로의 복소 채널, 257점 |
| `H_los` | LoS 경로만의 복소 채널, 257점 |
| CIR | 3절의 변환을 적용한 복소 CIR |
| First path | 검출 index, 그 tap의 복소 진폭 |

### 6.2 Pose와 소자(포트)별 요약값

| 열 | 내용 |
|---|---|
| `P_los` | LoS power |
| `P_mp_total` | LoS를 뺀 전체 multipath power |
| `P_mp_fp` | First-path tap에 들어온 multipath power (전체 − LoS를 같은 tap에서 계산) |
| `fp_power` | First-path power |
| `fp_phase_rad` | First-path 위상 |

### 6.3 경로별 표

Pose마다 경로 하나에 한 줄.

| 열 | 내용 |
|---|---|
| `delay_ns` | 경로 지연 |
| `amp_re`, `amp_im` | 소자(포트)별 복소 진폭 |
| `n_bounce` | 반사 횟수 |
| `interaction` | 반사·회절·산란 구분과 반사면 이름 |

### 6.4 파일 형식

- 요약값: 구성별 CSV 하나. 열은 `config, set, dx_m, dy_m, psi_deg, element` 뒤에 6.2의 열. 기존 `sim_grid_los.csv`의 `dx_m, dy_m, psi_deg` 규약과 같게 한다.
- 원자료와 경로별 표: 구성별 `.npz`
- 장면·재질·패턴 파일의 이름과 SHA-256을 `run_info.json`에 기록

분석 쪽에서 계산할 것이므로 RT 쪽에서는 만들지 않아도 되는 값: s, 위상차, heading 추정값, K, 상관.

## 7. 수용 기준

새 구성을 만들기 전에 구성 A의 P1으로 원고 Fig. 3을 재현한다.

| 확인 항목 | 원고 값 |
|---|---|
| LoS 응답에 식 (4)를 맞춘 η가 pattern projection과 일치 | 거의 모든 위치에서 일치 |
| First-path η와 LoS η의 평균 절대 차 | 0.013 |
| Total-power η와 LoS η의 평균 절대 차 | 0.096 |

세 항목이 재현되지 않으면 B, C를 만들지 않고 차이의 원인을 먼저 보고한다.

## 8. 추가 조건

### 8.1 Office 장면

- 기존 Office RT 장면에서 구성 A, B, C를 반복한다.
- 위치는 anchor를 지나는 직선 위 21개(0.30 m 간격), heading은 36개.
- 높이차와 anchor 편파는 복도와 같게 둔다.
- 확인이 필요한 것: Office 장면에서 anchor를 지나는 3 m 길이의 직선을 양쪽으로 둘 수 있는지. 불가능하면 가능한 범위를 알려 달라.

### 8.2 대역폭

- 구성 A, B, C의 P1을 1 GHz 대역(6.0~7.0 GHz, 513점)으로 한 번 더 계산한다.
- 다른 조건은 3절과 같다.
- 목적: 대역폭이 넓어질 때 first-path의 K가 얼마나 커지는지 확인.

## 9. 우선순위

| 순위 | 내용 | Pose 수 |
|---|---|---|
| 1 | 구성 A, B, C의 P1 (7절의 재현 확인 포함) | 2,268 |
| 2 | 구성 A의 P2a, P2b | 2,232 |
| 3 | 구성 A, B, C의 P3 | 4,536 |
| 4 | Office 장면 (8.1) | 2,268 |
| 5 | 1 GHz 대역 (8.2) | 2,268 |
| 6 | 구성 B, C의 P2a, P2b | 4,464 |

순위 1과 2만으로 논문의 비교 그림과 κ의 근거가 확보된다. 3 이하는 순서대로 진행하되, 계산 시간이 부족하면 6부터 뺀다.

## 10. 분석 계획 (참고)

RT 결과를 받은 뒤 분석 쪽에서 계산할 내용이다.

1. **Heading 오차 비교.** 구성 A는 s를 식 (4)로, 구성 B·C는 first-path 위상차를 path difference 식으로 역산한다. 위치별·heading별 오차를 구하고 닫힌 식과 겹쳐 본다.
2. **전제 검증.** 소자별 K, 포트 간 multipath power 비, 원편파 소자의 K 변화, PDoA의 각도 의존 bias.
3. **공간 상관.** P2a, P2b에서 식 (4) 잔차의 2 cm 간격 상관을 구해 지수 감쇠 가정과 비교한다.
4. **위치 의존성.** P3에서 dy에 따른 s와 위상차의 변화를 구해 위치 오차 항을 확인한다.
5. **일반성.** Office와 1 GHz 조건에서 σ_s ≈ sqrt((1 − s²)/K)와 heading 한계 1/(2·sqrt(K))가 성립하는지 본다.

판정 기준은 결과를 보기 전에 별도 문서로 고정한다.

## 11. 납품 위치

- 브랜치: `data/f6-baseline-compare-rt-YYYYMMDD`
- 경로: `data/F6_BASELINE_COMPARE_RT_YYYYMMDD/`
- 100 MB를 넘는 파일은 Git LFS 대신 GitHub Release 또는 Google Drive로 전달하고, 위치와 SHA-256을 README에 적는다. LFS 파일은 분석 세션에서 받지 못한 사례가 있다.

## 12. 회신이 필요한 질문

1. 구성 B의 LP 소자와 구성 C의 원편파 소자에 쓸 패턴 파일이 이미 있는가.
2. 순위 1의 예상 계산 시간은 얼마인가.
3. Office 장면에서 8.1의 직선 배치가 가능한가.
4. 경로별 표(6.3)의 반사면 이름을 현재 파이프라인에서 내보낼 수 있는가.
