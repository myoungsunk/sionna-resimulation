import re,json,hashlib,csv
from pathlib import Path
from collections import Counter
base=Path(__file__).resolve().parent
out=base.parents[1]/"outputs"
rd=base/"_workspace"/"2026-12-16-001-bd58"
def read(p):return p.read_text(encoding="utf-8-sig")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
g=read(rd/'gates.json')
g=json.loads(g[g.index('{'):])
assert g['gate']['exit_code']==0
rate=f"{g['change_rate']['rate']*100:.1f}%"
a=read(rd/'01_input.txt')
assert a==read(base/'draft.txt')
sep='<!-- HUMANIZE-SUMMARY -->'
b,log=read(rd/'final.md').split(sep)
for reg in [r'\d[\d,.]*\d|\d',r'[A-Za-zακσ_]+',r'\]\(([^)]+)\)',r'°|%p|%|±',r'\\\(.+?\\\)',r'(?m)^#+.*$',r'\*\*[^*]*\*\*']:
    assert re.findall(reg,a)==re.findall(reg,b),reg
for link in re.findall(r'\]\(([^)]+)\)',b):
    if not link.startswith('https://'):assert (out/link).is_file()
for p,h in re.findall(r'(?m)^(\S+\.csv) ([a-f0-9]{64})$',read(base/'review.md')):assert sha(out/p)==h
with (out/"integrity_calibration.csv").open(encoding='utf-8-sig') as f:r={(rec['run'],rec['method']):rec for rec in csv.DictReader(f)}
fields=['median_yaw_rmse_deg','mean_yaw_half_width95_deg','yaw_cov_50_pct','yaw_cov_95_pct','yaw_six_level_mean_abs_gap_pp','xy_cov95_pct']
for row,key in zip([s for s in b.splitlines() if s.startswith(('| B Loop ·','| C2 ·'))],[('B','Real_C6'),('B','Real_SG0'),('C2','Real_C6'),('C2','Real_SG0')],strict=True):
    assert re.findall(r'\d+\.\d+',row)==[f"{float(r[key][k]):.2f}" for k in fields]
log=json.loads(log.strip()[4:-3])
assert log['self_check']=='6/6' and log['grade']=='B' and not log['residual_findings']
log.update(change_rate=rate,restored=0,held=0,gate='OK')
b=b.replace('## 1. 실측에서 96%가 뜻하는 것','## 1. 실측에서 96%가 뜻하는 것\n\n![R13 방위 구간의 신뢰수준과 실제 포함률](integrity_calibration.png)')
assert (out/'integrity_calibration.png').is_file()
b+=f'''<details>
<summary>문장 검토 기록</summary>

윤문 완료. 경로 light / 변경률 {rate} / 등급 B / 자체검증 6/6 통과. 예비 진단에서 위험도가 낮아 별도 진단은 생략했다. “구간 밖에 놓인 시점과 시드 조합”을 “구간을 벗어난 시점·시드 조합”으로 다듬었다. 공통 검사를 통과해 추가 교정은 생략했다. 복원하거나 보류한 문장과 남은 경고는 없다.

</details>

{sep}
<!-- {json.dumps(log,ensure_ascii=False)} -->
'''
dest=out/'integrity_metrics_KO.md'
dest.write_text(b,encoding='utf-8')
assert read(dest)==b and b.count(sep)==1
result={p.name:sha(p) for p in [dest,out/'integrity_calibration.csv',out/'integrity_calibration.png',base/'compare.py',base/'plot.py',Path(__file__)]}
(base/'checked.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print('checks passed',len(re.findall(r'\]\(https://',b)),rate,sha(dest))
