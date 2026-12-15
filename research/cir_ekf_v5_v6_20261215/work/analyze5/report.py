from pathlib import Path
import pandas as pd,numpy as np
import json,html,base64,re,hashlib
a=Path(__file__).resolve().parent; out=a.parents[1]/'outputs/CIR_v5_analysis'
draft=a.parent/'_workspace/2026-12-15-007-c007'
def txt(f):return f.read_text(encoding='utf8')
s=txt(draft/'final.md').split('<!-- HUMANIZE-SUMMARY -->')[0].strip()
assert re.findall(r'\d+(?:\.\d+)?',s)==re.findall(r'\d+(?:\.\d+)?',txt(draft/'01_input.txt'))
paras=s.split('\n\n');assert len(paras)==9
def para(i):return '<p>'+html.escape(paras[i])+'</p>'
def graph(i):
 name=next(out.glob('0'+str(i)+'_*.png'))
 return '<figure><img alt="'+['','R5 스테이션별 교차검증 오차','C6 주행 성능 비교','시드별 Hybrid 방위 오차 변화'][i]+'" src="data:image/png;base64,'+base64.b64encode(name.read_bytes()).decode()+'"></figure>'
t=pd.read_csv(out/'ekf_summary.csv')
r=pd.read_csv(out/'r5_summary.csv').query('model=="M5"')
m=r.method.tolist();names=['PRIMARY','V4 MP','ContTpl','ResMP 0.8 P','ResMP 0.8 S','ResMP 1.2 S','Hybrid']
q=pd.read_csv(out/'drive_s2.csv').query('model=="M5" and grid=="st22" and zone=="all"').set_index(['run','method'])
def s_table():
 rows=''
 for k,n in zip(m,names):
  cells=''
  for run in ('B','C2'):
   x=q.loc[(run,k)]
   cells+=f'<td>{x.rms:.4f}</td><td>{x.mean_res:+.4f}</td><td>{x.lag1_corr:.3f}</td>'
  rows+=f'<tr><th>{n}</th>{cells}</tr>'
 return '<div class="scroll"><table><thead><tr><th>주행 관측치</th><th colspan="3">B · Loop</th><th colspan="3">C2 · Zigzag</th></tr><tr><th>기법</th>'+2*'<th>RMS</th><th>평균 잔차</th><th>lag-1 상관</th>'+'</tr></thead><tbody>'+rows+'</tbody></table></div>'
rows={}
for (model,reg,basis,run,seg),d in t.groupby(['model','regime','basis','run','segment']):
 key='/'.join([model,reg[:2],basis,run,seg])
 d=d.set_index('method').loc[m]
 assert len(d)==7
 row=''
 for (k,x),name in zip(d.iterrows(),names):
  def stat(key):
   val=float(x[key]);gain=x['gain_pct_'+key]
   diff='기준' if k==m[0] else f'{gain:+.2f}%'
   cls='ref' if k==m[0] else ('pos' if gain>=0 else 'neg')
   return f'<td>{val:.3f}<small class="{cls}">{diff}</small></td>'
  wins='—' if k==m[0] or pd.isna(x.wins_both) else str(int(x.wins_both))+' / 20'
  row+=f'<tr><th>{name}</th>'+stat('head_rmse_med_deg')+stat('xy_rmse_med_cm')+stat('last60_rmse_med_deg')+f'<td>{int(x.n_seeds_last60_gt6)} / 20</td><td>{x.nees3_med:.2f}</td><td>{wins}</td></tr>'
 rows[key]=[str(int(d.iloc[0].n_eval_txn)),row]
