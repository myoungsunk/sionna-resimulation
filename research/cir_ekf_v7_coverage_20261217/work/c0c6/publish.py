from review import *
def publish():
 g=read(rd/'gates.json')
 g=json.loads(g[g.index('{'):])
 assert g['gate']['exit_code']==0
 rate=f"{g['change_rate']['rate']*100:.1f}%"
 a=read(rd/'01_input.txt');assert a==read(here/'draft.txt')
 sep='<!-- HUMANIZE-SUMMARY -->'
 b,log=read(rd/'final.md').split(sep)
 for pat in [r'\d[\d,.]*\d|\d',r'[A-Za-zακσ_]+',r'\]\(([^)]+)\)',r'°|%p|%|±|²|³|σ|−',r'(?m)^\|.*$',r'H\(6,0\).*? / 2',r'\(det A / det B\)\^\(1/d\)']:
  assert collections.Counter(re.findall(pat,a))==collections.Counter(re.findall(pat,b)),pat
 assert verify(b)=='OK'
 notes=read(here/'editlog.txt').strip().replace('RATE',rate)
 b=b.rstrip()+'\n\n<details>\n<summary>문장 및 수치 검토 기록</summary>\n\n'+notes+'\n\n</details>\n\n'+sep+'\n'+log.strip()+'\n'
 assert b.count(sep)==1
 (target/'final.md').write_text(b,encoding='utf8')
 audit=load(here/'checked.json')
 verify2=load(here/'verification.json')
 assert verify2['code']==sha(here/'verify.py') and audit['code']==sha(here/'metrics.py')
 audit.update(crosscheck=verify2,figures={f.name:sha(f) for f in sorted(target.glob('*.png'))},plot_code=sha(here/'plot.py'),report=sha(target/'final.md'),report_check=sha(here/'review.py'),delivery_check=sha(Path(__file__)),packaged=now())
 dump(target/'verification.json',audit)
 archive=target.parent/'CIR_C0_C6.zip'
 with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
  for f in sorted(target.iterdir()):z.write(f,arcname=f.name)
 with zipfile.ZipFile(archive) as z:
  assert len(z.namelist())==10 and z.testzip() is None
  for n in z.namelist():assert hashlib.sha256(z.read(n)).hexdigest()==sha(target/n)
  print(z.namelist(),rate,archive.stat().st_size,sha(archive))
 dump(here/'release.json',dict(finished=now(),archive=sha(archive),verification_hash=sha(target/'verification.json'),notes=notes))
if __name__=='__main__':publish()
