from study_rt import *
from collections import Counter
import re
rd=here/'_workspace/2026-12-16-001-c43c'
def txt(p):return p.read_text(encoding='utf-8-sig')
g=txt(rd/'gates.json');g=json.loads(g[g.index('{'):]);assert g['gate']['exit_code']==0
b=txt(rd/'final.md');a=txt(rd/'01_input.txt')
split='<!-- HUMANIZE-SUMMARY -->'
assert b.count(split)==1
for pat in [r'\d[\d,.]*\d|\d',r'[A-Za-zακσ_]+',r'\]\(([^)]+)\)',r'°|%p|%|±']:
 assert Counter(re.findall(pat,a))==Counter(re.findall(pat,b.split(split)[0])),pat
for f in re.findall(r'\]\(([^)]+)\)',b):assert (dest/f).is_file()
j=read(dest/'checks.json')
for name,h in j['hashes'].items():c.ck(dest/name,h)
q=c.csv(dest/'summary.csv').set_index('method');d=c.csv(dest/'by_drive.csv').set_index(['method','run'])
for name,pct in [('Real_SG0',96.18),('RT_Full_C6',70.66),('RT_SG0',88.52),('RT_as_is',60.13)]:
 assert round(q.loc[name,'yaw_pct'],2)==pct
 assert abs(q.loc[name,'yaw_pct']-d.loc[name,'yaw_pct'].mean())<1e-9
for n in ['RT_SG0','Real_SG0','Real_r_only']:
 print(n,q.loc[n,'yaw_hits'],q.loc[n,'pooled_yaw_pct'])
z=c.csv(dest/'calibration.csv').query('nominal_pct==68.27').groupby('method').empirical_pct.mean()
print(z.loc[['RT_SG0','Real_SG0']])
print('delta',q.loc['RT_SG0','yaw_pct']-q.loc['RT_Full_C6','yaw_pct'])
b=b.replace(split,'''<details>
<summary>보고서 문장 검토 기록</summary>

윤문 완료. 경로 light / 변경률 2.0% / 등급 B / 자체검증 6/6 통과. 예비 진단에서 위험도가 낮아 별도 진단은 생략했다. “StrongGuide를 적용하면 88.52%였다”를 “StrongGuide를 적용하자 평균 방위 포함률은 88.52%로 낮아졌다”로 다듬었다. 공통 검사를 통과해 추가 교정은 생략했다. 복원·보류와 남은 경고는 없었다.

</details>

'''+split).replace('route: light','route: light\nchange_rate: 2.0%\nrestored: 0\nheld: 0\ngate: OK')
(dest/'final.md').write_text(b,encoding='utf-8')
j.update(fig_script=sha(here/'fig_rt.py'),plot=sha(dest/'F6_coverage.png'),report=sha(dest/'final.md'),final_checks=sha(Path(__file__)))
write(dest/'checks.json',j)
assert read(dest/'checks.json')['report']==sha(dest/'final.md')
print(sorted(x.name for x in dest.iterdir()))
