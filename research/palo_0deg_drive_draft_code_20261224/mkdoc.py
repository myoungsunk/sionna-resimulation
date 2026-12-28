import csv,re
s=open('v2/doc.html').read() if __import__('os').path.exists('v2/doc.html') else open('doc.html').read()
css=s[:s.index('<h1>')]; s4=s[s.index('<h2>4. 실험 B'):s.index('<h2>5. 실행')]
s4=s4.replace('오른쪽 끝','오른쪽 끝')
pre=s[s.index('<div class="half"><div><h3>매 주행 전'):s.index('<h2>6.')].replace('배터리 11.5 V 이상','배터리 11.3 V 이상 (MSK, 12-25)')
W=list(csv.DictReader(open('/tmp/o4/waypoints.csv',encoding='utf-8-sig')))
f=lambda v:f'{float(v):g}'.replace('-','−')
def tab(k,n,last):
    o='<table><tr><th>순서</th><th>점</th><th class="n">도착 후 회전</th><th class="n">다음 직선</th></tr>'
    r=[w for w in W if w['route']==k]
    for w in r[:n]:
        t=float(w['turn_deg']); o+=f'<tr><td>{"출발" if w["idx"]=="0" else w["idx"]}</td><td>({f(w["x_m"])}, {f(w["y_m"])})</td><td class="n">{"0" if t==0 else ("+" if t>0 else "−")+f"{abs(t):.1f}°"}</td><td class="n">{float(w["leg_m"]):.2f}</td></tr>'
    return o+f'<tr><td colspan="4">{last}</td></tr></table>'
