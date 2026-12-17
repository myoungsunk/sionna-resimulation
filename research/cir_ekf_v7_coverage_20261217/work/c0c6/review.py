from metrics import *
from pathlib import Path
import re,collections,zipfile
rd=here/'_workspace/2026-12-17-001-709b'
def read(p):return p.read_text(encoding='utf-8-sig')
def verify(text):
 for link in re.findall(r'\]\(([^)]+)\)',text):assert (target/link).is_file()
 assert text.count('![')==2
 for n,h in load(here/'checked.json')['tables'].items():assert sha(target/n)==h['sha256']
 S=csv(target/'summary.csv')
 numeric=[list(map(float,re.findall(r'(?<![A-Za-z])([−+-]?\d+\.\d+)%',r.replace('−','-')))) for r in text.splitlines() if r.startswith('|') and '%' in r and 'C6' not in r]
 numeric=[r for r in numeric if len(r)==4 or len(r)==3]
 assert len(numeric)==9
 for i,r in enumerate(numeric):
  cols=['e0_P0_pct','e6_P0_pct','e0_P6_pct','e6_P6_pct'] if i<3 else ['total_pp','error_pp','cov_pp']
  assert all(abs(S.loc[i,col]-val)<.005 for col,val in zip(cols,r,strict=True)),(i,r)
 ss=S.iloc[:3]
 assert all(f'{x:.1f}%' in text for x in ss.iloc[1][['error_share_pct','size_share_pct','shape_share_pct']])
 assert all(f'{x:.2f}%' in text for x in ss.size_increase_pct)
 assert f"{S.iloc[10].cov_share_pct:.1f}%" in text
 assert f"{S.iloc[3].error_share_pct:.1f}%" in text
 return 'OK'
if __name__=='__main__':
 print(verify(read(here/'draft.txt')))
