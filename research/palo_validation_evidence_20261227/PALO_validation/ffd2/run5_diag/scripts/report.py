from pathlib import Path
import pandas as pd
R = Path(__file__).resolve().parents[1]; rd = lambda f: pd.read_csv(R/'out'/f); n, o = rd('rank_new.csv'), rd('rank_old.csv'); K = ['tag_rot', 'tag_mirror', 'anchor_rot', 'anchor_mirror']
lb = n[(n.d_Loop <= -.03) & (n.d_B <= -.03)]; m = lb.merge(o, on=K, suffixes=('', '_o')); nm = lambda a, x: f'{int(a)}°'+(' + 거울상' if x else '')
LB = '| 태그 변형 | 앵커 변형 | 새 FFD ΔRMSE (Loop / Zigzag / B) | 기존 FFD ΔRMSE (Loop / Zigzag / B) |\n|---|---|---|---|\n'+'\n'.join(f"| {nm(x.tag_rot, x.tag_mirror)} | {nm(x.anchor_rot, x.anchor_mirror)} | {x.d_Loop:+.3f} / {x.d_Zigzag:+.3f} / {x.d_B:+.3f} | {x.d_Loop_o:+.3f} / {x.d_Zigzag_o:+.3f} / {x.d_B_o:+.3f} |" for x in m.itertuples())
C = '| FFD | 검사 | 값 | 결과 |\n|---|---|---|---|\n'+'\n'.join(f"| {dict(new='새것', old='기존')[x.bank]} | {x.check} | {x.value} | {'PASS' if x.ok else 'FAIL'} |" for x in rd('checks.csv').itertuples())
T = (R/'out/tables.md').read_text(encoding='utf-8').split('### 새 FFD에서 세 경로')[0].strip()
s = rd('posthoc_same.csv'); s = s[(s.bank == 'new') & (s.rot == 270) & (s.mirror == 0)].set_index('route'); S = ', '.join(f"{r} {s.d[r]:+.3f} [{s.lo[r]:+.3f}, {s.hi[r]:+.3f}]" for r in ('Loop', 'Zigzag', 'B'))
(R/'REPORT_KO.md').write_text(f'''# 새 FFD 좌표축·포트 점검: 좌표 변형 64조합

2026-12-23. [등록 문서](../REGISTRATION_KO.md)의 "새 FFD 좌표축·포트 점검" 진단 1이다. **진단이며 판정에 쓰지 않는다.** 세부는 결과를 보기 전에 [PRERUN_CHOICES_KO.md](PRERUN_CHOICES_KO.md)에 적었다. 진단 2(뱅크 파일 읽기)는 감사 세션 몫이라 여기 없다.

## 1. 결론

- **등록한 읽는 법으로는 "좌표 어긋남으로는 설명되지 않음"이다.** 새 FFD에서 세 경로 모두 RMSE를 0.03 이상 줄인 조합은 64개 중 0개다.
- **막은 것은 Zigzag다.** Zigzag에서 가장 많이 준 조합도 {n.d_Zigzag.min():+.3f}이다. Loop와 B만 보면 둘 다 0.03 이상 준 조합이 {len(lb)}개 있다(4절).
- **항등의 순위:** 새 FFD는 64개 중 {int(n[(n[K] == 0).all(axis=1)]['rank'].iloc[0])}위, 기존 FFD는 1위다(세 경로 평균 RMSE 기준).
- **새 FFD의 어떤 조합도 기존 FFD의 항등을 이기지 못한다.** 세 경로 각각의 최솟값도 새 FFD {n.Loop.min():.3f} / {n.Zigzag.min():.3f} / {n.B.min():.3f}, 기존 FFD 항등 0.199 / 0.278 / 0.190이다(Loop / Zigzag / B).

## 2. RMSE 상위 5조합과 항등

괄호는 실측 s와의 상관이다. 비교 시점은 4차 ②와 같다(Loop 4724, Zigzag 1215, B 2534). 순위는 세 경로 RMSE의 단순 평균으로 매겼다. 64조합 전체는 [frame_variants.csv](out/frame_variants.csv), 순위표는 [rank_new.csv](out/rank_new.csv)와 [rank_old.csv](out/rank_old.csv)에 있다.

{T}

## 3. 변형 식과 확인

- 변형 T = Rz(a)·M^m. M = diag(1, −1, 1)이 y 거울상이고, 거울상을 먼저 하고 회전을 나중에 한다.
- 변형한 안테나의 전계는 **E′(d) = T·E(Tᵀd)**다. 방향과 벡터 성분에 같은 T를 쓰므로 성분 부호도 함께 바뀐다.
- 장착 회전 R의 안쪽에 곱해 R·T로 계산한다. 태그 R = Rz(ψ)·Rz(180°), 앵커 R = diag(−1, 1, −1)이다. 두 포트에 같은 T를 쓰고 포트 이름은 그대로 둔다.
- **거울상 확인 1:** 뱅크 격자를 직접 뒤집은 E′θ(θ, φ) = Eθ(θ, −φ), E′φ(θ, φ) = −Eφ(θ, −φ)에 φ를 a만큼 민 뱅크로 따로 계산했다. 두 방법의 s가 64조합 모두 같다.
- **거울상 확인 2:** 정면 편파 방위각이 거울상에서 부호가 바뀌고, 90° 회전에서 90° 돈다.
- **항등 확인:** 항등 조합의 s가 4차 H와 A″(폴더 Y)의 모든 자세와 같고, 비교 시점의 값도 4차 잔차 표와 맞는다.

{C}

## 4. 사후: Loop와 B에서만 준 조합

등록에 없던 정리이며, 표를 본 뒤에 만들었다. 새 FFD에서 Loop와 B가 모두 0.03 이상 준 조합 전부다.

{LB}

- 평균 1위인 270° / 270°는 태그와 앵커에 같은 변형을 건 조합이라, 좌표축이 어긋났다면 나올 수 있는 꼴이다. 항등과의 차이는 30초 블록 95% 구간으로 {S}이다. Loop만 0을 벗어난다.
- 64개 중에서 고른 값이라 이 구간은 실제보다 좋게 보인다. 기존 FFD에서는 같은 조합이 세 경로 모두 0.03 이상 나빠진다. 어긋남의 증거로 쓰지 않는다.
- 같은 변형을 양쪽에 건 8가지의 구간은 [posthoc_same.csv](out/posthoc_same.csv)에 있다.

## 5. 한계

- "설명되지 않음"은 이 64가지 변형과 0.03 기준에 대한 말이다. 90° 단위가 아닌 회전, 안테나 앞뒤(z) 뒤집힘, 포트 기준면의 위상이나 이득 차이는 보지 않았다.
- 태그와 앵커에 서로 다른 변형을 건 조합은, 같은 기판을 쓴다면 FFD 좌표축 하나의 어긋남으로는 생기지 않는다.
- Zigzag는 시점이 적고 s가 0 근처라 다른 경로보다 구별력이 낮다.
- 가장 잘 맞는 조합으로 G1–G7이나 필터를 돌리지 않았다. 독립 검토는 받지 않았다.

## 6. 실행 기록

`stage0/venv`(Python 3.13), 로컬 CPU, 새 경로 추적 없음. 순서는 `scripts/variants.py`, `rank.py`, `posthoc_same.py`, `report.py`다. 해시는 [sha256.txt](out/sha256.txt)에 있다.

```
{(R/'log/steps.txt').read_text(encoding='utf-8').strip()}
```
''', encoding='utf-8')
