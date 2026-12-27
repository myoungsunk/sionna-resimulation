from pathlib import Path
import json, pandas as pd
R = Path(__file__).resolve().parents[1]; O = pd.read_csv(R/'out/scene_variants.csv'); X = pd.read_csv(R/'out/readout.csv').set_index('ffd'); C = pd.read_csv(R/'out/check_V0.csv').set_index('ffd'); L = pd.read_csv(R/'out/delay.csv'); FN = dict(old='기존', new='새것'); K = O.set_index(['variant', 'ffd', 'route', 'zone']); T = pd.read_csv(R/'out/slots.csv.gz')
MF = {v: json.loads((R/f'out/{v}_RUN_MANIFEST.json').read_text()) for v in ('V1', 'V4', 'V5')}; N = lambda s: s.rename(columns=str)
def tab(z, col, f): return '| FFD | 경로 | n | V0 | V4 | V5 | V1(참고) |\n|---|---|---|---|---|---|---|\n'+'\n'.join(f"| {FN[k]} | {r} | {int(K.n['V0', k, r, z])} | "+' | '.join(f.format(K[col][v, k, r, z]) for v in ('V0', 'V4', 'V5', 'V1'))+' |' for k in FN for r in ('Loop', 'Zigzag', 'B'))
m = O[O.zone.isin(['전체', '-2~2'])]; mx = lambda v, c: m[m.variant == v][c].max(); mn = lambda v, c: m[m.variant == v][c].min(); same = X.readout.nunique() == 1
head = f'**두 FFD 모두 "{X.readout.iloc[0]}"이다.**' if same else ' '.join(f'**{FN[k]} FFD는 "{X.readout[k]}"이다.**' for k in FN)
print(head, {v: (mx(v, 'ds_rms_vs_V0'), mn(v, 'drmse_vs_V0'), mx(v, 'drmse_vs_V0')) for v in ('V1', 'V4', 'V5')})
(R/'REPORT_KO.md').write_text(f'''# 앵커 지지 구조물의 영향

2026-12-24. [등록 문서](../REGISTRATION_KO.md)의 "앵커 지지 구조물의 영향"과 "재질 확인에 따른 변형 추가" 절을 따랐다. 선택은 s를 계산하기 전에 [PRERUN_CHOICES_KO.md](PRERUN_CHOICES_KO.md)와 [PRERUN_ADDENDUM_KO.md](PRERUN_ADDENDUM_KO.md)에 적었다. **진단이며 판정과 기본 장면 변경에 쓰지 않는다.** 독립 검토는 받지 않았다.

## 1. 결론

- {head} 읽기는 주 변형 V4, V5로만 했다.
- **V4(기둥 돌출을 없앤 장면):** 첫 경로 s의 변화는 rms {mx('V4', 'ds_rms_vs_V0'):.3f} 이하이고, 실측 대비 RMSE 변화는 {mn('V4', 'drmse_vs_V0'):+.3f} ~ {mx('V4', 'drmse_vs_V0'):+.3f}이다.
- **V5(V4 + 유리문):** s의 변화는 rms {mx('V5', 'ds_rms_vs_V0'):.3f} 이하이고, RMSE 변화는 {mn('V5', 'drmse_vs_V0'):+.3f} ~ {mx('V5', 'drmse_vs_V0'):+.3f}이다.
- **지연을 보면 이유를 짐작할 수 있다(사후).** 옆벽과 문의 1회 반사는 직접파보다 {L['늦음_최소_ns'].min():.1f} ns 이상 늦다. 첫 샘플은 파형의 앞 경사에서 잡히므로 이 반사가 거의 섞이지 않는다.
- **V1(금속 가로보)은 실물이 아니며 참고다.** s가 rms {mn('V1', 'ds_rms_vs_V0'):.2f}~{mx('V1', 'ds_rms_vs_V0'):.2f} 바뀌고 RMSE는 대부분 커진다. 앵커 바로 위 3 cm의 금속이면 첫 샘플이 크게 달라진다는 뜻이다. 즉 이 방법은 가까운 금속에는 반응한다. 앵커 케이스, 브래킷, 케이블 같은 금속이 가까이 있는지는 따로 확인할 값이다.

## 2. 장면

| 변형 | 역할 | 바꾼 것 |
|---|---|---|
| V0 | 기준 | 기존 장면 그대로 |
| V4 | 주 | 기둥 돌출을 없애고 x 4.85~5.8 m의 벽을 y ±0.99로 곧게 이음. 가로보 없음 |
| V5 | 주 | V4 + 왼쪽 문 구간(x 3.55~4.85 m)을 유리 12 mm로 |
| V1 | 민감도 참고 | V0 + 금속 가로보(x 5.206~5.506 m, 높이 1.83 m의 수평 판 한 장) |
| V2, V3 | 생략 | 재질이 단열 폼으로 확인된 때 추적을 시작하지 않은 상태였다. 장면 파일만 있다 |

- 재질은 추적기(sionna-rt 2.0.1)의 ITU-R P2040 값이다. 유리는 비유전율 6.31, 전도도 0.0036·f^1.3394 S/m(f는 GHz)이고, 금속은 1.0과 1e7 S/m다. 유리 두께 12 mm는 가정이다.
- 장면 파일은 [scenes/](scenes/), 해시는 [out/scene_sha256.txt](out/scene_sha256.txt)에 있다.

## 3. V0 재현

- 추적: 섞은 순서의 160위치를 새 틀로 추적했고 **npz가 기존 trace와 모두 바이트까지 같다.** 그래서 V0 전체는 기존 trace를 썼다.
- s: 서버에서 다시 계산한 값과 4차(run4) 결과의 최대 차이는 기존 FFD {C.max_abs['old']:.1e}, 새 FFD {C.max_abs['new']:.3f}이다. 새 FFD는 8,473시점 중 **한 시점만** 허용차 1e-3을 넘었다.
- **그 한 시점의 원인은 첫 샘플 선택이 경계에서 갈린 것이다.** Zigzag txn 1395(dx +2.52 m)에서 문턱을 처음 넘는 샘플이 4차는 18번, 이번은 17번이다. 두 계산의 자세표가 최대 14 µm 다르다(s는 −0.305와 −0.267). 다른 오류는 아니다. V1, V4, V5는 V0와 같은 자세표를 쓰므로 변형 비교에는 영향이 없다.

## 4. 결과

실측은 4차와 같은 s_meas(PRIMARY 보정)이고, 방향과 포트는 4차 H 설정이다. 첫 경로 s, 중복 경로 제거 기준이다.

### 실측 대비 RMSE, dx −2~+2 m

{tab('-2~2', 'rmse', '{:.3f}')}

### 실측 대비 RMSE, 전체

{tab('전체', 'rmse', '{:.3f}')}

### V0 대비 예측 s의 변화(rms), dx −2~+2 m

{tab('-2~2', 'ds_rms_vs_V0', '{:.4f}')}

### V0 대비 예측 s의 변화(rms), 전체

{tab('전체', 'ds_rms_vs_V0', '{:.4f}')}

- 한 시점에서 가장 크게 바뀐 양은 V4 {mx('V4', 'ds_absmax_vs_V0'):.3f}, V5 {mx('V5', 'ds_absmax_vs_V0'):.3f}이다.
- 실측을 CURRENT 보정(P6의 s6)으로 바꿔도 V4와 V5의 RMSE 변화는 {min(mn(v, 'drmse_current_vs_V0') for v in ('V4', 'V5')):+.3f} ~ {max(mx(v, 'drmse_current_vs_V0') for v in ('V4', 'V5')):+.3f}이다.
- 첫 경로 대신 전체 전력으로 계산한 s의 변화는 V4 rms {mx('V4', 'ds_total_rms_vs_V0'):.3f} 이하, V5 {mx('V5', 'ds_total_rms_vs_V0'):.3f} 이하다(참고).
- dx < −2와 dx > +2 구간, CURRENT 값은 [scene_variants.csv](out/scene_variants.csv)에 있다.

### 반사가 직접파보다 늦은 정도 (사후, 기하 계산)

| 면 | 반사점이 그 면에 있는 시점 | 가장 이른 것 (ns) | 중앙값 (ns) |
|---|---|---|---|
'''+'\n'.join(f"| {a[0]} | {a[1]*100:.0f}% | {a[2]:.2f} | {a[4]:.2f} |" for a in L.values.tolist())+f'''

첫 샘플의 간격은 0.50 ns다. 앵커 위 가로보의 반사는 0.2 ns 이하로 늦어 직접파와 같은 샘플에 든다.

## 5. 한계

- **추적기는 거울 반사와 투과만 다룬다(최대 3회).** 회절, 모서리 회절, 확산 산란은 꺼져 있다. 레인 M의 설정을 바꾸지 않았다. 가로보처럼 좁은 판은 거울 반사점이 판 안에 있으면 무한 평면처럼 계산되고, 벗어나면 기여가 0이다. 모서리의 산란은 없다.
- V1의 가로보는 앵커에서 3 cm(파장보다 짧음)다. 광선 추적과 원거리 패턴이 잘 맞지 않는 거리라 V1의 크기는 정량으로 쓰지 않는다. 금속이 안테나 자체의 패턴을 바꾸는 효과도 없다.
- 단열 폼을 "없음"으로 둔 것, 기둥 뒤 벽선이 앞뒤와 같다는 것, 유리문의 두께와 범위는 가정이다. 문틀과 손잡이의 금속은 넣지 않았다.
- 여기서 바꾼 구조물과 문의 영향만 배제한다. 앵커 근처 잔차의 다른 원인(안테나 패턴, 로봇 본체, 가까운 금속물)은 시험하지 않았다.

## 6. 실행 기록

| 변형 | 위치 | 실패 | 주파수별로 다시 추적한 위치 | 직접파 거리 오차 최대 |
|---|---|---|---|---|
'''+'\n'.join(f"| {v} | {a['locations']} | {len(a['missing_tasks'])} | {a['exact_count']} | {a['max_direct_distance_error_m']*1e6:.2f} µm |" for v, a in MF.items())+f'''

- 추적과 s 계산은 모두 스노우볼 서버에서 했다. 시작할 때 서버의 부하는 1 미만이었다. 추적 코드(trace_multi.py)는 레인 M의 것과 해시가 같고, 장면 폴더만 겹쳐 마운트했다. s 계산은 run4의 함수에 뱅크 폴더만 바꿔 썼고, 뱅크는 서버에 있던 것을 해시로 확인했다.
- 서버 폴더: `{(R/'out/server_dir.txt').read_text().strip()}`. trace는 서버에만 두었고, npz별 해시는 `out/V*_SERVER_SHA256SUMS`에 있다.
- 로컬에서 V0 trace를 풀다가 서버 계산으로 바꾸면서 내가 띄운 작업을 멈췄다. V2, V3 대기열도 시작 전에 내가 멈췄다. s 계산은 문자열 저장 형식 때문에 V0, V1을 한 번 더 돌렸다.
- 필터와 G1~G7은 돌리지 않았고 로봇, ROS, 하드웨어는 건드리지 않았다.

```
{chr(10).join(p.read_text(encoding='utf-8').strip() for p in sorted((R/'log').glob('server_*.log')))}
```
''', encoding='utf-8')