assert len(rows)==24
head='''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CIR v5 | R5 정지 스윕과 B·C2 주행</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f1f5f8;color:#132e41;font:17px/1.8 "Malgun Gothic",system-ui,sans-serif;word-break:keep-all;overflow-wrap:anywhere}
main{max-width:1130px;margin:auto;background:white;padding:0 5% 44px;padding-inline:clamp(16px,4.4vw,56px)}
header{padding:45px 0 21px;border-bottom:3px solid #173d68}h1{font-size:clamp(27px,3.8vw,41px);line-height:1.4;letter-spacing:-1.4px;margin:12px 0 20px}h2{font-size:25px;margin:30px 0 10px;line-height:1.4;letter-spacing:-.6px}h3{font-size:18px;margin:22px 0 9px}
header p{font-size:19px}p{margin:12px 0 18px}header strong,h2 span{color:#2555a5;font:700 15px/1.5 "Segoe UI",sans-serif;letter-spacing:1px}
h2 span{display:block;margin-bottom:7px}section{padding:6px 0 22px;border-bottom:1px solid #dae3ec}figure{margin:20px 0;overflow:auto;border:1px solid #dce5ea;border-radius:10px}img{display:block;min-width:805px;width:100%}.note,footer{color:#496274;font-size:14px;line-height:1.8}nav{display:flex;gap:10px 20px;flex-wrap:wrap;font-size:15px}a{color:#205098;text-decoration:none}a:hover{text-decoration:underline}div.ui{display:flex;flex-wrap:wrap;gap:12px 18px;padding:15px;background:#eef4fa;border-radius:8px}
label{font-size:13px;color:#45617a;flex:1;min-width:142px}select{display:block;width:100%;padding:9px 6px;border:1px solid #b6c8dd;background:white;color:#153455;font:600 15px 'Malgun Gothic',sans-serif;border-radius:5px}
.scroll{overflow-x:auto}table{border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap;width:100%;line-height:1.5}
th,td{padding:10px 12px;border-bottom:1px solid #dce5ec;text-align:right}th:first-child{text-align:left}th{color:#294f70}thead{background:#edf3f8}tbody tr:first-child{background:#f1f6fa}tbody tr:hover{background:#e0f4ee}small{display:block;font-size:13px;font-weight:600}.pos{color:#007360}.neg{color:#ae3c20}.ref{color:#708294}
details{margin:16px 0}summary{color:#205098;cursor:pointer}footer{margin-top:24px}code{font:14px Consolas,monospace}
@media print{main{padding:0}header{padding:0}nav{display:none}figure,.scroll{break-inside:avoid}img{min-width:0}body{font-size:12px}table{font-size:11px}td,th{padding:6px}}
</style><main>
<header><strong>CIR v5　/　2026.12.15　/　R13</strong><h1>정지 스윕에서 줄어든 오차가<br>주행 중에도 줄었을까?</h1>'''
body=head+para(0)+'''<nav><a href="#r5">R5 스윕</a><a href="#ekf">주행 EKF</a><a href="#tail">마지막 60초</a><a href="#choose">조건별 결과표</a><a href="#s2">주행 관측 잔차</a></nav></header>
<section id="r5"><h2><span>01　/　STATION SWEEP</span>중거리에서 가장 큰 차이가 났습니다</h2>'''+para(1)+graph(1)+para(2)+'''<p class="note">M5 스테이션 모델을 썼습니다. 전체 RMS는 각 자세의 제곱오차를 평균한 뒤 제곱근을 취했습니다. 26,090개 거래가 895개 자세를 구성합니다. 중거리는 0.8 ≤ |dx| &lt; 2.0 m입니다.</p></section>
<section id="ekf"><h2><span>02　/　EKF</span>경로별로 가장 정확했던 기법</h2><p class="note">R2 전체 구간 · M5 · H2 · C6. 추출 기법별로 R5에서 관측 모델과 분산을 다시 구했습니다. 모든 기법이 같은 22개 스테이션 격자와 연속 분산 보간을 사용합니다.</p>'''+graph(2)+para(3)+para(4)+'''</section>
<section id="tail"><h2><span>03　/　LAST 60 s</span>전체 구간과 마지막 60초의 차이</h2>'''+para(5)+graph(3)+para(6)+'''</section>
<section id="choose"><h2><span>04　/　EXPLORE</span>같은 조건의 PRIMARY와 비교하기</h2>
<div class="ui">
<label>경로<select id="run"><option value="B">B · Loop</option><option value="C2">C2 · Zigzag</option></select></label>
<label>초기화 · 구간<select id="basis"><option>R2</option><option>box</option></select></label>
<label>관측 모델<select id="model"><option>M5</option><option>M4</option></select></label>
<label>관측 분산 Rss<select id="reg"><option value="C6">C6 · 기법별</option><option value="C7">C7 · PRIMARY 고정</option></select></label>
<label>평가 범위<select id="seg" disabled><option value="full">전체</option><option value="lap1">첫 바퀴</option><option value="lap2_partial">둘째 바퀴 일부</option></select></label></div>
<h3 id="caption" aria-live="polite">B · R2 · M5 · C6　/　2,316건</h3>
<div class="scroll"><table><thead><tr><th>기법</th><th>방위 (°)</th><th>위치 (cm)</th><th>마지막 60초<br>방위 (°)</th><th>마지막 60초<br>6° 초과</th><th>NEES₃</th><th>두 지표<br>동시 개선</th></tr></thead><tbody id="results">'''+rows['M5/C6/R2/B/full'][1]+'''</tbody></table></div>
<p class="note">RMSE는 시드 중앙값입니다. 그 아래의 <b class="pos">양수(+)</b>는 오차 감소율, <b class="neg">음수(-)</b>는 오차 증가를 뜻합니다. NEES₃는 시드별 시간 평균의 중앙값입니다. 동시 개선은 같은 시드에서 방위와 위치 RMSE가 모두 감소한 횟수입니다. 시드별 원표가 있는 M5 전체 구간만 집계했습니다. 바퀴별 결과는 B의 box 조건에만 있습니다.</p></section>
<section id="s2"><h2><span>05　/　OBSERVATIONS</span>관측 오차만으로 주행 순위를 예측하기 어려운 이유</h2>'''+para(7)+s_table()+'''<p class="note">S2 · 스테이션 22곳 · M5. 참조 궤적에서 관측값과 모델 예측값의 차이를 계산했습니다. B 2,695건, C2 1,407건으로 EKF 평가 시간대를 자르기 전의 전체 유효 관측을 사용했습니다. lag-1은 이웃한 잔차 간 상관계수입니다.</p></section>'''
foot='''<footer>'''+para(8)+'''<details><summary>기법 이름과 검증 범위</summary>'''+''.join('<b>'+n+'</b>　<code>'+k+'</code><br>' for n,k in zip(names,m))+'''<p>ContTpl은 연속 전력 보간 템플릿과 차분 자가보정을 사용합니다. Hybrid는 PRIMARY와 ResMP 0.8 S를 수신 전력에 따라 혼합합니다. v5의 V4 MP는 이번 입력에서 다시 계산한 비교군입니다.</p>
<p>관측 분산 배율은 κs = 7.309, κr = 6.98로 고정했습니다. 방법별 Rss는 스윕의 LOSO 오차 제곱과 패킷 표준편차 제곱의 합으로 정했습니다. C7은 PRIMARY의 Rss만 공유하고 기법별 관측 모델을 유지합니다. 반올림 전 값으로 감소율을 구했습니다.</p><p>기존 v5 결과 01–05와 스테이션별 계수·자세 표를 이용한 재집계입니다. 원본 파일 해시 대조, 26개 스테이션 교차검증 재계산, M5 시드별 중앙값 대조를 마쳤습니다. 독립 주행 검증은 포함하지 않았습니다.</p></details></footer></main>'''
js='''const data='''+json.dumps(rows,ensure_ascii=False)+''';
const get=id=>document.getElementById(id);
function render(){
 const [model,reg,basis,run]=['model','reg','basis','run'].map(x=>get(x).value);
 const seg=get('seg');seg.disabled=!(basis==='box' && run==='B');if(seg.disabled)seg.value='full';
 const [n,body]=data[[model,reg,basis,run,seg.value].join('/')];
 get('caption').textContent=[run,basis,model,reg,seg.options[seg.selectedIndex].text].join(' · ')+'　/　'+Number(n).toLocaleString('ko-KR')+'건';
 get('results').innerHTML=body;
}
document.querySelectorAll('select').forEach(el=>el.addEventListener('change',render));render();'''
(a/'report.js').write_text(js,encoding='utf8')
(out/'CIR_v5_report.html').write_text(body+foot+'<script>'+js+'</script></html>',encoding='utf8')
print('Report built',len(rows),len(body))

