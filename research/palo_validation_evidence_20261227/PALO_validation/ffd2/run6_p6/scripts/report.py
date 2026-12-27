from pathlib import Path
import pandas as pd
R = Path(__file__).resolve().parents[1]; L = pd.read_csv(R/'out/summary.csv'); CO = ['old_orig', 'new_orig', 'old_fix', 'new_fix']; ZN = {'전체': '전체', 'dx<-2': 'dx < −2 m', '-2~2': '−2 ~ +2 m', 'dx>2': 'dx > +2 m'}
H = '| {} | 시점 | 기존·원래 | 새것·원래 | 기존·바로잡음 | 새것·바로잡음 | 새것 − 기존, 원래 [95%] | 새것 − 기존, 바로잡음 [95%] |\n|'+'---|'*8+'\n'
def row(n, x): return f"| {n} | {x.n} | "+' | '.join(f"{x['rmse_'+c]:.3f} ({x['mean_'+c]:+.3f})" for c in CO)+f" | {x.d_orig:+.3f} [{x.d_orig_lo:+.3f}, {x.d_orig_hi:+.3f}] | {x.d_fix:+.3f} [{x.d_fix_lo:+.3f}, {x.d_fix_hi:+.3f}] |"
def tab(h, q, f): return H.format(h)+'\n'.join(row(f(x), x) for _, x in q.iterrows())
D = L[L.model == '직접파']; M = L[L.model.isin(['다중경로 포함', '직접파, 다중경로와 같은 시점'])]; BAD = ('A2_R19B', 'C2S_R20', 'S2_R18'); st = lambda s: s+('*' if s in BAD else ''); per = D[~D.subset.isin(['전체 8개 주행', '동기 실패 3개 제외', 'B+C2'])]
g = D[D.subset == '전체 8개 주행'].set_index('zone'); sse = {z: x.n*(x.rmse_new_fix**2-x.rmse_old_fix**2) for z, x in g.iterrows()}
def chk(f): return '\n'.join(f"| {x.check} | {x.value:.1e} | {x.tol:.0e} | {'PASS' if x.ok else '**FAIL**'} |" for x in pd.read_csv(R/'out'/f).itertuples())
mid = per[per.zone == '-2~2']; allr = per[per.zone == '전체']; far = per[per.zone == 'dx<-2']; print(sse, (allr.d_fix < 0).sum(), (far.d_fix < 0).sum(), (mid.d_fix > 0).sum(), mid[mid.d_fix > 0].subset.tolist())
(R/'REPORT_KO.md').write_text(f'''# P6 전체 시점 재비교: 바로잡은 방향·포트의 직접파

2026-12-23. [등록 문서](../REGISTRATION_KO.md)의 "P6 전체 시점 재비교"다. **진단이며 판정에 쓰지 않는다.** 세부는 결과를 보기 전에 [PRERUN_CHOICES_KO.md](PRERUN_CHOICES_KO.md)에 적었다. 필터와 G1–G7은 돌리지 않았다.

## 1. 결론

- **등록한 읽는 법으로는 "바로잡은 설정에서도 새 FFD가 낫다"이다.** 전체 RMSE가 {g.rmse_old_fix['전체']:.3f}에서 {g.rmse_new_fix['전체']:.3f}로 작고, 세 구간 중 두 곳(dx < −2, dx > +2)에서 작다. 시각 동기 실패 3개 주행을 빼도 같다.
- **이 결론은 약하다.** 두 번째 구간(dx > +2)의 차이는 {g.d_fix['dx>2']:+.3f}이고 95% 구간 [{g.d_fix_lo['dx>2']:+.3f}, {g.d_fix_hi['dx>2']:+.3f}]이 0을 포함한다. 이 구간의 부호가 바뀌면 문구는 "먼 구간에 한정된 개선"이 된다.
- **뚜렷한 개선은 dx < −2 m 한 곳뿐이다**({g.d_fix['dx<-2']:+.3f}, 8개 주행 모두 감소). 제곱오차 합의 감소 {-sse['전체']:.0f} 가운데 이 구간이 {-sse['dx<-2']:.0f}이고, 중앙 구간은 오히려 {sse['-2~2']:.0f} 늘었다.
- **시점의 65%가 있는 −2 ~ +2 m에서는 새 FFD가 나쁘다**({g.d_fix['-2~2']:+.3f} [{g.d_fix_lo['-2~2']:+.3f}, {g.d_fix_hi['-2~2']:+.3f}]). 동기 실패 주행을 빼면 구간이 0을 포함한다.
- **설정을 바로잡아도 전체 직접파 RMSE는 줄지 않았다.** 기존 FFD {g.rmse_old_orig['전체']:.3f} → {g.rmse_old_fix['전체']:.3f}, 새 FFD {g.rmse_new_orig['전체']:.3f} → {g.rmse_new_fix['전체']:.3f}다. 새 FFD의 dx > +2 구간만 {g.rmse_new_orig['dx>2']:.3f} → {g.rmse_new_fix['dx>2']:.3f}로 크게 줄었다.

## 2. 전체와 구간

RMSE이고 괄호는 평균 잔차(실측 − 예측)다. 구간은 주행별 30초 블록 복원추출의 95% 구간이다.

{tab('8개 주행', D[D.subset == '전체 8개 주행'], lambda x: ZN[x.zone])}

{tab('동기 실패 3개 제외', D[D.subset == '동기 실패 3개 제외'], lambda x: ZN[x.zone])}

## 3. 주행별

별표는 시각 동기 검사에 실패한 주행이다. B와 C2는 P6에 판정이 없다.

{tab('주행', allr, lambda x: st(x.subset))}

- 바로잡은 설정에서 새 FFD의 RMSE는 8개 주행 모두 작다. B의 차이는 0.002로 사실상 같다.
- 중앙 구간(−2 ~ +2 m)만 보면 8개 중 {(mid.d_fix > 0).sum()}개 주행에서 새 FFD가 크다({', '.join(mid[mid.d_fix > 0].subset)}).

주행별 구간 값:

{tab('주행, 구간', per[per.zone != '전체'], lambda x: st(x.subset)+', '+ZN[x.zone])}

## 4. B·C2의 다중경로 포함

run1(원래)과 run4(바로잡음)에 저장된 관측을 txn으로 짝지었다. **먼 구간 시점의 추적도 있다**(B 2,716개 중 2,699개, C2 1,410개 중 1,406개). 벽 반사 중복은 전부 제거했고 앵커는 추적에 쓴 (5.3586, 0.0156)이다. 다른 6개 주행의 추적도 있지만 이번 범위가 아니라 계산하지 않았다.

{tab('다중경로 포함', M[M.model == '다중경로 포함'], lambda x: x.subset+', '+ZN[x.zone])}

같은 시점의 직접파:

{tab('직접파', M[M.model != '다중경로 포함'], lambda x: x.subset+', '+ZN[x.zone])}

- B와 C2를 합치면 다중경로를 넣은 전체 RMSE는 두 FFD가 0.287과 0.284로 구별되지 않는다. 다중경로를 넣어도 직접파와 결론이 같다.

## 5. 입력 규칙과 확인

- **자세:** P6의 x, y는 지도 좌표의 태그 안테나 위치다(주행 좌표 + (2.0477, 0.0057)). 우리 추적의 `x_map_m`, `y_map_m`과 같은 값이라 보정을 더하지 않았다. 태그 높이도 0.232 m로 같다.
- **포트:** P6의 s = (RX1 − RX0)/(합)이고 RX0 = LP +45 = 로그 B, RX1 = LP −45 = 로그 A다. 우리의 원래 설정과 같다. 바로잡은 설정은 두 뱅크의 순서를 바꿔 앵커 송신 LP −45, 로그 A = LP +45로 했다.
- **앵커:** P6의 직접파는 (5.3564, 0), 우리는 (5.3586, 0.0156)을 쓴다. 주 결과는 P6 값이다. 우리 값으로 바꿔도 전체와 세 구간의 RMSE 변화는 0.003 이하이고 읽는 법의 결론도 같다.

| 확인 | 최대차 | 기준 | 결과 |
|---|---|---|---|
{chk('checks.csv')}

**사전에 정한 확인 하나가 미통과다.** 우리 직접파 관측과 1e-6 이하로 같아야 했는데 최대 0.05 달랐고, 원래 설정에서도 같은 크기다. 원인은 첫 샘플을 고르는 규칙이다. P6는 최대 진폭이 큰 포트 하나의 30%, 우리는 두 포트를 합친 진폭의 30%를 쓴다. 우리 규칙으로 바꾸면 차이가 아래처럼 1e-5 아래로 준다.

| 우리 첫 샘플 규칙으로 바꾼 확인 (사후) | 최대차 | 기준 | 결과 |
|---|---|---|---|
{chk('detector_check.csv')}

기준 1e-6에는 여전히 못 미친다. 남은 차이는 추적 파일의 각도가 단정밀도로 저장된 탓으로 보이지만 따로 확인하지 않았다. 규칙을 바꿔도 전체와 구간별 RMSE 변화는 0.002 이하다([detector_rmse.csv](out/detector_rmse.csv)).

## 6. 한계

- 먼 구간에서 새 FFD가 나은 이유는 가리지 않았다. dx < −2의 RMSE는 바로잡은 새 FFD도 {g.rmse_new_fix['dx<-2']:.3f}로 크다.
- 4차의 비교 시점에는 이 먼 구간이 거의 없었다. 그래서 4차의 "기존 FFD가 Loop·B에서 더 맞다"와 이 결과는 같은 구간을 본 것이 아니다. 실측 s의 보정(P6의 s6, 4차의 재보정 값)도 다르다.
- 읽는 법은 부호만 보고 불확실성을 쓰지 않는다. 8개 주행은 한 복도의 개발 자료다. 독립 검토는 받지 않았다.

## 7. 실행 기록

`stage0/venv`(Python 3.13), 로컬 CPU, 새 추적 없음. `four.py` → `detector.py` → `summ.py` → `report.py`. `four.py`의 첫 종료 코드 1은 내 열 이름 오류였고, 두 번째 1과 `detector.py`의 1은 5절의 미통과 때문이다. 시점별 값은 [p6_four.csv](out/p6_four.csv)(`_v4`는 우리 앵커 위치, `_mp`는 다중경로 포함), 집계는 [summary.csv](out/summary.csv)다.

```
{(R/'log/steps.txt').read_text(encoding='utf-8').strip()}
```
''', encoding='utf-8')
