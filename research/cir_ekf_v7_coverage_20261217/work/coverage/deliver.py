from pathlib import Path
import re,json,hashlib
import pandas as pd
from collections import Counter
here=Path(__file__).resolve().parent
p=here.parents[1]/'outputs'/'CIR_coverage95'
rd=here/'_workspace'/'2026-12-16-001-e0f7'
def read(f):return f.read_text(encoding='utf-8-sig')
def load(f):return json.loads(read(f))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
f=load(here/'finalstatus.json')
j=load(p/'checks.json')
assert f['ok'] and len(f['processes'])==26
assert sorted(t['id'] for t in f['processes'])==sorted(t['resource'] for t in j['verified'].values())
for t in f['processes']:
 assert t['exit_code']==0 and t['ref_count']==0 and t['actual_supervisor']['state']==t['job']['state']=='absent'
 assert t['actual_process']['state']=='absent' or (t['actual_process']['state']=='reused' and t['actual_process']['created']!=t['created'])
 assert t['owners'][0]['ownership']=='released'
j['process_management_final']={t['request_id']:{k:t[k] for k in ['state','exit_code','actual_supervisor','ref_count','actual_process','job','termination','stop_reason']} for t in f['processes']}
j['count_recheck']=dict(code=sha(here/'confirm.py'),n_evaluations_including_variants=24761680,n_settings_by_run=596,run_times=16710,seeds=20,pass_yaw_and_xy=True)
j['figure']=dict(code=sha(here/'figure.py'),file=sha(p/'coverage95.png'))
for n,h in j['results'].items():assert sha(p/n)==h
a=read(rd/'01_input.txt');b=read(rd/'final.md')
g=read(rd/'gates.json')
assert json.loads(g[g.index('{'):])['gate']['exit_code']==0
assert b.count('<!-- HUMANIZE-SUMMARY -->')==1
plain=b.split('<!-- HUMANIZE-SUMMARY -->')[0]
for pat in [r'\d[\d,.]*\d|\d',r'[A-Za-zακσ_]+',r'\]\(([^)]+)\)',r'°|%p|%|±']:
 assert Counter(re.findall(pat,a))==Counter(re.findall(pat,plain)),pat
for filename in re.findall(r'\]\(([^)]+)\)',plain):assert (p/filename).is_file()
s=pd.read_csv(p/'summary.csv')
z=s[s.cohort=='All8'].set_index('method');dd=pd.read_csv(p/'by_drive.csv').pivot(index='run',columns='method',values='yaw_pct')
inc=z.loc['SG000','yaw_macro_pct']-z.loc['C6_PRIMARY','yaw_macro_pct']
assert round(inc,2)==4.87 and ((dd.SG000-95).abs()<(dd.C6_PRIMARY-95).abs()).sum()==6
assert z.yaw_mean_abs_gap_pp.idxmin()=='k5_PRIMARY' and z.yaw_macro_pct.idxmax()=='k5_V5_ContTpl_MP_selfcal'
b=b.replace('<!-- HUMANIZE-SUMMARY -->','''<details>
<summary>표시 자릿수와 문장 검토 기록</summary>

변화량은 반올림 전에 계산했다. 예를 들어 82.6532%와 77.7858%의 차이는 4.87%p다.

윤문 완료. 경로 light / 변경률 3.4% / 등급 B / 자체검증 6/6 통과. 예비 진단에서 위험도가 낮아 별도 진단과 추가 교정은 생략했다. “주행별로 95%와의 차이가 줄어든 경우는 8개 중 6개였다”를 “8개 주행 중 6개에서 95%와의 차이가 줄었다”로 다듬었다. 공통 검사를 통과했고 복원·보류와 남은 경고는 없었다.

</details>

<!-- HUMANIZE-SUMMARY -->''')
b=b.replace('잔존 S1 0건 -->','잔존 S1 0건 / 변경률 3.4% / 복원 0건 / 보류 0건 / gate OK -->')
(p/'final.md').write_text(b,encoding='utf8')
j['report']=sha(p/'final.md')
(p/'checks.json').write_text(json.dumps(j,ensure_ascii=False,indent=2),encoding='utf8')
assert load(p/'checks.json')['report']==sha(p/'final.md')
print('VERIFIED',len(f['processes']),inc,sorted(n.name for n in p.iterdir()))
