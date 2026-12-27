from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).resolve().parents[1]
for f in ('causes', 'within_run'): p = R/f'out/{f}.csv'; p.write_text(p.read_text(encoding='utf-8').replace('-3.55271e-15', '0'), encoding='utf-8')
L = pd.read_csv(R/'out/causes.csv'); L = L[~L.candidate.astype(str).str.startswith('11')]; A = pd.read_csv(R/'out/residual_after.csv'); PO = pd.read_csv(R/'out/posthoc_ports.csv'); CK = pd.read_csv(R/'out/measured_check.csv'); F = dict(old='기존', new='새것')
OLD = [('11a', '방향 180° (태그·앵커)', '돌려도 새 FFD가 기존보다 나아지지 않음(run2, run3)'), ('11b', '포트 맞바꿈', '한쪽만 바꾸면 부호가 뒤집힘. 둘 다 바꾸면 기존 FFD만 개선(run4)'), ('11c', '90° 단위 좌표 변형 64조합', '좌표 어긋남으로는 설명되지 않음(run5_diag)'), ('11d', 'FFD 기준점·정면 방향', '감사 세션 확인: 패치 중앙, +z에서 어긋남 없음(audit_ffd_origin_boresight.log)')]
O = pd.concat([L, pd.DataFrame([dict(candidate=a, name=b, fit=c, verdict='이전 결과') for a, b, c in OLD])]); O.to_csv(R/'out/causes.csv', index=False, float_format='%.6g')
rk = ['설명력 없음', '가능(값이 그럴듯하지 않음)', '가능', '유력']; g = lambda c, f, s, m='current': L[(L.candidate == c) & (L.ffd == f) & (L.setting == s) & (L.meas == m)].iloc[0]; sg = lambda v: '–' if pd.isna(v) else f'{v:+.1f}%'
def cell(x): return f"{x.rmse_before:.3f}→{x.rmse_cv:.3f} ({-x.reduction_pct:+.1f}%, {int(x.runs_reduced)}/8)"
T, best = [], {}
for c in dict.fromkeys(L.candidate):
    a, b = g(c, 'old', '바로잡음'), g(c, 'new', '바로잡음'); v = '대조' if c[0] == '0' and c in ('0a', '0b') else min(a.verdict, b.verdict, key=rk.index); o = L[(L.candidate == c) & (L.verdict == '유력')]; best[c] = v
    e = sorted({f"{F[x.ffd]}·{x.setting}" for x in o.itertuples()}) if len(o) else []; T.append(f"| {c} | {a['name']} | {cell(a)} | {a.fit} | {cell(b)} | {b.fit} | {'예' if a.plausible and b.plausible else '아니오'} | **{v}**{' (유력 칸: '+', '.join(e)+')' if e else ''} |")
