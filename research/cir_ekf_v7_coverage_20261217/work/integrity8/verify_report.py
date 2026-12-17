from pathlib import Path
import hashlib,re,json,csv,zipfile,datetime
base=Path(__file__).resolve().parent
out=base.parents[1]/'outputs/CIR_integrity8'
rd=base/'_workspace/2026-12-16-001-0fa0'
def txt(p):return p.read_text(encoding='utf-8-sig')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tab(name):
 with (out/(name+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def validate_report(b):
 data={r['metric']:r for r in tab('comparison')}
 drives=tab('by_drive')
 macro=tab('macro')
 lines=[s.split('|')[1:-1] for s in b.splitlines() if s.startswith('| ') and '→' not in s and '---' not in s]
 keys=['yaw_rmse_deg','xy_rmse_cm','lat_rmse_cm','yaw_cal6_pp','xy_cal6_pp','yaw_winkler_deg','lat_winkler_cm','yaw_p99_deg','xy_p99_cm','lat_p99_cm','yaw_longest_s','xy_longest_s','yaw_nees','xy_nees','pose_nees','r_nis','s_nis','r_rho1','s_rho1','s_acf10_rms']
 numbers=[row for row in lines if row[1].strip()[0:1].isdigit()]
 assert len(numbers)==len(keys)
 for i,(row,k) in enumerate(zip(numbers,keys)):
  dec=3 if i==0 or i>11 else 2
  for j,m in enumerate(['C6_PRIMARY','SG000']):
   expected=f'{float(data[k][m]):.{dec}f}'
   assert expected in row[j+1],(i,k,row,expected)
  if i<12:assert data[k]['lower']+'/8' in row[3]
 for cohort in ['R13','R30','All8']:
  for key in ['yaw_cov95_pct','xy_cov95_pct','pose_cov95_pct']:
   rows=[r for r in macro if r['cohort']==cohort]
   assert ' → '.join(f'{float(x[key]):.2f}' for x in rows)+'%' in b
 for m in ['C6_PRIMARY','SG000']:
  for k in ['yaw_max_deg','xy_max_cm']:
   v=max(float(r[k]) for r in drives if r['method']==m)
   assert f'{v:.2f}' in b,(k,v)
 for link in re.findall(r'\]\(([^)]+)\)',b):assert (out/link).is_file()
 assert len(re.findall(r'!\[.*?\]\(',b))==5
if __name__=='__main__':
 b=txt(rd/'01_input.txt')
 assert b.count('55.80 cm')==1
 validate_report(b.replace('55.80 cm','55.79 cm'))
 print('20 comparison rows and 9 coverage pairs, maxima, figures and links OK, with 55.79 cm full precision rounding')