b=f'''<h1>0° 실주행 궤적·실행 초안</h1>
<p class="s">2026-12-24 · 4판, 12-25 01:17 Loop 판정 기준 결정 반영 · 초안이며 로봇에 보낸 것은 없음 · 좌표는 P001 기준 (x 앞, y 왼쪽, 반시계 +, m). C6 drive frame과 같고 앵커는 (3.311, 0.010).</p>
<h2>1. 결론</h2>
<ul>
<li><b>한 주행은 Loop 1바퀴 또는 Zigzag 1회다.</b> 같은 선을 반복하지 않는다. 16회 구성(Loop와 Zigzag, 정·역 각 4회)은 그대로다.</li>
<li><b>오른쪽 끝은 x 6.36 m (P022)</b>로 3판과 같다. P024 방향으로 늘린 상태를 유지한다.</li>
<li><b>먼 쪽 직선을 함정에서 떼었다.</b> (5.3, −0.4)까지 2 cm에서 <span class="r">40 cm</span>로, (5.8, 0.4)까지 2 cm에서 <span class="r">10 cm</span>로 늘었다. 위쪽 직선은 y +0.3, 돌아오는 직선은 복도 중앙선 y 0이다.</li>
<li><b>하루 8회는 0.03 m/s에서 약 2시간 10분</b>이다(실험 B와 사전 시험 제외). 3판은 4시간 30분이었다.</li>
<li><b>Loop 판정 기준을 부호 일치로 정했다</b> (MSK, 12-25 01:17 KST). 가이드의 0.5° 기준 결과도 함께 보고한다(3절).</li>
</ul>
<table><tr><th>한 번 주행의 채점 거리</th><th class="n">기존</th><th class="n">3판</th><th class="n">4판</th><th class="n">4판 대각선 / 직선</th><th class="n">주행 시간 0.03 / 0.06 m/s</th></tr>
<tr><td>Loop 정·역</td><td class="n">29.2 m (3바퀴)</td><td class="n">40.8 m (3바퀴)</td><td class="n"><b>13.4 m</b> (1바퀴)</td><td class="n">0 / 13.4 m</td><td class="n">11.7 / 9분</td></tr>
<tr><td>Zigzag 정·역</td><td class="n">6.4 m</td><td class="n">29.4 m (2회)</td><td class="n"><b>14.0 m</b> (1회)</td><td class="n"><b>8.7</b> / 5.4 m</td><td class="n">14.1 / 11분</td></tr></table>
<p><b>대각선 판정 여유:</b> 대각선은 가장 가까운 90° 배수에서 41.5° 이상 떨어져 있어, 37.5° 문턱까지 가장 작은 여유가 4.0°다. 기존 선은 1.2°였다.</p>

<h2>2. 뒤쪽을 x 6.36 m까지만 쓰는 이유</h2>
<table><tr><th style="width:24%">구간</th><th>기록</th><th style="width:27%">이번 설계</th></tr>
<tr><td>x 0–6.36 (P001–P022)</td><td>C6 보정에 쓰인 station 22개가 있는 범위</td><td>두 궤적 모두 이 안에 둠</td></tr>
<tr><td>x 6.66, 6.96 (P023, P024)</td><td>station sweep이 중간에 끊겨 36개 각도 중 21개, 23개만 있음. 그래서 C6 보정에 들어가지 않음. 중앙선에서의 제자리 회전 자체는 문제가 없었음</td><td>쓰지 않음. 두 station을 마저 재면 x 6.96까지 늘릴 수 있음</td></tr>
<tr><td>x 4.4–5.85</td><td>가로 타일 틈에서 대각선 주행이 자주 멈춤 (멈춤 17건 중 (4.5–4.8, −0.3–0)에서 4건)</td><td>대각선은 넣지 않음. y +0.3과 y 0 직선으로만 통과</td></tr>
<tr><td>x 9.2 이상</td><td>끝 커튼(x 10.2)에서 1 m 이내</td><td>가까이 가지 않음. 가장 먼 점에서도 커튼까지 3.8 m</td></tr>
<tr><td>x 6 근처부터</td><td>LiDAR 맞춤이 약해질 수 있음 (반복되는 벽에서 위치가 튀었다는 기록, 원인 미해결)</td><td>RF를 끈 시험으로 먼저 확인</td></tr></table>
<h3>기존 선을 역방향으로 못 쓰는 이유</h3>
<ul><li><b>Loop (5.3, −0.4):</b> 역방향의 90° 회전이 함정 한가운데 놓인다. 여기서 미끄러짐과 회전 막힘이 반복됐다.</li><li><b>Zigzag 끝 (5.8, 0.4):</b> 역방향은 여기서 돌아 출발해야 하는데, R13은 이 자리 회전 중 멈췄고 R30은 돌고 난 뒤 (5.5, 0.24)에서 끌려 멈췄다.</li><li><b>Zigzag (4.8, −0.4) → (3.8, 0.4):</b> 역방향에서만 정면 벽 여유가 4 cm로 줄고, 옆으로 5 cm 벗어나면 0 cm다.</li></ul>

<h2>3. 실험 A 궤적</h2>
<img src="fig1_loop.png" style="width:97%"><img src="fig2_zigzag.png" style="width:97%">
<div class="half"><div><h3>Loop 정방향 (시계 방향, 1바퀴)</h3>{tab('LF',8,'(0.36, 0)에서 +90° 자세로 끝')}</div><div><h3>Loop 역방향 (반시계 방향, 1바퀴)</h3>{tab('LR',8,'(0.36, 0)에서 −90° 자세로 끝')}</div></div>
<div class="half"><div><h3>Zigzag 정방향 (1회)</h3>{tab('ZF',14,'(0.7, 0)에서 137.9° 자세로 끝')}</div><div><h3>Zigzag 역방향 (1회)</h3>{tab('ZR',14,'(0.7, 0)에서 −135° 자세로 끝')}</div></div>
<p class="s">90°가 넘는 회전도 모두 도구 한계(한 번에 120°) 안이다. 점 번호는 waypoints.csv의 idx와 같다.</p>
<h3>직선을 함정에서 얼마나 떼었나</h3>
<table><tr><th>함정</th><th class="n">3판 직선까지</th><th class="n">4판 직선까지</th><th>이 선을 고른 근거</th></tr>
<tr><td>(5.3, −0.4)</td><td class="n">0.02 m</td><td class="n"><b>0.40 m</b></td><td>돌아오는 직선을 중앙선으로 옮김. x 4.5–6.36의 중앙선은 station마다 36개 방향 회전을 마친 자리다. 아래쪽 y −0.3 직선은 x 5.2–5.5에서 멈춘 적이 있어 피했다</td></tr>
<tr><td>(5.8, 0.4)</td><td class="n">0.02 m</td><td class="n"><b>0.10 m</b></td><td>y +0.3은 A1 주행이 x 6.87까지 한 번에 달린 선이다. 이때 (5.8, 0.4) 옆을 실제 y 0.33–0.34로 지나갔다</td></tr>
<tr><td>(3.0, 0.25)</td><td class="n">0.13 m</td><td class="n">Loop 0.05 m<br>Zigzag 0.28 m (대각선)</td><td>y를 0.38에서 0.3으로 내리면서 Loop만 가까워졌다. 여기는 제자리 회전에서 걸린 자리이고, A1은 이 옆을 직선으로 통과했다</td></tr></table>
<p><b>더 떼기는 어렵다.</b> (5.3, −0.4)와 (5.8, 0.4) 사이로 지나도 두 함정에서 동시에 떨어질 수 있는 거리는 최대 0.47 m다. 바깥쪽은 벽에서 0.45 m를 지키면 y +0.48, −0.50까지라 함정에서 8–10 cm밖에 못 벗어난다. 이 두 곳에서 모두 0.5 m를 떼려면 오른쪽 끝을 x 5.0 안쪽으로 줄여야 해서 P024 쪽으로 늘린 의미가 없어진다.</p>
<table><tr><th>지도로 계산한 여유 (정·역 모두)</th><th>4판</th><th>기준</th></tr>
<tr><td>회전 자리에서 함정까지</td><td>가장 가까운 곳 0.505 m: Zigzag (3.5, 0.32). Loop는 0.57 m 이상</td><td>0.5 m (제안값)</td></tr>
<tr><td>정면 벽 여유 (로봇 앞 정지 상자 기준)</td><td>10 cm 이상, 옆으로 5 cm 벗어나도 7 cm 이상</td><td>0보다 커야 함</td></tr>
<tr><td>긴 직선의 옆 벽</td><td>y +0.3에서 0.54 m, y −0.42에서 0.46 m, 중앙선 0.88 m</td><td>0.45 m (경로 도구)</td></tr>
<tr><td>대각선이 끌린 기록이 있는 자리까지</td><td>8 cm 이상. 가장 가까운 곳은 (2.8, −0.4)로 한 번 기록됨</td><td>기준 없음</td></tr></table>
<h3>1바퀴로 줄여도 구간 수는 충분한가</h3>
<p><b>구간 수는 충분하다.</b> 실험 A 가이드에는 필요한 구간 수가 없다. 오늘 받은 정책 검증 계획서의 하한(상태별 유효 거래 30건, 떨어진 회전 3회)을 빌려 견주면 모두 넘는다.</p>
<table><tr><th>한 번 주행 (0.03 m/s)</th><th class="n">떨어진 회전</th><th class="n">대각선이면서 회전 중 (Both가 제외)</th><th class="n">회전 중 전체 (Turn이 제외)</th><th class="n">대각선 직진</th></tr>
<tr><td>기존 Loop 3바퀴 (실측 재생)</td><td class="n">13회</td><td class="n">136건</td><td class="n">835건</td><td class="n">없음</td></tr>
<tr><td>새 Loop 1바퀴 (예상)</td><td class="n">7회</td><td class="n"><b>약 70건</b></td><td class="n">약 410건</td><td class="n">없음</td></tr>
<tr><td>새 Zigzag 1회 (예상)</td><td class="n">13회</td><td class="n"><b>약 95건</b></td><td class="n">약 660건</td><td class="n">약 1,000건</td></tr></table>
<p class="s">예상은 회전 90°에 17.9초, RF 간격 0.3초, 유효 비율 98%로 계산했다. 같은 식으로 기존 Loop를 계산하면 127건으로 실측 136건과 비슷하다.</p>
<p><b>대신 정책 차이가 작게 나올 수 있다.</b> 기존 Loop 실측을 C6 필터로 다시 돌려 한 바퀴씩 잘라 보았다. 전체를 돌린 값은 계획서의 5.40, 4.02, 2.60°와 같게 나왔다.</p>
<table><tr><th>기존 Loop, 헤딩 RMSE (1초 격자, 초기값 20개 중앙값)</th><th class="n">Fixed</th><th class="n">Both</th><th class="n">Turn</th><th class="n">Fixed − Both</th><th class="n">Fixed − Turn</th></tr>
<tr><td>3바퀴 이어서</td><td class="n">5.40°</td><td class="n">4.02°</td><td class="n">2.60°</td><td class="n"><b>1.37°</b></td><td class="n">2.72°</td></tr>
<tr><td>1바퀴째만 새로 시작</td><td class="n">3.41°</td><td class="n">2.70°</td><td class="n">2.90°</td><td class="n">0.62°</td><td class="n">0.78°</td></tr>
<tr><td>2바퀴째만 새로 시작</td><td class="n">2.85°</td><td class="n">2.49°</td><td class="n">4.66°</td><td class="n">0.26°</td><td class="n">−1.60°</td></tr>
<tr><td>3바퀴째만 새로 시작</td><td class="n">3.19°</td><td class="n">2.83°</td><td class="n">3.29°</td><td class="n">0.36°</td><td class="n">−0.10°</td></tr></table>
<ul><li>한 바퀴에서도 Both가 세 번 모두 Fixed보다 낫다. 그러나 가이드 기준 0.5°를 넘은 것은 한 번뿐이다. 기존 한 바퀴는 9.6 m에 회전 4회라, 13.4 m에 회전 7회인 새 Loop와 같지는 않다.</li><li>Turn은 한 바퀴에서 순위가 바뀐다. 3바퀴에서 본 큰 이득은 오차가 쌓인 뒤에 나온 것으로 보인다(추론).</li>
<li><b>결정 (MSK, 2026-12-25 01:17 KST):</b> Loop 8회의 Fixed − Both 중앙값이 0보다 크고, 정·역과 두 날짜의 부호가 같으면 통과다. 0.5° 기준을 넘었는지도 함께 보고한다. 새 주행 데이터를 보기 전에 정했지만, 첫 Loop 정방향 주행은 2분 16초 전에 이미 실행을 시작했다. 자세한 기록은 Loop_판정기준_결정기록.md에 있다.</li></ul>
<h3>실험 A 비교에서 달라지는 점</h3>
<ul><li><b>기존 주행과 RMSE 절댓값을 바로 비교할 수 없다.</b> 같은 주행 안에서 필터 여섯 개의 차이(예: Fixed − Both)를 비교한다. 기존과는 겹치는 구간만 견준다.</li>
<li><b>정·역은 같은 선의 반대 방향이다.</b> 다만 Zigzag 한 번에도 +x로 가는 길과 −x로 오는 길이 함께 들어 있다. 그래서 주행 전체가 아니라 같은 구간끼리 짝지어 정·역을 비교한다.</li>
<li><b>Zigzag의 헤딩 RMSE는 대각선과 직선을 나누어 적는다.</b> 거리의 38%가 직선이다.</li>
<li>네 궤적 모두 P001에서 정렬하고 출발하므로 역방향 시작점을 새로 등록할 필요가 없다.</li></ul>
'''
s5=f'''<h2>5. 실행 순서</h2>
<h3>먼저 할 시험 (RF 끔, 0.06 m/s)</h3>
<ol><li><b>먼 쪽 모서리:</b> (6.36, 0.3)과 (6.36, 0)에서 90° 회전을 양쪽 방향으로 한 번씩. (6.36, 0)은 station P022 자리라 36개 방향 회전 기록이 있지만, (6.36, 0.3)에서 돌아 본 기록은 없다. 옆의 (6.25, 0.09)에서 전에 13 cm 밀린 적이 있다.</li>
<li><b>y +0.3 직선을 −x 방향으로:</b> A1은 +x 방향으로만 달렸다. 역방향에서 (5.8, 0.4)와 (3.0, 0.25) 옆을 지날 때 끌리는지 본다.</li>
<li><b>x 6 너머 LiDAR 맞춤:</b> 위 두 시험 중에 위치가 튀지 않는지 본다.</li>
<li><b>새 Zigzag 1회:</b> 새 꼭짓점 회전과 돌아오는 지그재그를 확인한다.</li></ol>
<p><b>먼 쪽이 안 되면</b> 오른쪽 끝을 x 4.57로 당긴다. 한 주행이 Loop 9.1 m, Zigzag 10.4 m가 된다.</p>
<table><tr><th>날</th><th>순서</th></tr>
<tr><td>1일차</td><td>Q0 → R01 Loop 정 → R02 Zigzag 역 → R03 Zigzag 정 → R04 Loop 역 → S1 (P1) → S2 (P2) → R05 Zigzag 정 → R06 Loop 역 → R07 Loop 정 → R08 Zigzag 역</td></tr>
<tr><td>2일차</td><td>Q0 → R09 Loop 역 → R10 Zigzag 정 → R11 Zigzag 역 → R12 Loop 정 → S3 (P2) → S4 (P1) → R13 Zigzag 역 → R14 Loop 정 → R15 Loop 역 → R16 Zigzag 정</td></tr></table>
<table><tr><th>주행</th><th>끝나는 자세</th><th>P001 복귀 (RF 끔, 0.06 m/s, 약 1.5분)</th></tr>
<tr><td>Loop 정</td><td>(0.36, 0), +90°</td><td>왼쪽 90° → 0.36 m → 왼쪽 180° (둘로)</td></tr>
<tr><td>Loop 역</td><td>(0.36, 0), −90°</td><td>오른쪽 90° → 0.36 m → 왼쪽 180° (둘로)</td></tr>
<tr><td>Zigzag 정</td><td>(0.7, 0), 137.9°</td><td>@ZF@</td></tr>
<tr><td>Zigzag 역</td><td>(0.7, 0), −135°</td><td>@ZR@</td></tr></table>
<table><tr><th>하루 8회 (주행, 복귀, 준비·종료)</th><th class="n">0.03 m/s</th><th class="n">0.06 m/s</th></tr><tr><td>Loop 4회 + Zigzag 4회</td><td class="n"><b>약 2시간 10분</b></td><td class="n">약 1시간 50분</td></tr></table>
<p><b>초안의 측정 속도는 0.03 m/s다.</b> 12-25 01:15에 실행한 첫 Loop 정방향 주행은 0.06 m/s다. 기존 Loop와 Zigzag가 모두 0.03이었다. 다만 대각선 끌림은 0.03에서 127구간 중 17번, 0.06에서 27구간 중 3번 기록돼 속도만으로는 줄지 않았다. 시간에는 실험 B와 사전 시험, 배터리 교체를 넣지 않았다.</p>
'''
s6='''<h2>6. 무엇이 실측이고 무엇이 아직인가</h2>
<table><tr><th style="width:20%">구분</th><th>내용</th></tr>
<tr><td>기록에서 직접 확인</td><td>station 위치와 sweep 각도 수, C6 보정 범위, 기존 주행의 채점 거리, y ±0.4 직선을 x 5.3까지 3바퀴 달린 기록, y +0.3 직선을 x 6.87까지 한 번 완주한 기록과 그때의 실제 위치, 12-03 지도 위 벽 여유, 기존 Loop를 한 바퀴씩 다시 돌린 필터 결과</td></tr>
<tr><td>주행 세션 보고를 인용</td><td>(3.0, 0.25)와 (5.3, −0.4) 함정, 0.5 m 금지 반경(제안값), 대각선 멈춤 17건의 위치. (5.8, 0.4)는 R13이 멈춘 자리라 이 초안에서 함정에 더했다</td></tr>
<tr><td>추론</td><td>(6.36, 0.3)과 (4.57, 0)에서 돌 수 있다는 판단. 가까운 중앙선 station에서는 회전이 끝났지만 <b>두 자리에서 돌아 본 기록은 없다.</b> 유효 거래 수와 소요 시간은 계산값이다</td></tr>
<tr><td>현장에서 확인</td><td>5절의 사전 시험 네 가지, 실험 B의 P1과 P2 회전, 레버암 r, 12-03 이후 놓인 물건</td></tr>
<tr><td>아직 검증 안 됨</td><td>새 궤적 자체의 RF 주행. R49i로 0.06 m/s, 16 m, 약 13분짜리 RF 왕복 시험은 12-24 18:15에 끝까지 완주했다. 새 주행(0.03 m/s에서 11.7분, 14.1분)과 길이가 비슷하다. 이 시험의 상세 분석은 주행 세션에서 진행 중이다</td></tr></table>
<h3>PC 쪽에서 필요한 것</h3>
<ul><li>plan 파일은 PC의 지도 위 경로 도구로 만들어 벽, 함정, 커튼 검사를 통과시켜야 한다. 이 초안의 route_steps.txt는 그 입력용이며 plan이 아니다. 도구가 함정 옆 직선 통과를 막지 않는지도 확인한다.</li><li>RF를 켜고 자유 경로를 달리는 스크립트는 PC 시험까지 끝났다.</li><li>실험 B의 회전 뒤 3초 정지를 plan에 넣는 방법이 필요하다. 지금 단계 목록에는 직진과 회전만 있다.</li></ul>
</html>'''
T=open('/tmp/o4/route_steps.txt').read()
for k in('ZF','ZR'):
    m=re.search(rf'\[{k} 복귀\]\n(.*)',T).group(1); m=re.sub(r'(\d+\.\d)\d*도',r'\1°',m); m=re.sub(r'앞으로 (\d\.\d)\d* m',r'\1 m',m).replace(', ',' → '); s5=s5.replace(f'@{k}@',m)
RF=open('rf.txt').read().strip()
open('doc.html','w').write(css+b+s4+s5+pre+s6.replace('@RF@',RF))