TAB = '| 번호 | 후보 | 기존 FFD: 교차검증 RMSE | 맞춘 값 | 새 FFD: 교차검증 RMSE | 맞춘 값 | 그럴듯한 값 | 종합 |\n|'+'---|'*8+'\n'+'\n'.join(T)+'\n'+'\n'.join(f'| {a} | {b} | – | – | – | – | – | 이전 결과: {c} |' for a, b, c in OLD)
Z = ['전체', 'dx<-2', '-2~2', 'dx>2', '이탈각<50', '이탈각 50~60', '이탈각>=60']; q = A[(A.meas == 'current') & (A.setting == '바로잡음')]
RT = '| FFD | 보정 | 상태 | '+' | '.join(Z)+' |\n|'+'---|'*10+'\n'+'\n'.join(f"| {F[f]} | {c} | {h.status.iloc[0]} | "+' | '.join(f"{h.set_index('zone').rmse[z]:.3f} ({h.set_index('zone')['mean'][z]:+.2f})" for z in Z)+' |' for (f, c), h in q.groupby(['ffd', 'correction'], sort=False))
b = q[q.correction == '보정 없음'].set_index(['ffd', 'zone']); sh = {f: b.sse[f, '이탈각>=60']/b.sse[f, '전체']*100 for f in F}; nh = b.n['old', '이탈각>=60']/b.n['old', '전체']*100
P = PO[(PO.setting == '바로잡음') & (PO.by == '예측 약한 포트 dBm')]; PT = '| FFD | 모델이 예측한 약한 포트 dBm | 시점 | 예측 중앙값 | 같은 포트의 실측 중앙값 | 실측 하위 10% | 센 포트 예측 / 실측 |\n|'+'---|'*7+'\n'+'\n'.join(f'| {F[x.ffd]} | {x.lo:.0f} ~ {x.hi:.0f} | {x.n} | {x.pred_weak:.1f} | {x.meas_same_port:.1f} | {x.meas_q10:.1f} | {x.pred_strong:.1f} / {x.meas_strong:.1f} |' for x in P.itertuples())
r2 = {f: g('2a', f, '바로잡음') for f in F}; W = pd.read_csv(R/'out/within_run.csv'); w = W[(W.meas == 'current') & (W.setting == '바로잡음') & (W.candidate == '4b')]; WT = '| 주행 | 기존 FFD: 홀수/짝수 블록의 yaw | RMSE 전→교차 | 새 FFD: 홀수/짝수 블록의 yaw | RMSE 전→교차 |\n|---|---|---|---|---|\n'+'\n'.join(f"| {r}{'*' if h.clock_fail.any() else ''} | "+' | '.join(f"{x.fit_odd[4:]}° / {x.fit_even[4:]}° | {x.rmse_before:.3f}→{x.rmse_cross:.3f}" for x in h.sort_values('ffd', ascending=False).itertuples())+' |' for r, h in w.groupby('run', sort=False))
c = lambda k, f: cell(g(k, f, '바로잡음')); m1 = CK.set_index('check'); lo = {k: g(k, f, '바로잡음') for k in ('2a',) for f in F}
print({k: v for k, v in best.items()}); print(sh, nh)
(R/'REPORT_KO.md').write_text(f'''# 원인 후보 전수 시험

2026-12-23. [등록 문서](../REGISTRATION_KO.md)의 "원인 후보 전수 시험"이다. **진단이며 판정과 기본 설정 변경에 쓰지 않는다.** 모형과 그럴듯한 범위는 맞추기 전에 [PRERUN_CHOICES_KO.md](PRERUN_CHOICES_KO.md)에 적었다. 자료는 8개 주행 9,506시점(9,525개 중 네 실측 정의가 모두 있는 시점)이다.

## 1. 결론

- **바로잡은 설정에서 두 FFD 모두를 "유력"하게 고치는 후보는 없다.**
- **남는 오차는 낮은 각도에 몰려 있다.** 이탈각(정면에서 벗어난 각) 60° 이상은 시점의 {nh:.0f}%인데 제곱오차의 {sh['old']:.0f}%(기존), {sh['new']:.0f}%(새것)를 만든다. 이 구간에서 모델의 s는 실측과 거의 무관하다(상관 0.23, 0.14). 50° 미만의 RMSE는 {b.rmse['old', '이탈각<50']:.2f}와 {b.rmse['new', '이탈각<50']:.2f}다.
- **가장 크게 줄이는 후보는 2a(약한 포트의 전력 바닥)다.** {-r2['old'].reduction_pct:+.1f}%(기존, 8/8 주행), {-r2['new'].reduction_pct:+.1f}%(새것, 6/8 주행)다. 다만 맞춘 바닥(−93, −96 dBm)이 미리 정한 범위(−100 dBm 이하)를 벗어나 "가능(값이 그럴듯하지 않음)"이다.
- **포트별 전력도 같은 그림이다(사후).** 모델이 약한 포트를 −98~−112 dBm으로 예측하는 곳에서 실측은 예측과 무관하게 −93~−96 dBm이다. 센 포트는 대체로 1~2 dB 안에서 맞는다. **모델이 예측하는 깊은 편파 골이 실제로는 메워져 있다.**
- **메우는 것이 무엇인지는 가리지 못했다.** 순수한 수신기 잡음 바닥은 아닌 듯하다. 다른 자세에서는 같은 포트가 −100 dBm 아래로도 측정된다. 남는 후보는 낮은 각도에서 로봇 본체·접지면이 만드는 편파 섞임과, 추적이 담지 못한 산란이다.
- **후보 8b(RT 전체 전력)만 "유력"이 나왔지만 기존 FFD에서만이다.** 물리 뜻 없이 s를 줄이기만 한 대조 0b와 감소폭이 비슷해 원인의 증거로 약하다.

## 2. 종합표 (바로잡은 설정, 실측 s6)

칸은 교차검증 RMSE의 전→후, 변화율(음수가 개선), 줄어든 주행 수다. 종합은 두 FFD 중 약한 쪽이다. 원래 설정과 PRIMARY 실측, 접힘별 맞춘 값, 범위를 제한한 결과, Loop 적용 결과는 [causes.csv](out/causes.csv)에 있다.

{TAB}

- **대조 0b:** s에 상수배와 상수만 준 것이다. 기존 FFD는 이것만으로 13% 줄고 새 FFD는 줄지 않는다. 기존 FFD에서 10% 안팎의 개선은 "값을 줄인 효과"와 구별되지 않는다.
- 실측을 PRIMARY로 바꿔도 종합 판정에서 새로 "유력"이 되는 후보는 없다. 2a는 새 FFD에서 12.6%가 7.7%로 준다.

## 3. 후보별

**1. 실측 s의 정의·보정.** P6의 s6와 우리 s_meas는 **같은 원시 기록, 같은 포트, 같은 식** s = (A − B)/(A + B)이다(A, B는 포트별 1~2회 수신의 mW 평균). 다른 것은 수신마다 거는 전력 보정이다.
- s6(CURRENT, 펌웨어식): 첫 경로 전력 F가 −88 dBm보다 크면 F + 2.3334·(F + 88), 아니면 F.
- s_meas(PRIMARY, 벤치 재보정): 수신 전력으로 실제 입력을 되짚은 뒤 첫 경로 전력의 포화분을 더한다(`recal.py`의 `fp_recal`).
- 원시 파일에서 두 식을 다시 계산하면 각각 s6(9,525시점)와 s_meas(B 2,535, C2 1,215, Loop 4,724시점)가 5e-6 이하로 재현된다. 차이는 한 포트라도 −88.5 dBm을 넘으면 RMS {m1.rms['CURRENT 와 PRIMARY 의 차, 한 포트라도 그 위']:.3f}, 둘 다 아래면 {m1.rms['CURRENT 와 PRIMARY 의 차, 두 포트 모두 -88.5 dBm 이하']:.3f}이다.
- PRIMARY로 바꾸면 {c('1a', 'old')}, {c('1a', 'new')}다. 개선은 있지만 작다. 보정을 빼면(1c) 14~17% 나빠진다. 포트 이득 불균형(1d)은 −0.75 dB로 작고 효과가 거의 없다.

**2. 잡음 바닥·압축.** 바닥(2a)은 1절과 4절에 적었다. 범위를 −100 dBm 이하로 제한해도 기존 {-r2['old'].reduction_restricted_pct:+.1f}%({int(r2['old'].runs_restricted)}/8), 새것 {-r2['new'].reduction_restricted_pct:+.1f}%({int(r2['new'].runs_restricted)}/8)로 준다. 이때 맞춘 값은 범위의 끝(−100)에 붙는다. **−100이라는 경계는 내가 정한 값이라 판정이 여기에 달려 있다.** 경계를 −93으로 잡았다면 s6에서는 두 FFD 모두 "유력"이었을 것이다. Loop에서는 기존 {r2['old'].loop_before:.3f}→{r2['old'].loop_after:.3f}, 새것 {r2['new'].loop_before:.3f}→{r2['new'].loop_after:.3f}로 새 FFD에서는 나빠진다. 큰 전력의 압축(2b)은 격자 끝(−105 dBm)에 걸려 압축으로 볼 수 없다.

**3. 태그 포트 결합.** 기존 {c('3', 'old')}, 새것 {c('3', 'new')}. 맞춘 결합은 −10 dB와 −17 dB다. −15 dB 이하로 제한하면 기존 9.1%, 새것 2.3% 감소다. 새 FFD는 설명하지 못한다.

**4. 앵커 편파축 회전·태그 yaw.** 앵커 회전은 새 FFD에서 0°, 기존 FFD에서 5°가 나오지만 교차검증에서 나빠진다. 실측 nadir의 +4°를 넣어도 이 오차는 풀리지 않는다. 둘을 함께 풀면(4c) 기존 FFD가 25°와 20°(격자 끝)로 가서 그럴듯하지 않다.

**5. 앵커 기울기·면 방향.** 기존 FFD는 {-g('5a', 'old', '바로잡음').reduction_pct:+.1f}%지만 약 48° 기울기가 필요하다. 새 FFD는 y축으로 −12°에 {-g('5a', 'new', '바로잡음').reduction_pct:+.1f}%다. 면 방향 6가지 중에서는 모든 맞춤이 **아래**를 골랐다. 옆이나 위를 보는 앵커는 이 자료와 맞지 않는다.

**6. 앵커·태그 위치.** 0.3~0.6 m로 격자 끝까지 가야 줄고, 그럴듯한 범위에서는 2% 안이다. 위치 오차로는 설명되지 않는다.

**7. 자세·시각.** 시각 지연은 0.9 s에서도 0.2% 이하다. yaw는 4b와 같은 식이다. 주행마다 따로 맞춘 참고값(30초 블록 교차)에서는 yaw(4b)가 −11°에서 격자 끝인 20°까지 흩어진다. 부호가 엇갈려 하나의 장착 오차로 볼 수 없고, 헤딩 오차라기에도 크다. 동기 실패 주행(*) 3개에서도 지연은 도움이 되지 않는다. A2_R19B와 S2_R18은 홀짝 블록이 서로 다른 지연을 골라 교차하면 나빠지고, C2S_R20은 변화가 1.4% 이하다. yaw는 A2_R19B와 S2_R18(새 FFD)에서 30% 넘게 줄지만, 동기가 정상인 A2_R20도 비슷하게 줄어 동기 실패의 증거는 아니다.

{WT}

**8. 다중경로·첫 샘플.** 추적이 8개 주행 모두 있어 9,482시점에서 비교했다. 첫 경로에 반사를 넣어도(8a) 변화는 0.3% 이하이고, 배율(8c)도 도움이 되지 않는다. 전체 전력(8b)은 기존 {c('8b', 'old')}, 새것 {c('8b', 'new')}다. 실측은 첫 경로 전력이므로 8b는 "더 많은 섞임이 필요하다"는 신호로만 읽는다. 첫 샘플 규칙(8d)은 0.1% 이하다.

**9. 주파수 가중.** 채널 5 펄스(9b)는 1.5% 이하다. 중심과 너비를 풀면(9a) 새 FFD가 7.0% 줄지만 대역 끝(6.75 GHz, 50 MHz)이라 그럴듯하지 않다.

**10. 낮은 앙각의 패턴.** 이탈각이 커질수록 수평·수직 편파의 이득과 위상이 달라지게 했다. 기존 FFD는 {c('10', 'old')}, 그럴듯한 범위에서도 {-g('10', 'old', '바로잡음').reduction_restricted_pct:+.1f}%다. 새 FFD는 {c('10', 'new')}에 그친다. 앵커와 태그의 이탈각이 같아 어느 쪽 패턴의 문제인지는 가릴 수 없다. 이탈각별 잔차는 [offaxis.csv](out/offaxis.csv)에 있다.

**11. 이미 본 것.** 다시 계산하지 않고 표에 옮겼다.

## 4. 보정 뒤에 남는 잔차

RMSE이고 괄호는 평균 잔차다. 뺀 주행에서 낸 예측으로 계산했다. 등록대로 묶을 유력 후보는 기존 FFD의 8b 하나뿐이고, 새 FFD는 없다. 2a와 10의 결합은 사후다. 전체는 [residual_after.csv](out/residual_after.csv).

{RT}

- 어떤 보정에서도 전체 RMSE는 0.24~0.35, 이탈각 60° 이상은 0.34 이상 남는다. **−2~+2 m의 약 0.20~0.24는 이 표의 어떤 보정으로도 거의 줄지 않는다.** 낮은 각도의 문제와 다른 원인이 섞여 있을 수 있다. 구간별 잔차는 이 표의 보정에서만 계산했고 나머지 후보에서는 보지 않았다.
- 2a는 dx<−2를 크게 줄이지만 dx>2에서는 두 FFD 모두 나빠진다(제한 없음). 한 상수 바닥으로 모두 설명되지는 않는다.
- s6에서 제한 없이 2a와 10을 함께 풀면 2a 하나보다 낫지 않다. 그럴듯한 범위에서는 기존 FFD만 0.306→0.266으로 더 줄고 새 FFD는 0.281→0.290이다.

모델이 예측한 약한 포트와 실측(PRIMARY 전력, 사후):

{PT}

## 5. 시험하지 못한 것

| 후보 | 이유 | 필요한 것 |
|---|---|---|
| 로봇 본체·접지면이 태그 패턴에 주는 영향 | FFD는 안테나 단독이다. 후보 10은 간접 지표일 뿐이다 | 로봇에 단 상태의 전자기 해석, 또는 이탈각 50~70°에서 제자리 회전 실측 |
| 앵커 주변 구조물의 영향 | 장면 모델에 없다 | 앵커 설치부를 넣은 해석, 또는 앵커를 바꿔 단 비교 |
| 거친 면의 확산 산란 | 추적에 확산 산란이 없고, 새 추적은 범위 밖이다 | 확산 산란을 켠 추적 |
| 수신기 첫 경로 추정기의 약신호 한계 | 벤치 보정은 강한 신호 쪽이다. 한 포트만 약할 때의 자료가 없다 | 두 포트에 다른 감쇠를 건 유선 시험 |
| 앵커 쪽과 태그 쪽 패턴의 분리 | 이탈각이 항상 같다 | 앵커 높이나 기울기를 바꾼 실측 |

## 6. 한계

- 여러 모형을 같은 8개 주행에 시험했다. "유력"과 "가능"은 원인의 증명이 아니다. 주행들은 한 복도의 개발 자료이고 서로 독립이 아니다.
- 이탈각 60° 이상의 시점은 A1, A2 계열이 3분의 2를 차지한다. 이 주행들의 사정이 결론을 크게 좌우한다.
- 2a의 예측 전력은 전체 중앙값으로 dBm에 맞췄다(8개 주행 모두 사용). 이 상수 하나에는 교차검증을 하지 않았다.
- 등록의 "5~10%이거나 주행 4~5개"는 5% 이상 줄었을 때만 "가능"으로 읽었다. 문구대로면 "가능"이 더 많아진다.
- 독립 검토는 받지 않았다.

## 7. 확인과 실행 기록

- 보정 없는 엔진은 run6의 네 예측과 최대 5e-7 차이로 같다. 매개변수의 뜻도 확인했다([engine_check.csv](out/engine_check.csv)).
- 처음에는 엔진에 파장 항(1/f)이 빠져 이 확인이 실패했고, 고친 뒤 격자를 돌렸다. `after.py`의 첫 실행은 너무 느려 내가 멈추고 같은 계산을 재사용하게 고쳤다.
- 순서: `measured.py` → `check.py` → `rt.py` → `grid.py` → `analyze.py` → `after.py` → `report.py`. 로컬 CPU, 새 추적 없음.

```
{(R/'log/steps.txt').read_text(encoding='utf-8').strip()}
```
''', encoding='utf-8')
